import hashlib
import secrets
from datetime import UTC, datetime, timedelta

import httpx2
from authlib.integrations.base_client.errors import OAuthError
from cryptography.fernet import Fernet, InvalidToken
from joserfc.errors import JoseError

from practice.config import config
from practice.modules.auth.exceptions import (
    InvalidLogin,
    InvalidLogout,
    ProviderUnavailable,
)
from practice.modules.auth.oidc import (
    OidcClient,
    callback,
    client_id,
    issuer,
    logout_callback,
)
from practice.modules.auth.repository import AuthRepository
from practice.modules.users.repository import UserRepository

cipher = Fernet(config.auth.encryption_key.get_secret_value())


def digest(cookie: str) -> bytes:
    return hashlib.sha256(cookie.encode()).digest()


class AuthService:
    def __init__(
        self, sessions: AuthRepository, users: UserRepository, oidc: OidcClient
    ):
        self.sessions = sessions
        self.users = users
        self.oidc = oidc

    async def begin(self) -> tuple[str, str]:
        attempt = await self.oidc.create_authorization_url(callback)
        browser = secrets.token_urlsafe(32)
        await self.sessions.save_attempt(
            attempt["state"],
            digest(browser),
            attempt["nonce"],
            attempt["code_verifier"],
        )
        return attempt["url"], browser

    async def finish(
        self, state: str, browser: str, code: str | None, old_cookie: str | None
    ) -> str:
        attempt = await self.sessions.consume_attempt(state, digest(browser))
        if not attempt or not code:
            raise InvalidLogin
        try:
            tokens = await self.oidc.fetch_access_token(
                grant_type="authorization_code",
                code=code,
                redirect_uri=callback,
                code_verifier=attempt["verifier"],
            )
            if (
                not tokens.get("access_token")
                or str(tokens.get("token_type")).lower() != "bearer"
            ):
                raise ProviderUnavailable
            expires_at = datetime.now(UTC) + timedelta(
                seconds=int(tokens["expires_in"])
            )
            claims = await self.oidc.parse_id_token(
                tokens,
                nonce=attempt["nonce"],
                leeway=30,
                claims_options={"iss": {"value": issuer}, "aud": {"value": client_id}},
            )
            if not claims or not isinstance(claims.sub, str) or not claims.sub:
                raise InvalidLogin
            info = await self.oidc.userinfo(
                token={"access_token": tokens["access_token"], "token_type": "Bearer"}
            )
            if info.get("sub") != claims.sub or expires_at <= datetime.now(UTC):
                raise InvalidLogin
            sid = claims.get("sid")
            if sid is not None and (not isinstance(sid, str) or not sid):
                raise InvalidLogin
            name = info.get("name") or info.get("preferred_username") or claims.sub
            if not isinstance(name, str):
                raise InvalidLogin
        except OAuthError as exc:
            if exc.error == "invalid_grant":
                raise InvalidLogin from None
            raise ProviderUnavailable from None
        except httpx2.HTTPError:
            raise ProviderUnavailable from None
        except (JoseError, ValueError, TypeError, KeyError, OverflowError):
            raise InvalidLogin from None
        cookie = secrets.token_urlsafe(32)
        async with self.sessions.transaction():
            user_id = await self.users.resolve_identity(issuer, claims.sub, name)
            if old_cookie:
                await self.sessions.revoke(digest(old_cookie))
            await self.sessions.add_session(
                digest(cookie),
                user_id,
                sid,
                cipher.encrypt(tokens["id_token"].encode()),
                expires_at,
            )
        return cookie

    async def current_user(self, cookie: str | None) -> int:
        user_id = (
            await self.sessions.active_user(digest(cookie), issuer) if cookie else None
        )
        if user_id is None:
            raise InvalidLogin
        return user_id

    async def logout(self, cookie: str | None) -> tuple[str, bool]:
        state = secrets.token_urlsafe(32)
        encrypted = (
            await self.sessions.begin_logout(digest(cookie), digest(state), issuer)
            if cookie
            else None
        )
        if encrypted:
            try:
                hint = cipher.decrypt(encrypted).decode()
            except InvalidToken:
                hint = None
            if hint:
                result = await self.oidc.create_logout_url(
                    id_token_hint=hint,
                    post_logout_redirect_uri=logout_callback,
                    state=state,
                )
                return result["url"], True
        result = await self.oidc.create_logout_url(client_id=client_id)
        return result["url"], False

    async def finish_logout(self, cookie: str | None, state: str) -> None:
        if not cookie or not await self.sessions.finish_logout(
            digest(cookie), digest(state)
        ):
            raise InvalidLogout

    async def backchannel_logout(self, token: str) -> None:
        claims = await self.oidc.logout_claims(token)
        if not await self.sessions.accept_logout(
            issuer, claims["jti"], claims.get("sid"), claims.get("sub")
        ):
            raise InvalidLogout

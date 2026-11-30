import asyncio
import hashlib
import secrets
from collections.abc import Callable
from contextlib import AbstractAsyncContextManager
from datetime import UTC, datetime, timedelta

import jwt
from argon2 import PasswordHasher
from argon2.exceptions import InvalidHashError, VerificationError, VerifyMismatchError
from loguru import logger

from practice.config import JWT_ALGORITHM, config
from practice.modules.auth.exceptions import InvalidCredentialsError, InvalidRefreshTokenError
from practice.modules.auth.models import RefreshToken
from practice.modules.auth.repository import AuthSessionRepository, RefreshTokenRepository
from practice.modules.auth.schemas import IssuedTokens
from practice.modules.users.models import User
from practice.modules.users.repository import UserRepository

type TransactionFactory = Callable[[], AbstractAsyncContextManager[object]]

SESSION_LIFETIME = timedelta(days=7)

password_hasher = PasswordHasher()
DUMMY_HASH = password_hasher.hash(secrets.token_urlsafe(32))


def _token_hash(token: str) -> bytes:
    return hashlib.sha256(token.encode()).digest()


def _build_tokens(user: User, refresh_expires_at: datetime) -> IssuedTokens:
    ttl = config.jwt.access_token_ttl_seconds
    access_token = jwt.encode(
        {
            "sub": str(user.user_id),
            "role": user.role,
            "exp": datetime.now(UTC) + timedelta(seconds=ttl),
            "iss": config.jwt.issuer,
            "aud": config.jwt.audience,
        },
        config.jwt.signing_key,
        algorithm=JWT_ALGORITHM,
    )
    return IssuedTokens(
        access_token=access_token,
        expires_in=ttl,
        refresh_token=secrets.token_urlsafe(32),
        refresh_expires_at=refresh_expires_at,
    )


class AuthService:
    def __init__(
        self,
        session_repository: AuthSessionRepository,
        refresh_repository: RefreshTokenRepository,
        user_repository: UserRepository,
        transaction: TransactionFactory,
    ) -> None:
        self.session_repository = session_repository
        self.refresh_repository = refresh_repository
        self.user_repository = user_repository
        self.transaction = transaction

    async def login(
        self, username: str, password: str, refresh_token: str | None
    ) -> IssuedTokens:
        user = await self.user_repository.get_by_username(username)
        stored_hash = user.password_hash if user is not None else None

        try:
            password_ok = await asyncio.to_thread(
                password_hasher.verify,
                stored_hash if stored_hash is not None else DUMMY_HASH,
                password,
            )
        except VerifyMismatchError:
            password_ok = False
        except (InvalidHashError, VerificationError):
            logger.error("Argon2 password verification failed")
            password_ok = False

        if user is None or stored_hash is None or not password_ok:
            raise InvalidCredentialsError

        now = datetime.now(UTC)
        tokens = _build_tokens(user, now + SESSION_LIFETIME)
        await self.session_repository.update_session(
            user_id=user.user_id,
            token_hash=_token_hash(refresh_token) if refresh_token else None,
            expires_at=tokens.refresh_expires_at,
            new_refresh_token_hash=_token_hash(tokens.refresh_token),
            now=now,
        )
        return tokens

    async def refresh(self, refresh_token: str | None) -> IssuedTokens:
        if not refresh_token:
            raise InvalidRefreshTokenError
        token_hash = _token_hash(refresh_token)

        async with self.transaction():
            session = await self.session_repository.get_for_update_by_token_hash(token_hash)
            now = datetime.now(UTC)
            if session is None or session.revoked_at is not None:
                raise InvalidRefreshTokenError
            if session.expires_at <= now:
                raise InvalidRefreshTokenError

            # Сессия заблокирована. Помечаем токен только при первом обмене.
            if await self.refresh_repository.mark_used(token_hash, now):
                user = await self.user_repository.get_by_id(session.user_id)
                if user is None:
                    raise InvalidRefreshTokenError

                tokens = _build_tokens(user, session.expires_at)
                await self.refresh_repository.add(
                    RefreshToken(
                        token_hash=_token_hash(tokens.refresh_token),
                        session_id=session.session_id,
                        issued_at=now,
                    )
                )
                return tokens

            await self.session_repository.revoke(session.session_id, now)

        # Возвращаем ошибку после фиксации отзыва сессии.
        raise InvalidRefreshTokenError

    async def logout(self, refresh_token: str | None) -> None:
        if not refresh_token:
            return

        async with self.transaction():
            auth_session = await self.session_repository.get_for_update_by_token_hash(
                _token_hash(refresh_token)
            )
            if auth_session is not None and auth_session.revoked_at is None:
                await self.session_repository.revoke(auth_session.session_id, datetime.now(UTC))

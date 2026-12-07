import asyncio
import time
from urllib.parse import urlsplit

import httpx2
from authlib.integrations.starlette_client import OAuth, StarletteOAuth2App
from joserfc import jwt
from joserfc.errors import InvalidKeyIdError, JoseError
from joserfc.jwk import KeySet

from practice.config import config
from practice.modules.auth.exceptions import InvalidLogout, ProviderUnavailable

issuer = config.oidc.issuer
client_id = config.oidc.client_id
origin = str(config.auth.origin).rstrip("/")
callback = origin + "/auth/callback"
logout_callback = origin + "/auth/logout/callback"
LOGOUT_EVENT = "http://schemas.openid.net/event/backchannel-logout"


class OidcClient(StarletteOAuth2App):
    def __init__(self, framework, name, **kwargs):
        super().__init__(framework=framework, name=name, **kwargs)
        self._keys_lock = asyncio.Lock()
        self._keys_until = 0.0
        self._next_forced_fetch = 0.0

    async def fetch_jwk_set(self, force=False):
        # Both signed token types share a cache. Unknown key IDs can trigger at
        # most one early refresh every five seconds per worker.
        async with self._keys_lock:
            now = time.monotonic()
            cached = self.server_metadata.get("jwks")
            if (
                cached
                and now < self._keys_until
                and (not force or now < self._next_forced_fetch)
            ):
                return cached
            if force:
                self._next_forced_fetch = now + 5
            try:
                keys = await super().fetch_jwk_set(force=True)
                KeySet.import_key_set(keys)
            except (httpx2.HTTPError, JoseError, KeyError, TypeError, ValueError):
                self.server_metadata.pop("jwks", None)
                raise ProviderUnavailable from None
            self._keys_until = now + 300
            return keys

    async def load_server_metadata(self):
        if self.server_metadata:
            return self.server_metadata
        try:
            async with self._get_session() as client:
                response = await client.request(
                    "GET", str(config.oidc.discovery_url), withhold_token=True
                )
                response.raise_for_status()
                document = response.json()
            if (
                document["issuer"] != issuer
                or "RS256" not in document["id_token_signing_alg_values_supported"]
            ):
                raise ProviderUnavailable

            endpoints = {}
            for name in (
                "authorization_endpoint",
                "token_endpoint",
                "jwks_uri",
                "userinfo_endpoint",
                "end_session_endpoint",
            ):
                url = urlsplit(document[name])
                local = config.oidc.discovery_url.scheme == "http" and url.hostname in (
                    "localhost",
                    "127.0.0.1",
                    "::1",
                )
                if (
                    not url.hostname
                    or url.username
                    or url.password
                    or url.fragment
                    or not (url.scheme == "https" or (local and url.scheme == "http"))
                ):
                    raise ProviderUnavailable
                endpoints[name] = document[name]
            self.server_metadata.update(
                endpoints,
                issuer=issuer,
                id_token_signing_alg_values_supported=["RS256"],
            )
        except (httpx2.HTTPError, ValueError, KeyError, TypeError):
            raise ProviderUnavailable from None
        return self.server_metadata

    async def logout_claims(self, encoded: str) -> dict:
        try:
            keys = KeySet.import_key_set(await self.fetch_jwk_set())
            try:
                token = jwt.decode(encoded, keys, algorithms=["RS256"])
            except InvalidKeyIdError:
                keys = KeySet.import_key_set(await self.fetch_jwk_set(force=True))
                token = jwt.decode(encoded, keys, algorithms=["RS256"])
            claims = token.claims
            jwt.JWTClaimsRegistry(
                iss={"essential": True, "value": issuer},
                aud={"essential": True, "value": client_id},
                iat={"essential": True},
                jti={"essential": True},
            ).validate(claims)
            if type(claims["iat"]) is not int or claims["iat"] < time.time() - 120:
                raise InvalidLogout
            if (
                "nonce" in claims
                or not isinstance(claims.get("events"), dict)
                or claims["events"].get(LOGOUT_EVENT) != {}
            ):
                raise InvalidLogout
            for field in ("sub", "sid", "jti"):
                if field in claims and (
                    not isinstance(claims[field], str) or not claims[field]
                ):
                    raise InvalidLogout
            if not (claims.get("sid") or claims.get("sub")):
                raise InvalidLogout
            return claims
        except httpx2.HTTPError:
            raise ProviderUnavailable from None
        except (JoseError, ValueError, TypeError, KeyError):
            raise InvalidLogout from None


def create_oidc_client() -> OidcClient:
    return OAuth().register(
        name="oidc",
        client_cls=OidcClient,
        client_id=client_id,
        client_secret=config.oidc.client_secret.get_secret_value(),
        client_kwargs={
            "scope": "openid profile email",
            "code_challenge_method": "S256",
            "token_endpoint_auth_method": "client_secret_basic",
            "timeout": 5,
        },
    )

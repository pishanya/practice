import base64
import hashlib
import os
import time
import unittest
from pathlib import Path
from unittest.mock import patch
from urllib.parse import parse_qs, urlsplit
from uuid import uuid4

import asyncpg
import httpx2
from cryptography.fernet import Fernet
from joserfc import jwt
from joserfc.jwk import RSAKey

with patch.dict(
    os.environ,
    {
        "DATABASE_URL": "postgresql://unused/unused",
        "AUTH__ORIGIN": "http://127.0.0.1:8000",
        "AUTH__ENCRYPTION_KEY": Fernet.generate_key().decode(),
        "OIDC__ISSUER": "http://localhost:8080/realms/practice",
        "OIDC__CLIENT_ID": "practice-api",
        "OIDC__CLIENT_SECRET": "test-secret",
        "OIDC__DISCOVERY_URL": "http://localhost:8080/discovery",
    },
):
    from practice.infrastructure.db.engine import get_connection
    from practice.main import app
    from practice.modules.auth.dependencies import cookie_name, get_oidc_client
    from practice.modules.auth.exceptions import InvalidLogin
    from practice.modules.auth.oidc import LOGOUT_EVENT, create_oidc_client, issuer
    from practice.modules.auth.service import AuthService


class ProviderFixture:
    def __init__(self):
        self.key = RSAKey.generate_key(2048, parameters={"kid": "first"})
        self.claims = {}
        self.nonce = ""
        self.challenge = ""
        self.metadata = {
            "issuer": issuer,
            "authorization_endpoint": issuer + "/authorize",
            "token_endpoint": issuer + "/token",
            "jwks_uri": issuer + "/certs",
            "userinfo_endpoint": issuer + "/me",
            "end_session_endpoint": issuer + "/logout",
            "id_token_signing_alg_values_supported": ["RS256"],
        }
        self.info = {"sub": "identity", "name": "Alice", "email": "alice@example.test"}
        self.offline = False

    def request(self, request):
        path = request.url.path
        if self.offline:
            return httpx2.Response(503)
        if path.endswith("/discovery"):
            return httpx2.Response(200, json=self.metadata)
        if path.endswith("/certs"):
            return httpx2.Response(
                200, json={"keys": [self.key.as_dict(private=False)]}
            )
        if path.endswith("/me"):
            assert request.headers["authorization"] == "Bearer opaque-access"
            return httpx2.Response(200, json=self.info)
        assert path.endswith("/token")
        assert (
            request.headers["authorization"]
            == "Basic " + base64.b64encode(b"practice-api:test-secret").decode()
        )
        params = parse_qs(request.content.decode())
        assert params["grant_type"] == ["authorization_code"]
        assert params["redirect_uri"] == ["http://127.0.0.1:8000/auth/callback"]
        digest = hashlib.sha256(params["code_verifier"][0].encode()).digest()
        assert base64.urlsafe_b64encode(digest).decode().rstrip("=") == self.challenge
        now = int(time.time())
        claims = {
            "iss": issuer,
            "aud": "practice-api",
            "sub": "identity",
            "iat": now,
            "exp": now + 300,
            "nonce": self.nonce,
            "sid": "first-session",
        } | self.claims
        token = jwt.encode({"alg": "RS256", "kid": self.key.kid}, claims, self.key)
        return httpx2.Response(
            200,
            json={
                "access_token": "opaque-access",
                "id_token": token,
                "token_type": "Bearer",
                "expires_in": 300,
            },
        )


class AuthConfigTests(unittest.IsolatedAsyncioTestCase):
    async def test_missing_cookie(self):
        with self.assertRaises(InvalidLogin):
            await AuthService(None, None, create_oidc_client()).current_user(None)


@unittest.skipUnless(
    os.getenv("TEST_DATABASE_URL"), "Set TEST_DATABASE_URL for PostgreSQL tests"
)
class OidcTests(unittest.IsolatedAsyncioTestCase):
    async def asyncSetUp(self):
        schema = "test_" + uuid4().hex
        dsn = os.environ["TEST_DATABASE_URL"]
        admin = await asyncpg.connect(dsn)
        self.addAsyncCleanup(admin.close)
        await admin.execute(f"CREATE SCHEMA {schema}")
        self.addAsyncCleanup(admin.execute, f"DROP SCHEMA {schema} CASCADE")
        self.pool = await asyncpg.create_pool(
            dsn, min_size=1, max_size=4, server_settings={"search_path": schema}
        )
        self.addAsyncCleanup(self.pool.close)
        migrations = Path(__file__).resolve().parents[1] / "migrations"
        for migration in sorted(migrations.glob("*.sql")):
            await self.pool.execute(migration.read_text().split("-- migrate:down")[0])

        async def connection():
            async with self.pool.acquire() as conn:
                yield conn

        self.provider = ProviderFixture()
        self.oidc = create_oidc_client()
        self.oidc.client_kwargs["transport"] = httpx2.MockTransport(self.provider.request)
        self.enterContext(
            patch.dict(
                app.dependency_overrides,
                {get_connection: connection, get_oidc_client: lambda: self.oidc},
            )
        )
        self.origin = "http://127.0.0.1:8000"
        self.client = await self.enterAsyncContext(
            httpx2.AsyncClient(
                transport=httpx2.ASGITransport(app=app), base_url=self.origin
            )
        )

    async def begin(self):
        response = await self.client.get("/auth/login")
        self.assertEqual(response.status_code, 303)
        query = parse_qs(urlsplit(response.headers["location"]).query)
        self.assertEqual(query["code_challenge_method"], ["S256"])
        self.assertEqual(set(query["scope"][0].split()), {"openid", "profile", "email"})
        self.provider.challenge = query["code_challenge"][0]
        self.provider.nonce = query["nonce"][0]
        return {"code": "code", "state": query["state"][0]}

    async def finish(self, params):
        return await self.client.get("/auth/callback", params=params)

    async def login(self):
        self.assertEqual((await self.finish(await self.begin())).status_code, 303)

    async def test_session_profile_and_logout(self):
        await self.login()
        user = (await self.client.get("/users/user")).json()
        self.assertEqual(user, {"name": "Alice", "role": "user", "user_id": 1})
        headers = {"Origin": self.origin}
        self.assertEqual(
            (await self.client.post("/profile/profile", json={})).status_code, 403
        )
        self.assertEqual(
            (
                await self.client.post("/profile/profile", json={}, headers=headers)
            ).status_code,
            201,
        )
        cookie = self.client.cookies.get(cookie_name)
        self.assertEqual(
            (
                await self.client.post(
                    "/auth/logout", headers={"Origin": "http://other"}
                )
            ).status_code,
            403,
        )
        response = await self.client.post("/auth/logout", headers=headers)
        self.assertEqual(response.status_code, 303)
        url = urlsplit(response.headers["location"])
        self.assertTrue(url.path.endswith("/logout"))
        params = parse_qs(url.query)
        self.assertIn("id_token_hint", params)
        self.assertEqual(
            params["post_logout_redirect_uri"], [self.origin + "/auth/logout/callback"]
        )
        redirect = "/auth/logout/callback"
        self.assertEqual(
            (await self.client.get(redirect, params={"state": "wrong"})).status_code,
            400,
        )
        for status in (200, 400):
            self.assertEqual(
                (
                    await self.client.get(
                        redirect, params={"state": params["state"][0]}
                    )
                ).status_code,
                status,
            )
        self.client.cookies.set(cookie_name, cookie)
        self.assertEqual((await self.client.get("/users/user")).status_code, 401)

    async def test_binding_expiration_and_replay(self):
        params = await self.begin()
        cookies = httpx2.Cookies(self.client.cookies)
        self.client.cookies.clear()
        self.assertEqual((await self.finish(params)).status_code, 401)
        self.client.cookies.update(cookies)
        self.assertEqual((await self.finish(params)).status_code, 303)
        self.client.cookies.update(cookies)
        self.assertEqual((await self.finish(params)).status_code, 401)
        params = await self.begin()
        await self.pool.execute("UPDATE oidc_attempts SET expires_at=now()")
        self.assertEqual((await self.finish(params)).status_code, 401)

    async def test_id_token_validation_and_rotation(self):
        for changes in (
            {"nonce": "wrong"},
            {"iss": "wrong"},
            {"aud": "wrong", "azp": "practice-api"},
            {"azp": "other"},
            {"exp": 0},
        ):
            self.provider.claims = changes
            self.assertEqual((await self.finish(await self.begin())).status_code, 401)
        self.provider.claims = {}
        await self.login()
        user = (await self.client.get("/users/user")).json()
        self.provider.key = RSAKey.generate_key(2048, parameters={"kid": "first"})
        self.assertEqual((await self.finish(await self.begin())).status_code, 401)
        self.provider.key = RSAKey.generate_key(2048, parameters={"kid": "rotated"})
        await self.login()
        self.assertEqual((await self.client.get("/users/user")).json(), user)

    async def test_userinfo_mismatch_and_provider_unavailable(self):
        self.provider.info["sub"] = "unrelated"
        self.assertEqual((await self.finish(await self.begin())).status_code, 401)
        self.assertEqual(await self.pool.fetchval("SELECT count(*) FROM users"), 0)
        self.provider.offline = True
        self.assertEqual((await self.finish(await self.begin())).status_code, 503)

    async def test_discovery_issuer(self):
        self.provider.metadata["issuer"] += "/other"
        self.assertEqual((await self.client.get("/auth/login")).status_code, 503)
        self.assertEqual(self.oidc.server_metadata, {})

    async def test_expired_session(self):
        await self.login()
        await self.pool.execute("UPDATE browser_sessions SET expires_at=now()")
        self.assertEqual((await self.client.get("/users/user")).status_code, 401)

    def logout_token(self, **overrides):
        claims = {
            "iss": issuer,
            "aud": ["practice-api"],
            "iat": int(time.time()),
            "jti": uuid4().hex,
            "events": {LOGOUT_EVENT: {}},
            **overrides,
        }
        return jwt.encode(
            {"alg": "RS256", "kid": self.provider.key.kid}, claims, self.provider.key
        )

    async def notify(self, token):
        return await self.client.post(
            "/auth/backchannel-logout", data={"logout_token": token}
        )

    async def test_backchannel_sid_subject_and_replay(self):
        await self.login()
        first = self.client.cookies.get(cookie_name)
        self.client.cookies.clear()
        self.provider.claims["sid"] = "second-session"
        await self.login()
        second = self.client.cookies.get(cookie_name)
        self.client.cookies.clear()
        self.assertEqual(
            (await self.notify(self.logout_token(sid="first-session"))).status_code, 200
        )
        for cookie, status in ((first, 401), (second, 200)):
            res = await self.client.get(
                "/users/user", headers={"Cookie": f"{cookie_name}={cookie}"}
            )
            self.assertEqual(res.status_code, status)
        event = self.logout_token(sub="identity")
        self.assertEqual((await self.notify(event)).status_code, 200)
        res = await self.client.get(
            "/users/user", headers={"Cookie": f"{cookie_name}={second}"}
        )
        self.assertEqual(res.status_code, 401)
        await self.login()
        self.assertEqual((await self.notify(event)).status_code, 200)
        self.assertEqual((await self.client.get("/users/user")).status_code, 200)

    async def test_invalid_backchannel_notification(self):
        await self.login()
        for overrides in (
            {"iat": int(time.time()) - 121},
            {"nonce": "extra"},
            {"aud": "other"},
            {"events": {}},
            {"sid": "unknown"},
            {"iss": "elsewhere"},
            {"jti": ""},
        ):
            claims = {"sid": "first-session"} | overrides
            self.assertEqual(
                (await self.notify(self.logout_token(**claims))).status_code, 400
            )
        self.assertEqual((await self.notify(self.logout_token())).status_code, 400)
        self.assertEqual((await self.notify("malformed")).status_code, 400)
        self.provider.key = RSAKey.generate_key(2048, parameters={"kid": "first"})
        self.assertEqual(
            (await self.notify(self.logout_token(sub="identity"))).status_code, 400
        )
        self.assertEqual((await self.client.get("/users/user")).status_code, 200)

    async def test_server_logout_during_browser_logout(self):
        await self.login()
        response = await self.client.post(
            "/auth/logout", headers={"Origin": self.origin}
        )
        state = parse_qs(urlsplit(response.headers["location"]).query)["state"][0]
        self.assertEqual(
            (await self.notify(self.logout_token(sid="first-session"))).status_code, 200
        )
        saved = httpx2.Cookies(self.client.cookies)
        self.client.cookies.clear()
        redirect = "/auth/logout/callback"
        self.assertEqual(
            (await self.client.get(redirect, params={"state": state})).status_code, 400
        )
        self.client.cookies.update(saved)
        self.assertEqual(
            (await self.client.get(redirect, params={"state": state})).status_code, 200
        )

    async def test_unknown_logout_replay_after_new_login(self):
        event = self.logout_token(sub="identity")
        self.assertEqual((await self.notify(event)).status_code, 400)
        await self.login()
        self.assertEqual((await self.notify(event)).status_code, 400)
        self.assertEqual((await self.client.get("/users/user")).status_code, 200)

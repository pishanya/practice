import os
import secrets
import unittest
from datetime import UTC, datetime, timedelta
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest.mock import AsyncMock, patch

import httpx
import jwt
from cryptography.hazmat.primitives import serialization
from cryptography.hazmat.primitives.asymmetric import rsa
from fastapi import FastAPI
from pydantic import ValidationError


class AccessTokenTests(unittest.IsolatedAsyncioTestCase):
    @classmethod
    def setUpClass(cls):
        cls.key_dir = Path(cls.enterClassContext(TemporaryDirectory()))
        private_key = rsa.generate_private_key(public_exponent=65537, key_size=2048)
        cls.foreign_key = rsa.generate_private_key(public_exponent=65537, key_size=2048)
        private_key_path = cls.key_dir / "private.pem"
        public_key_path = cls.key_dir / "public.pem"
        private_key_path.write_bytes(
            private_key.private_bytes(
                serialization.Encoding.PEM,
                serialization.PrivateFormat.PKCS8,
                serialization.NoEncryption(),
            )
        )
        public_key_path.write_bytes(
            private_key.public_key().public_bytes(
                serialization.Encoding.PEM, serialization.PublicFormat.SubjectPublicKeyInfo
            )
        )

        with patch.dict(
            os.environ,
            {
                "DATABASE_URL": "postgresql://unused/unused",
                "JWT__PRIVATE_KEY_PATH": str(private_key_path),
                "JWT__PUBLIC_KEY_PATH": str(public_key_path),
                "JWT__ISSUER": "practice-auth",
                "JWT__AUDIENCE": "practice-api",
            },
            clear=True,
        ):
            from practice.config import JwtSettings, config
            from practice.modules.auth.service import _build_tokens
            from practice.modules.users.dependencies import get_user_service
            from practice.modules.users.models import User
            from practice.modules.users.routes import router

        cls.settings = config.jwt
        cls.settings_type = JwtSettings
        cls.user = User(
            user_id=42, name="Test User", username="test_user", password_hash=None, role="user"
        )
        cls.build_tokens = staticmethod(_build_tokens)

        user_service = AsyncMock()
        user_service.get_user.return_value = cls.user
        cls.app = FastAPI()
        cls.app.include_router(router)
        cls.app.dependency_overrides[get_user_service] = lambda: user_service

    async def asyncSetUp(self):
        transport = httpx.ASGITransport(app=self.app)
        self.client = await self.enterAsyncContext(
            httpx.AsyncClient(transport=transport, base_url="http://testserver")
        )

    async def test_issued_token_has_expected_claims_and_authenticates(self):
        tokens = self.build_tokens(self.user, datetime.now(UTC) + timedelta(days=7))
        self.assertEqual(tokens.expires_in, 60)
        self.assertEqual(jwt.get_unverified_header(tokens.access_token)["alg"], "RS256")

        claims = jwt.decode(
            tokens.access_token,
            self.settings.verification_key,
            algorithms=["RS256"],
            issuer="practice-auth",
            audience="practice-api",
        )
        self.assertEqual(claims["sub"], "42")
        self.assertEqual(claims["role"], "user")
        response = await self.client.get(
            "/users/user", headers={"Authorization": f"Bearer {tokens.access_token}"}
        )
        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.json()["user_id"], 42)

    async def test_rejects_invalid_access_tokens(self):
        claims = {
            "sub": "42",
            "iss": "practice-auth",
            "aud": "practice-api",
            "exp": datetime.now(UTC) + timedelta(minutes=1),
        }
        private_key = self.settings.signing_key
        tokens = {
            "HS256": jwt.encode(claims, secrets.token_bytes(32), algorithm="HS256"),
            "foreign signature": jwt.encode(claims, self.foreign_key, algorithm="RS256"),
        }
        invalid_claims = {
            "wrong issuer": claims | {"iss": "other-auth"},
            "wrong audience": claims | {"aud": "orders-api"},
            "audience list": claims | {"aud": ["practice-api", "orders-api"]},
            "expired": claims | {"exp": datetime.now(UTC) - timedelta(seconds=1)},
            "invalid subject": claims | {"sub": "unknown"},
        }
        for required in ("sub", "exp", "iss", "aud"):
            invalid_claims[f"missing {required}"] = {
                name: value for name, value in claims.items() if name != required
            }
        for case, payload in invalid_claims.items():
            tokens[case] = jwt.encode(payload, private_key, algorithm="RS256")

        for case, token in tokens.items():
            with self.subTest(case=case):
                response = await self.client.get(
                    "/users/user", headers={"Authorization": f"Bearer {token}"}
                )
                self.assertEqual(response.status_code, 401)
                self.assertEqual(response.headers["WWW-Authenticate"], "Bearer")

    def test_rejects_invalid_key_configuration(self):
        bad_key_path = self.key_dir / "bad.pem"
        bad_key_path.write_text("invalid PEM content")
        foreign_key_path = self.key_dir / "foreign.pem"
        foreign_key_path.write_bytes(
            self.foreign_key.public_key().public_bytes(
                serialization.Encoding.PEM, serialization.PublicFormat.SubjectPublicKeyInfo
            )
        )
        cases = (
            ("private_key_path", self.key_dir / "missing.pem", "JWT__PRIVATE_KEY_PATH"),
            ("public_key_path", self.key_dir / "missing.pem", "JWT__PUBLIC_KEY_PATH"),
            ("private_key_path", bad_key_path, "JWT__PRIVATE_KEY_PATH"),
            ("public_key_path", bad_key_path, "JWT__PUBLIC_KEY_PATH"),
            ("public_key_path", foreign_key_path, "must match JWT__PRIVATE_KEY_PATH"),
        )
        for field, path, message in cases:
            with self.subTest(field=field, path=path.name):
                with self.assertRaisesRegex(ValidationError, message) as error:
                    self.settings_type.model_validate(self.settings.model_dump() | {field: path})
                self.assertNotIn("invalid PEM content", str(error.exception))

from pathlib import Path
from typing import Annotated, Self

from cryptography.exceptions import UnsupportedAlgorithm
from cryptography.hazmat.primitives.asymmetric.rsa import RSAPrivateKey, RSAPublicKey
from cryptography.hazmat.primitives.serialization import load_pem_private_key, load_pem_public_key
from pydantic import (
    AnyHttpUrl,
    BaseModel,
    ConfigDict,
    Field,
    PositiveInt,
    PrivateAttr,
    SecretStr,
    StringConstraints,
    field_validator,
    model_validator,
)
from pydantic_settings import BaseSettings, SettingsConfigDict

JWT_ALGORITHM = "RS256"


class JwtSettings(BaseModel):
    model_config = ConfigDict(hide_input_in_errors=True)

    private_key_path: Path
    public_key_path: Path
    issuer: Annotated[str, StringConstraints(strip_whitespace=True, min_length=1)]
    audience: Annotated[str, StringConstraints(strip_whitespace=True, min_length=1)]
    access_token_ttl_seconds: PositiveInt = 60

    _signing_key: RSAPrivateKey = PrivateAttr()
    _verification_key: RSAPublicKey = PrivateAttr()

    @model_validator(mode="after")
    def load_key_pair(self) -> Self:
        try:
            private_key = load_pem_private_key(self.private_key_path.read_bytes(), password=None)
        except (OSError, TypeError, ValueError, UnsupportedAlgorithm):
            raise ValueError(
                "JWT__PRIVATE_KEY_PATH must point to a readable, unencrypted PEM key"
            ) from None
        if not isinstance(private_key, RSAPrivateKey) or private_key.key_size < 2048:
            raise ValueError(
                "JWT__PRIVATE_KEY_PATH must contain an RSA private key of at least 2048 bits"
            )

        try:
            public_key = load_pem_public_key(self.public_key_path.read_bytes())
        except (OSError, ValueError, UnsupportedAlgorithm):
            raise ValueError("JWT__PUBLIC_KEY_PATH must point to a readable PEM key") from None
        if not isinstance(public_key, RSAPublicKey):
            raise ValueError("JWT__PUBLIC_KEY_PATH must contain an RSA public key")
        if private_key.public_key().public_numbers() != public_key.public_numbers():
            raise ValueError("JWT__PUBLIC_KEY_PATH must match JWT__PRIVATE_KEY_PATH")

        self._signing_key = private_key
        self._verification_key = public_key
        return self

    @property
    def signing_key(self) -> RSAPrivateKey:
        return self._signing_key

    @property
    def verification_key(self) -> RSAPublicKey:
        return self._verification_key


class AuthSettings(BaseModel):
    origin: AnyHttpUrl = AnyHttpUrl("http://127.0.0.1:8000")

    @field_validator("origin")
    @classmethod
    def validate_origin(cls, origin: AnyHttpUrl) -> AnyHttpUrl:
        if (
            origin.path not in (None, "/")
            or origin.query is not None
            or origin.fragment is not None
            or origin.username is not None
            or origin.password is not None
        ):
            raise ValueError("Use an origin with only a scheme, host, and optional port")
        if origin.scheme == "http" and origin.host != "127.0.0.1":
            raise ValueError("HTTP is only supported on 127.0.0.1")
        return origin


class Config(BaseSettings):
    model_config = SettingsConfigDict(env_nested_delimiter="__")

    database_url: SecretStr
    auth: AuthSettings = Field(default_factory=AuthSettings)
    jwt: JwtSettings


config = Config()

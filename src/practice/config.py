from typing import Self

from cryptography.fernet import Fernet
from pydantic import (
    AnyHttpUrl,
    BaseModel,
    ConfigDict,
    Field,
    SecretStr,
    model_validator,
)
from pydantic_settings import BaseSettings, SettingsConfigDict


class OidcSettings(BaseModel):
    issuer: str
    discovery_url: AnyHttpUrl
    client_id: str = Field(min_length=1)
    client_secret: SecretStr = Field(min_length=1)


class AuthSettings(BaseModel):
    model_config = ConfigDict(hide_input_in_errors=True)
    origin: AnyHttpUrl
    encryption_key: SecretStr


class Config(BaseSettings):
    model_config = SettingsConfigDict(
        env_nested_delimiter="__", hide_input_in_errors=True
    )
    database_url: SecretStr
    auth: AuthSettings
    oidc: OidcSettings

    @model_validator(mode="after")
    def validate_auth(self) -> Self:
        Fernet(self.auth.encryption_key.get_secret_value())
        for url in (
            self.auth.origin,
            AnyHttpUrl(self.oidc.issuer),
            self.oidc.discovery_url,
        ):
            if url.username or url.password or url.query or url.fragment:
                raise ValueError(
                    "Unexpected credentials, query or fragment in auth URL"
                )
            if url.scheme != "https" and url.host not in (
                "localhost",
                "127.0.0.1",
                "[::1]",
            ):
                raise ValueError("HTTPS required outside loopback")
        if self.auth.origin.path != "/":
            raise ValueError("AUTH__ORIGIN must be an origin without a path")
        return self


config = Config()

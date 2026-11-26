from pydantic import BaseModel, Field, PositiveInt, SecretStr
from pydantic_settings import BaseSettings, SettingsConfigDict


class JwtSettings(BaseModel):
    secret: SecretStr
    algorithm: str = "HS256"
    access_token_ttl_seconds: PositiveInt = 60

    @property
    def signing_key(self) -> str:
        return self.secret.get_secret_value()


class GoogleOAuthSettings(BaseModel):
    client_id: str
    client_secret: SecretStr
    redirect_uri: str = "http://127.0.0.1:8000/google/callback"


class Config(BaseSettings):
    model_config = SettingsConfigDict(env_nested_delimiter="__")

    jwt: JwtSettings = Field(default_factory=JwtSettings)
    google_oauth: GoogleOAuthSettings = Field(default_factory=GoogleOAuthSettings)


config = Config()

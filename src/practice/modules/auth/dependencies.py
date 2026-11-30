from typing import Annotated

import jwt
from asyncpg import Connection
from fastapi import Depends, HTTPException
from fastapi.security import HTTPAuthorizationCredentials, HTTPBearer

from practice.config import JWT_ALGORITHM, config
from practice.infrastructure.db.engine import get_connection
from practice.modules.auth.repository import AuthSessionRepository, RefreshTokenRepository
from practice.modules.auth.service import AuthService
from practice.modules.users.repository import UserRepository

bearer = HTTPBearer(auto_error=False)


async def get_current_user_id(
    credentials: Annotated[
        HTTPAuthorizationCredentials | None, Depends(bearer)
    ],
) -> int:
    unauthorized = HTTPException(
        status_code=401,
        detail="Invalid or missing access token",
        headers={"WWW-Authenticate": "Bearer"},
    )

    if credentials is None:
        raise unauthorized

    try:
        payload = jwt.decode(
            credentials.credentials,
            config.jwt.verification_key,
            algorithms=[JWT_ALGORITHM],
            issuer=config.jwt.issuer,
            audience=config.jwt.audience,
            options={"require": ["sub", "exp", "iss", "aud"], "strict_aud": True},
        )
        return int(payload["sub"])
    except (jwt.InvalidTokenError, ValueError) as exc:
        raise unauthorized from exc


async def get_auth_service(
    connection: Annotated[Connection, Depends(get_connection)],
) -> AuthService:
    return AuthService(
        session_repository=AuthSessionRepository(connection),
        refresh_repository=RefreshTokenRepository(connection),
        user_repository=UserRepository(connection),
        transaction=lambda: connection.transaction(isolation="read_committed"),
    )

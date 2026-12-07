from typing import Annotated

from asyncpg import Connection
from fastapi import Depends, HTTPException, Request
from fastapi.security import APIKeyCookie

from practice.config import config
from practice.infrastructure.db.engine import get_connection
from practice.modules.auth.oidc import OidcClient, create_oidc_client
from practice.modules.auth.repository import AuthRepository
from practice.modules.auth.service import AuthService
from practice.modules.users.repository import UserRepository

secure = config.auth.origin.scheme == "https"
cookie_name = ("__Host-" if secure else "") + "practice_session"
attempt_name = ("__Host-" if secure else "") + "practice_login"
session_cookie = APIKeyCookie(name=cookie_name, auto_error=False)

_oidc_client = create_oidc_client()


async def get_oidc_client() -> OidcClient:
    return _oidc_client


async def get_auth_service(
    connection: Annotated[Connection, Depends(get_connection)],
    oidc: Annotated[OidcClient, Depends(get_oidc_client)],
) -> AuthService:
    return AuthService(AuthRepository(connection), UserRepository(connection), oidc)


Service = Annotated[AuthService, Depends(get_auth_service)]


def require_origin(request: Request) -> None:
    if request.headers.getlist("origin") != [str(config.auth.origin).rstrip("/")]:
        raise HTTPException(403, "Invalid request origin")


async def get_current_user_id(
    request: Request,
    service: Service,
    cookie: Annotated[str | None, Depends(session_cookie)],
) -> int:
    if request.method not in {"GET", "HEAD", "OPTIONS"}:
        require_origin(request)
    return await service.current_user(cookie)

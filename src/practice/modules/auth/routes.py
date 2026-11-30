from collections.abc import Callable, Coroutine
from datetime import UTC, datetime
from typing import Annotated, Any

from fastapi import (
    APIRouter,
    Cookie,
    Depends,
    Header,
    HTTPException,
    Request,
    Response,
    status,
)
from fastapi.exceptions import RequestValidationError
from fastapi.responses import JSONResponse
from fastapi.routing import APIRoute

from practice.config import config
from practice.modules.auth.dependencies import get_auth_service
from practice.modules.auth.exceptions import InvalidCredentialsError, InvalidRefreshTokenError
from practice.modules.auth.schemas import IssuedTokens, LoginRequest, TokenResponse
from practice.modules.auth.service import AuthService

REFRESH_COOKIE = "refresh_token"


class AuthRoute(APIRoute):
    def get_route_handler(self) -> Callable[[Request], Coroutine[Any, Any, Response]]:
        handler = super().get_route_handler()

        async def handle(request: Request) -> Response:
            try:
                return await handler(request)
            except RequestValidationError as exc:
                detail = [
                    {"loc": error["loc"], "msg": error["msg"], "type": error["type"]}
                    for error in exc.errors()
                ]
                return JSONResponse(
                    status_code=status.HTTP_422_UNPROCESSABLE_CONTENT,
                    content={"detail": detail},
                )

        return handle


def require_origin(origin: Annotated[str | None, Header()] = None) -> None:
    if origin != str(config.auth.origin).removesuffix("/"):
        raise HTTPException(status.HTTP_403_FORBIDDEN, "Invalid request origin")


router = APIRouter(dependencies=[Depends(require_origin)], route_class=AuthRoute)
Service = Annotated[AuthService, Depends(get_auth_service)]
RefreshCookie = Annotated[str | None, Cookie(alias=REFRESH_COOKIE)]


def _token_response(response: Response, tokens: IssuedTokens) -> TokenResponse:
    remaining_seconds = int((tokens.refresh_expires_at - datetime.now(UTC)).total_seconds())
    response.set_cookie(
        REFRESH_COOKIE,
        tokens.refresh_token,
        max_age=max(0, remaining_seconds),
        path="/",
        secure=config.auth.origin.scheme == "https",
        httponly=True,
        samesite="strict",
    )
    response.headers["Cache-Control"] = "no-store"
    return TokenResponse(access_token=tokens.access_token, expires_in=tokens.expires_in)


@router.post("/login")
async def login(
    request: LoginRequest,
    response: Response,
    service: Service,
    refresh_token: RefreshCookie = None,
) -> TokenResponse:
    try:
        tokens = await service.login(
            request.username, request.password.get_secret_value(), refresh_token
        )
    except InvalidCredentialsError as exc:
        raise HTTPException(
            status.HTTP_401_UNAUTHORIZED, "Invalid username or password"
        ) from exc
    return _token_response(response, tokens)


@router.post("/refresh")
async def refresh(
    response: Response, service: Service, refresh_token: RefreshCookie = None
) -> TokenResponse:
    try:
        tokens = await service.refresh(refresh_token)
    except InvalidRefreshTokenError as exc:
        raise HTTPException(status.HTTP_401_UNAUTHORIZED, "Invalid refresh token") from exc
    return _token_response(response, tokens)


@router.post("/logout", status_code=status.HTTP_204_NO_CONTENT)
async def logout(
    response: Response, service: Service, refresh_token: RefreshCookie = None
) -> None:
    await service.logout(refresh_token)
    response.delete_cookie(
        REFRESH_COOKIE,
        path="/",
        secure=config.auth.origin.scheme == "https",
        httponly=True,
        samesite="strict",
    )

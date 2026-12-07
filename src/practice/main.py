from collections.abc import AsyncGenerator
from contextlib import asynccontextmanager

from fastapi import FastAPI, Request
from fastapi.responses import JSONResponse

from practice.config import config
from practice.infrastructure.db.engine import open_pool
from practice.modules.auth.exceptions import (
    InvalidLogin,
    InvalidLogout,
    LogoutFailed,
    ProviderUnavailable,
)
from practice.modules.auth.routes import headers
from practice.modules.auth.routes import router as auth_router
from practice.modules.profiles.routes import router as profiles_router
from practice.modules.users.routes import router as users_router


@asynccontextmanager
async def lifespan(_: FastAPI) -> AsyncGenerator[None]:
    async with open_pool(config.database_url.get_secret_value()):
        yield


app = FastAPI(lifespan=lifespan)
app.include_router(profiles_router)
app.include_router(users_router)
app.include_router(auth_router)


@app.exception_handler(InvalidLogin)
async def invalid_login(request: Request, exc: InvalidLogin) -> JSONResponse:
    return JSONResponse(
        {"detail": "Authentication required"}, status_code=401, headers=headers
    )


@app.exception_handler(ProviderUnavailable)
async def provider_unavailable(
    request: Request, exc: ProviderUnavailable
) -> JSONResponse:
    return JSONResponse(
        {"detail": "Identity provider unavailable"}, status_code=503, headers=headers
    )


@app.exception_handler(InvalidLogout)
async def invalid_logout(request: Request, exc: InvalidLogout) -> JSONResponse:
    return JSONResponse(
        {"detail": "Invalid logout request"}, status_code=400, headers=headers
    )


@app.exception_handler(LogoutFailed)
async def logout_failed(request: Request, exc: LogoutFailed) -> JSONResponse:
    return JSONResponse(
        {"detail": "Session revocation failed"}, status_code=501, headers=headers
    )

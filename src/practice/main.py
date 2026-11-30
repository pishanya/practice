from collections.abc import AsyncGenerator
from contextlib import asynccontextmanager

from fastapi import FastAPI

from practice.config import config
from practice.infrastructure.db.engine import open_pool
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


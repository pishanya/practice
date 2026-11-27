from contextlib import asynccontextmanager

from fastapi import FastAPI

from practice.infrastructure.db.engine import engine
from practice.modules.auth.auth import router as auth_router
from practice.modules.profiles.routes import router as profiles_router
from practice.modules.users.routes import router as users_router


@asynccontextmanager
async def lifespan(app: FastAPI):
    try:
        yield
    finally:
        await engine.dispose()


app = FastAPI()
app.include_router(profiles_router)
app.include_router(users_router)
app.include_router(auth_router)


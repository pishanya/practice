from collections.abc import AsyncGenerator
from contextlib import asynccontextmanager

from asyncpg import Connection, Pool, create_pool

_pool: Pool | None = None


@asynccontextmanager
async def open_pool(dsn: str) -> AsyncGenerator[None, None]:
    global _pool

    async with create_pool(dsn, min_size=1) as pool:
        if _pool is not None:
            raise RuntimeError("Database pool is already initialized")
        _pool = pool
        try:
            yield
        finally:
            _pool = None


async def get_connection() -> AsyncGenerator[Connection, None]:
    pool = _pool
    if pool is None:
        raise RuntimeError("Database pool is not initialized")
    async with pool.acquire() as connection:
        yield connection

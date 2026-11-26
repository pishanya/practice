from typing import AsyncIterator

from sqlalchemy.ext.asyncio import AsyncSession, async_sessionmaker, create_async_engine


# asyncpg reads connection settings from PG* environment variables. See README.md.
engine = create_async_engine("postgresql+asyncpg://")
session_factory = async_sessionmaker(engine, expire_on_commit=False)

async def get_session() -> AsyncIterator[AsyncSession]:
    async with session_factory() as session:
        yield session

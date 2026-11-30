from typing import Annotated

from asyncpg import Connection
from fastapi import Depends

from practice.infrastructure.db.engine import get_connection
from practice.modules.profiles.repository import ProfileRepository
from practice.modules.profiles.service import ProfileService


async def get_profile_service(
    connection: Annotated[Connection, Depends(get_connection)],
) -> ProfileService:
    return ProfileService(profile_repository=ProfileRepository(connection))

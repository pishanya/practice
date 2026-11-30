from typing import Annotated

from asyncpg import Connection
from fastapi import Depends

from practice.infrastructure.db.engine import get_connection
from practice.modules.users.repository import UserRepository
from practice.modules.users.service import UserService


async def get_user_service(
    connection: Annotated[Connection, Depends(get_connection)],
) -> UserService:
    return UserService(user_repository=UserRepository(connection))

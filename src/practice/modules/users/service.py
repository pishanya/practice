from typing import Annotated

from fastapi import Depends
from sqlalchemy.ext.asyncio import AsyncSession

from practice.infrastructure.db.engine import get_session
from practice.modules.users.models import User
from practice.modules.users.repository import UserRepository


class UserService:
    def __init__(self, user_repository: UserRepository) -> None:
        self.user_repository = user_repository

    async def get_user(self, user_id: int) -> User | None:
        return await self.user_repository.get_one_or_none(user_id=user_id)
    async def get_user_by_username(self, username: str) -> User | None:
        return await self.user_repository.get_one_or_none(username=username)


async def get_user_service(
    session: Annotated[AsyncSession, Depends(get_session)],
) -> UserService:
    return UserService(user_repository=UserRepository(session=session))

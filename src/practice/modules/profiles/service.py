from typing import Annotated

from fastapi import Depends
from sqlalchemy.ext.asyncio import AsyncSession

from practice.infrastructure.db.engine import get_session
from practice.modules.profiles.models import Profile
from practice.modules.profiles.repository import ProfileRepository


class ProfileService:
    def __init__(self, profile_repository: ProfileRepository) -> None:
        self.profile_repository = profile_repository

    async def get_profile(self, user_id: int) -> Profile | None:
        return await self.profile_repository.get_one_or_none(user_id=user_id)


async def get_profile_service(
    session: Annotated[AsyncSession, Depends(get_session)],
) -> ProfileService:
    return ProfileService(profile_repository=ProfileRepository(session=session))

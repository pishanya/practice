from practice.modules.profiles.models import Profile
from practice.modules.profiles.repository import ProfileRepository
from practice.modules.profiles.schemas import ProfileCreate


class ProfileService:
    def __init__(self, profile_repository: ProfileRepository) -> None:
        self.profile_repository = profile_repository

    async def get_profile(self, user_id: int) -> Profile | None:
        return await self.profile_repository.get_by_user_id(user_id)

    async def create_profile(self, user_id: int, data: ProfileCreate) -> Profile:
        profile = Profile(user_id=user_id, **data.model_dump())
        return await self.profile_repository.add(profile)

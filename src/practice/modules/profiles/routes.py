from typing import Annotated

from fastapi import APIRouter, Depends, HTTPException, status

from practice.modules.auth.dependencies import get_current_user_id
from practice.modules.profiles.schemas import ProfileResponse
from practice.modules.profiles.service import ProfileService, get_profile_service

router = APIRouter(prefix="/profile")


@router.get("/profile")
async def get_profile(
    user_id: Annotated[int, Depends(get_current_user_id)],
    service: Annotated[ProfileService, Depends(get_profile_service)],
) -> ProfileResponse:
    profile = await service.get_profile(user_id)
    if profile is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND, detail="Profile not found"
        )
    return ProfileResponse.model_validate(profile)

from typing import Annotated

from fastapi import APIRouter, Depends, HTTPException, status

from practice.modules.auth.dependencies import get_current_user_id
from practice.modules.profiles.dependencies import get_profile_service
from practice.modules.profiles.exceptions import ProfileAlreadyExistsError, ProfileUserNotFoundError
from practice.modules.profiles.schemas import ProfileCreate, ProfileResponse
from practice.modules.profiles.service import ProfileService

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


@router.post("/profile", status_code=status.HTTP_201_CREATED)
async def create_profile(
    data: ProfileCreate,
    user_id: Annotated[int, Depends(get_current_user_id)],
    service: Annotated[ProfileService, Depends(get_profile_service)],
) -> ProfileResponse:
    try:
        profile = await service.create_profile(user_id, data)
    except ProfileAlreadyExistsError as exc:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT, detail="Profile already exists"
        ) from exc
    except ProfileUserNotFoundError as exc:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND, detail="User not found"
        ) from exc
    return ProfileResponse.model_validate(profile)

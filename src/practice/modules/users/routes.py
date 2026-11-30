from typing import Annotated

from fastapi import APIRouter, Depends, HTTPException, status

from practice.modules.auth.dependencies import get_current_user_id
from practice.modules.users.dependencies import get_user_service
from practice.modules.users.schemas import UserResponse
from practice.modules.users.service import UserService

router = APIRouter(prefix="/users")


@router.get("/user")
async def get_me(
    user_id: Annotated[int, Depends(get_current_user_id)],
    service: Annotated[UserService, Depends(get_user_service)],
) -> UserResponse:
    user = await service.get_user(user_id)
    if user is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND, detail="User not found"
        )
    return UserResponse.model_validate(user)

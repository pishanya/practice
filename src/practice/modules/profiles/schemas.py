from datetime import time
from typing import Annotated, Self

from pydantic import BaseModel, ConfigDict, Field, model_validator


class ProfileCreate(BaseModel):
    model_config = ConfigDict(extra="forbid")

    avatar_url: str | None = None
    timezone: str = "UTC"
    working_days: list[Annotated[int, Field(ge=1, le=7)]] = Field(
        default_factory=lambda: [1, 2, 3, 4, 5]
    )
    working_hours_start: time = time(9, 30)
    working_hours_end: time = time(18)
    default_meeting_duration_minutes: int = Field(default=30, gt=0, le=2_147_483_647)

    @model_validator(mode="after")
    def validate_working_hours(self) -> Self:
        if self.working_hours_start.tzinfo or self.working_hours_end.tzinfo:
            raise ValueError("Working hours must be local times without a UTC offset")
        if self.working_hours_start >= self.working_hours_end:
            raise ValueError("Working hours must start before they end")
        return self


class ProfileResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    user_id: int
    avatar_url: str | None
    timezone: str
    working_days: list[int]
    working_hours_start: time
    working_hours_end: time
    default_meeting_duration_minutes: int

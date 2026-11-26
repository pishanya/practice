from datetime import time

from pydantic import BaseModel, ConfigDict


class ProfileResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    user_id: int
    avatar_url: str | None
    timezone: str
    working_days: list[int]
    working_hours_start: time
    working_hours_end: time
    default_meeting_duration_minutes: int

from dataclasses import dataclass
from datetime import time


@dataclass(frozen=True)
class Profile:
    user_id: int
    avatar_url: str | None
    timezone: str
    working_days: list[int]
    working_hours_start: time
    working_hours_end: time
    default_meeting_duration_minutes: int

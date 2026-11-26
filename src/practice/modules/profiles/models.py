from datetime import time

from sqlalchemy import CheckConstraint, ForeignKey, SmallInteger, text
from sqlalchemy.dialects.postgresql import ARRAY
from sqlalchemy.ext.mutable import MutableList
from sqlalchemy.orm import Mapped, mapped_column

from practice.infrastructure.db.base import Base
from practice.modules.users.models import User


class Profile(Base):
    __tablename__ = "profiles"
    __table_args__ = (
        CheckConstraint(
            "working_days <@ ARRAY[1, 2, 3, 4, 5, 6, 7]::smallint[]",
            name="ck_profiles_working_days",
        ),
        CheckConstraint(
            "working_hours_start < working_hours_end",
            name="ck_profiles_working_hours",
        ),
        CheckConstraint(
            "default_meeting_duration_minutes > 0",
            name="ck_profiles_meeting_duration",
        ),
    )

    user_id: Mapped[int] = mapped_column(
        ForeignKey(User.user_id, ondelete="CASCADE"), primary_key=True
    )
    avatar_url: Mapped[str | None]
    timezone: Mapped[str] = mapped_column(server_default="UTC")
    # ISO weekdays: Monday is 1 and Sunday is 7.
    working_days: Mapped[list[int]] = mapped_column(
        MutableList.as_mutable(ARRAY(SmallInteger)),
        server_default=text("ARRAY[1, 2, 3, 4, 5]::smallint[]"),
    )
    working_hours_start: Mapped[time] = mapped_column(server_default="09:30:00")
    working_hours_end: Mapped[time] = mapped_column(server_default="18:00:00")
    default_meeting_duration_minutes: Mapped[int] = mapped_column(server_default="30")

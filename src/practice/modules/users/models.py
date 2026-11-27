from sqlalchemy import CheckConstraint, Identity
from sqlalchemy.orm import Mapped, mapped_column

from practice.infrastructure.db.base import Base


class User(Base):
    __tablename__ = "users"
    __table_args__ = (
        CheckConstraint(
            "(username IS NULL) = (password_hash IS NULL)",
            name="ck_users_password_credentials",
        ),
    )

    user_id: Mapped[int] = mapped_column(Identity(), primary_key=True)
    name: Mapped[str]
    username: Mapped[str | None] = mapped_column(unique=True)
    password_hash: Mapped[str | None]
    role: Mapped[str] = mapped_column(server_default="user")

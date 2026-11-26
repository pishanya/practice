from sqlalchemy import Identity
from sqlalchemy.orm import Mapped, mapped_column

from practice.infrastructure.db.base import Base


class User(Base):
    __tablename__ = "users"

    user_id: Mapped[int] = mapped_column(Identity(), primary_key=True)
    name: Mapped[str]

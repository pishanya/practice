from dataclasses import dataclass, field
from datetime import datetime
from uuid import UUID


@dataclass(frozen=True)
class AuthSession:
    session_id: UUID
    user_id: int
    created_at: datetime
    expires_at: datetime
    revoked_at: datetime | None = None


@dataclass(frozen=True)
class RefreshToken:
    token_hash: bytes = field(repr=False)
    session_id: UUID
    issued_at: datetime
    used_at: datetime | None = None

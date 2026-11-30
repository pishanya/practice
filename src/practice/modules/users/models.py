from dataclasses import dataclass, field


@dataclass(frozen=True)
class User:
    user_id: int
    name: str
    username: str | None
    password_hash: str | None = field(repr=False)
    role: str

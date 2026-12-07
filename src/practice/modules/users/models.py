from dataclasses import dataclass


@dataclass(frozen=True)
class User:
    user_id: int
    name: str
    role: str

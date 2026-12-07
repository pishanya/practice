from asyncpg import Connection

from practice.modules.users.models import User


class UserRepository:
    def __init__(self, connection: Connection) -> None:
        self.connection = connection

    async def get_by_id(self, user_id: int) -> User | None:
        query = "SELECT user_id, name, role FROM users WHERE user_id = $1"
        row = await self.connection.fetchrow(query, user_id)
        return User(**dict(row)) if row is not None else None

    async def resolve_identity(self, issuer: str, subject: str, name: str) -> int:
        return await self.connection.fetchval(
            """
            INSERT INTO users (issuer, subject, name) VALUES ($1, $2, $3)
            ON CONFLICT (issuer, subject) DO UPDATE SET name = EXCLUDED.name
            RETURNING user_id
            """,
            issuer,
            subject,
            name,
        )

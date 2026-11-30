from asyncpg import Connection

from practice.modules.users.models import User


class UserRepository:
    def __init__(self, connection: Connection) -> None:
        self.connection = connection

    async def get_by_id(self, user_id: int) -> User | None:
        query = "SELECT * FROM users WHERE user_id = $1"
        row = await self.connection.fetchrow(query, user_id)
        return User(**dict(row)) if row is not None else None

    async def get_by_username(self, username: str) -> User | None:
        query = """
            SELECT user_id, name, username, password_hash, role
            FROM users
            WHERE username = $1
        """
        row = await self.connection.fetchrow(query, username)
        return User(**dict(row)) if row is not None else None

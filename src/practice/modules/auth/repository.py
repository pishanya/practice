from datetime import datetime
from uuid import UUID, uuid4

from asyncpg import Connection

from practice.modules.auth.models import AuthSession, RefreshToken


class AuthSessionRepository:
    def __init__(self, connection: Connection) -> None:
        self.connection = connection

    async def update_session(
        self,
        user_id: int,
        token_hash: bytes | None,
        expires_at: datetime,
        new_refresh_token_hash: bytes,
        now: datetime
    ) -> None:
        await self.connection.execute(
            """
                WITH revoked AS (
                    UPDATE auth_sessions AS a
                    SET revoked_at = $1
                    FROM refresh_tokens AS r
                    WHERE r.token_hash = $2 AND a.user_id = $3 AND r.session_id = a.session_id AND a.revoked_at IS NULL
                ), new_session AS (
                    INSERT INTO auth_sessions (
                        session_id,
                        user_id,
                        created_at,
                        expires_at
                    )
                    VALUES ($4, $3, $1, $5)
                    RETURNING session_id
                )
                INSERT INTO refresh_tokens (
                    token_hash,
                    session_id,
                    issued_at,
                    used_at
                )
                VALUES (
                    $6,
                    (select session_id from new_session),
                    $1,
                    null
                )
            """,
            now,
            token_hash,
            user_id,
            uuid4(),
            expires_at,
            new_refresh_token_hash
        )

    async def get_for_update_by_token_hash(self, token_hash: bytes) -> AuthSession | None:
        query = """
            SELECT s.*
            FROM auth_sessions AS s
            JOIN refresh_tokens AS t ON t.session_id = s.session_id
            WHERE t.token_hash = $1
            FOR UPDATE OF s
        """
        row = await self.connection.fetchrow(query, token_hash)
        return AuthSession(**dict(row)) if row is not None else None

    async def revoke(self, session_id: UUID, revoked_at: datetime) -> None:
        query = "UPDATE auth_sessions SET revoked_at = $2 WHERE session_id = $1"
        await self.connection.execute(query, session_id, revoked_at)


class RefreshTokenRepository:
    def __init__(self, connection: Connection) -> None:
        self.connection = connection

    async def add(self, token: RefreshToken) -> None:
        query = """
            INSERT INTO refresh_tokens (token_hash, session_id, issued_at, used_at)
            VALUES ($1, $2, $3, $4)
        """
        await self.connection.execute(
            query,
            token.token_hash,
            token.session_id,
            token.issued_at,
            token.used_at,
        )

    async def mark_used(self, token_hash: bytes, used_at: datetime) -> bool:
        query = """
            UPDATE refresh_tokens
            SET used_at = $2
            WHERE token_hash = $1 AND used_at IS NULL
            RETURNING session_id
        """
        session_id = await self.connection.fetchval(query, token_hash, used_at)
        return session_id is not None

from datetime import datetime

from asyncpg import Connection, InterfaceError, PostgresError, Record

from practice.modules.auth.exceptions import LogoutFailed


class AuthRepository:
    def __init__(self, connection: Connection):
        self.connection = connection

    def transaction(self):
        return self.connection.transaction(isolation="read_committed")

    async def save_attempt(self, state: str, browser: bytes, nonce: str, verifier: str):
        await self.connection.execute(
            "DELETE FROM oidc_attempts WHERE expires_at <= now()"
        )
        await self.connection.execute(
            "DELETE FROM browser_sessions WHERE expires_at <= now()"
        )
        await self.connection.execute(
            "INSERT INTO oidc_attempts (state, browser_hash, nonce, verifier) VALUES ($1,$2,$3,$4)",
            state,
            browser,
            nonce,
            verifier,
        )

    async def consume_attempt(self, state: str, browser: bytes) -> Record | None:
        return await self.connection.fetchrow(
            """DELETE FROM oidc_attempts WHERE state=$1 AND browser_hash=$2 AND expires_at > now()
               RETURNING nonce, verifier""",
            state,
            browser,
        )

    async def add_session(
        self,
        cookie: bytes,
        user_id: int,
        sid: str | None,
        encrypted_id_token: bytes,
        expires_at: datetime,
    ) -> None:
        await self.connection.execute(
            """INSERT INTO browser_sessions
               (cookie_hash, user_id, sid, id_token_ciphertext, expires_at)
               VALUES ($1,$2,$3,$4,$5)""",
            cookie,
            user_id,
            sid,
            encrypted_id_token,
            expires_at,
        )

    async def active_user(self, cookie: bytes, issuer: str) -> int | None:
        return await self.connection.fetchval(
            """SELECT s.user_id FROM browser_sessions s JOIN users u ON u.user_id=s.user_id
               WHERE s.cookie_hash=$1 AND u.issuer=$2 AND s.logout_state_hash IS NULL AND s.expires_at > now()""",
            cookie,
            issuer,
        )

    async def revoke(self, cookie: bytes) -> None:
        await self.connection.execute(
            "DELETE FROM browser_sessions WHERE cookie_hash=$1", cookie
        )

    async def begin_logout(
        self, cookie: bytes, state_hash: bytes, issuer: str
    ) -> bytes | None:
        # Keep the row for the browser callback, but immediately disable API access.
        return await self.connection.fetchval(
            """UPDATE browser_sessions SET logout_state_hash=$2, expires_at=now()+interval '5 minutes'
               FROM users u WHERE cookie_hash=$1 AND browser_sessions.user_id=u.user_id
               AND u.issuer=$3 AND logout_state_hash IS NULL RETURNING id_token_ciphertext""",
            cookie,
            state_hash,
            issuer,
        )

    async def finish_logout(self, cookie: bytes, state_hash: bytes) -> bool:
        return (
            await self.connection.fetchval(
                """DELETE FROM browser_sessions WHERE cookie_hash=$1 AND logout_state_hash=$2
               AND expires_at > now() RETURNING true""",
                cookie,
                state_hash,
            )
            is True
        )

    async def accept_logout(
        self, issuer: str, jti: str, sid: str | None, subject: str | None
    ) -> bool:
        try:
            async with self.transaction():
                await self.connection.execute(
                    "DELETE FROM received_logouts WHERE expires_at <= now()"
                )
                first = await self.connection.fetchval(
                    """INSERT INTO received_logouts (issuer, jti, expires_at)
                       VALUES ($1,$2,now()+interval '3 minutes')
                       ON CONFLICT DO NOTHING RETURNING true""",
                    issuer,
                    jti,
                )
                if not first:
                    return await self.connection.fetchval(
                        "SELECT matched FROM received_logouts WHERE issuer=$1 AND jti=$2",
                        issuer,
                        jti,
                    )
                rows = await self.connection.fetch(
                    """UPDATE browser_sessions s SET expires_at = CASE WHEN s.logout_state_hash IS NULL
                           THEN now() ELSE s.expires_at END
                       FROM users u WHERE s.user_id=u.user_id AND u.issuer=$1
                       AND ($2::text IS NULL OR s.sid=$2)
                       AND ($3::text IS NULL OR u.subject=$3)
                       AND s.expires_at > now() RETURNING s.user_id""",
                    issuer,
                    sid,
                    subject,
                )
                if rows:
                    await self.connection.execute(
                        "UPDATE received_logouts SET matched=true WHERE issuer=$1 AND jti=$2",
                        issuer,
                        jti,
                    )
                return bool(rows)
        except (PostgresError, InterfaceError, OSError):
            raise LogoutFailed from None

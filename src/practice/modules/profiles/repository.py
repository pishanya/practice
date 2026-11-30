from asyncpg import Connection, ForeignKeyViolationError, UniqueViolationError

from practice.modules.profiles.exceptions import ProfileAlreadyExistsError, ProfileUserNotFoundError
from practice.modules.profiles.models import Profile


class ProfileRepository:
    def __init__(self, connection: Connection) -> None:
        self.connection = connection

    async def get_by_user_id(self, user_id: int) -> Profile | None:
        query = """
            SELECT user_id, avatar_url, timezone, working_days, working_hours_start,
                   working_hours_end, default_meeting_duration_minutes
            FROM profiles
            WHERE user_id = $1
        """
        row = await self.connection.fetchrow(query, user_id)
        return Profile(**dict(row)) if row is not None else None

    async def add(self, profile: Profile) -> Profile:
        query = """
            INSERT INTO profiles (
                user_id, avatar_url, timezone, working_days, working_hours_start,
                working_hours_end, default_meeting_duration_minutes
            )
            VALUES ($1, $2, $3, $4, $5, $6, $7)
            RETURNING user_id, avatar_url, timezone, working_days, working_hours_start,
                      working_hours_end, default_meeting_duration_minutes
        """
        try:
            row = await self.connection.fetchrow(
                query,
                profile.user_id,
                profile.avatar_url,
                profile.timezone,
                profile.working_days,
                profile.working_hours_start,
                profile.working_hours_end,
                profile.default_meeting_duration_minutes,
            )
        except UniqueViolationError as exc:
            raise ProfileAlreadyExistsError from exc
        except ForeignKeyViolationError as exc:
            raise ProfileUserNotFoundError from exc
        if row is None:
            raise RuntimeError("ProfileRepository.add must return the inserted profile")
        return Profile(**dict(row))

from advanced_alchemy.repository import SQLAlchemyAsyncRepository

from practice.modules.profiles.models import Profile


class ProfileRepository(SQLAlchemyAsyncRepository[Profile]):
    id_attribute = "user_id"

from advanced_alchemy.repository import SQLAlchemyAsyncRepository

from practice.modules.users.models import User


class UserRepository(SQLAlchemyAsyncRepository[User]):
    id_attribute = "user_id"

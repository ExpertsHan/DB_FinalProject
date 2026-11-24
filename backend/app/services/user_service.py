from app.core.database import get_connection
from app.repositories.user_repository import UserRepository
from app.responses.user import UserResponse


class UserService:
    """使用者列表。"""

    def list_users(self) -> list[UserResponse]:
        # with 區塊結束時會自動關閉連線
        with get_connection() as conn:
            rows = UserRepository(conn).list_all()

        # 把每一列轉成 API 回應格式
        return [UserResponse(user_id=row["user_id"], name=row["name"]) for row in rows]

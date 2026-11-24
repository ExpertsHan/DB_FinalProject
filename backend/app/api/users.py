from fastapi import APIRouter

from app.services.user_service import UserService

router = APIRouter()
user_service = UserService()


@router.get("/users")
def list_users():
    """GET /users：回傳所有使用者。"""
    return user_service.list_users()

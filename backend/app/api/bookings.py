from typing import Any

from fastapi import APIRouter, Depends

from app.api.json_body import read_json_body
from app.services.booking_service import BookingService

router = APIRouter()
booking_service = BookingService()


@router.post("/bookings")
def create_booking(body: Any = Depends(read_json_body)):
    """POST /bookings：建立訂單並自動配位。"""
    return booking_service.create_booking(body)


@router.get("/bookings")
def list_bookings(user_id: str | None = None, booking_id: str | None = None):
    """GET /bookings：查詢使用者的全部訂單，或指定的一筆訂單。"""
    return booking_service.list_bookings(user_id, booking_id)


@router.post("/bookings/{booking_id}/cancel")
def cancel_booking(booking_id: str, body: Any = Depends(read_json_body)):
    """POST /bookings/{booking_id}/cancel：取消整筆訂單。"""
    return booking_service.cancel_booking(booking_id, body)

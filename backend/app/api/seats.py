from fastapi import APIRouter

from app.services.seat_service import SeatService

router = APIRouter()
seat_service = SeatService()


@router.get("/seats")
def list_available_seats(
    train_no: str | None = None,
    date: str | None = None,
    from_station_id: str | None = None,
    to_station_id: str | None = None,
):
    """GET /seats：查詢指定乘車區間的可用座位。"""
    return seat_service.list_available(train_no, date, from_station_id, to_station_id)

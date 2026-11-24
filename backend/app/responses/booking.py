from dataclasses import dataclass
from typing import Any

from app.responses.seat import SeatResponse, to_seat_response


@dataclass
class BookingResponse:
    """建立訂單、取消訂單、查詢訂單共用的訂單格式。"""

    booking_id: str
    user_id: str
    train_no: str
    date: str
    from_station_id: str
    to_station_id: str
    departure_time: str
    arrival_time: str
    seat_count: int
    seats: list[SeatResponse]
    preference: str | None
    preference_met: bool | None
    adjacent_met: bool | None
    status: str


def to_booking_response(
    row: dict[str, Any], seat_rows: list[dict[str, Any]]
) -> BookingResponse:
    """把資料庫的訂單列 + 座位列，轉成 API 回應格式。

    preference_met / adjacent_met：
      - 沒有指定 → null
      - 有指定 → true（因為配不到時訂單根本不會建立，所以存在的訂單一定是達成的）
    """
    return BookingResponse(
        booking_id=row["booking_id"],
        user_id=row["user_id"],
        train_no=row["train_no"],
        date=row["travel_date"].isoformat(),
        from_station_id=row["from_station_id"],
        to_station_id=row["to_station_id"],
        departure_time=row["departure_time"],
        arrival_time=row["arrival_time"],
        seat_count=row["seat_count"],
        seats=[to_seat_response(seat) for seat in seat_rows],
        preference=row["preference"],
        preference_met=True if row["preference"] is not None else None,
        adjacent_met=True if row["adjacent"] else None,
        status=row["status"],
    )

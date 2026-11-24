from dataclasses import dataclass
from typing import Any


@dataclass
class SeatResponse:
    """一個座位的格式，例如 {"seat_id": "2-3A", "car_no": 2, "row_no": 3, ...}。"""

    seat_id: str
    car_no: int
    row_no: int
    seat_letter: str


@dataclass
class SeatAvailabilityResponse:
    """GET /seats 的格式。"""

    available_seat_count: int
    seats: list[SeatResponse]


def to_seat_response(row: dict[str, Any]) -> SeatResponse:
    """把資料庫的一列（car_no, row_no, seat_letter）轉成座位格式。

    座位編號 =「車廂-排座位」，例如第 3 車第 4 排 A 座 → "3-4A"
    """
    return SeatResponse(
        seat_id=f"{row['car_no']}-{row['row_no']}{row['seat_letter']}",
        car_no=row["car_no"],
        row_no=row["row_no"],
        seat_letter=row["seat_letter"],
    )

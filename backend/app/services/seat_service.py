from typing import Any

from app.core.database import get_connection
from app.core.validators import parse_date, require_text
from app.repositories.seat_repository import SeatRepository
from app.responses.seat import SeatAvailabilityResponse, to_seat_response
from app.services.trip_checker import check_trip


class SeatService:
    """B3 座位可用性。"""

    def list_available(
        self, train_no: Any, date_text: Any, from_station_id: Any, to_station_id: Any
    ) -> SeatAvailabilityResponse:
        train_no = require_text(train_no, "train_no")
        travel_date = parse_date(date_text, "date")
        from_id = require_text(from_station_id, "from_station_id")
        to_id = require_text(to_station_id, "to_station_id")

        with get_connection() as conn:
            trip = check_trip(conn, train_no, travel_date, from_id, to_id)
            rows = SeatRepository(conn).list_available(
                trip.train_no, trip.travel_date, trip.from_seq, trip.to_seq
            )

        seats = [to_seat_response(row) for row in rows]
        return SeatAvailabilityResponse(available_seat_count=len(seats), seats=seats)

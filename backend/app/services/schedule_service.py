from typing import Any

from app.core.database import get_connection
from app.core.validators import parse_date, parse_optional_time, require_text
from app.repositories.seat_repository import SeatRepository
from app.repositories.train_repository import TrainRepository
from app.responses.schedule import ScheduleResponse
from app.services.trip_checker import check_stations, in_service_period


class ScheduleService:
    """B2 車次查詢。"""

    def search(
        self,
        date_text: Any,
        from_station_id: Any,
        to_station_id: Any,
        time_from_text: Any,
        time_to_text: Any,
    ) -> list[ScheduleResponse]:
        # 1. 檢查參數格式（錯誤 → 422）
        travel_date = parse_date(date_text, "date")
        from_id = require_text(from_station_id, "from_station_id")
        to_id = require_text(to_station_id, "to_station_id")
        time_from = parse_optional_time(time_from_text, "departure_time_from")
        time_to = parse_optional_time(time_to_text, "departure_time_to")

        with get_connection() as conn:
            # 2. 起迄站要存在且不同（錯誤 → 422）
            check_stations(conn, from_id, to_id)

            # 3. 不在營運期間 → 沒有任何車次，回傳空列表
            if not in_service_period(travel_date):
                return []

            # 4. 找出符合的車次，再逐一計算這段區間的剩餘座位
            trains = TrainRepository(conn).find_schedules(
                travel_date.isoweekday(), from_id, to_id, time_from, time_to
            )
            seat_repo = SeatRepository(conn)
            results = []
            for train in trains:
                available = seat_repo.list_available(
                    train["train_no"], travel_date, train["from_seq"], train["to_seq"]
                )
                results.append(
                    ScheduleResponse(
                        train_no=train["train_no"],
                        date=travel_date.isoformat(),
                        departure_time=train["departure_time"],
                        arrival_time=train["arrival_time"],
                        remain_seats=len(available),
                    )
                )
        return results

from dataclasses import dataclass


@dataclass
class ScheduleResponse:
    """GET /schedules 每一筆的格式。"""

    train_no: str
    date: str
    departure_time: str
    arrival_time: str
    remain_seats: int

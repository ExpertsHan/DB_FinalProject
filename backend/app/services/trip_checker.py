"""檢查「車次 + 日期 + 起迄站」是否合法，查詢座位與訂票都會用到。

檢查順序（對應規格的狀態碼）：
1. 起站、迄站必須存在，而且不能相同               → 否則 422
2. 日期在營運期間內，且車次在那天有行駛           → 否則 404
3. 車次有停靠起站與迄站，而且先停起站、後停迄站   → 否則 422
"""

from dataclasses import dataclass
from datetime import date

import psycopg

from app.core import config
from app.core.errors import invalid_parameter, not_found
from app.repositories.station_repository import StationRepository
from app.repositories.train_repository import TrainRepository


@dataclass
class Trip:
    """通過檢查的乘車資訊。"""

    train_no: str
    travel_date: date
    from_station_id: str
    to_station_id: str
    from_seq: int  # 起站的停靠序號
    to_seq: int  # 迄站的停靠序號
    departure_time: str
    arrival_time: str


def in_service_period(travel_date: date) -> bool:
    return config.SERVICE_START <= travel_date <= config.SERVICE_END


def check_stations(conn: psycopg.Connection, from_id: str, to_id: str) -> None:
    """起迄站都要存在，而且不能是同一站。"""
    stations = StationRepository(conn)
    if not stations.exists(from_id):
        raise invalid_parameter(f"起站 {from_id} 不存在")
    if not stations.exists(to_id):
        raise invalid_parameter(f"迄站 {to_id} 不存在")
    if from_id == to_id:
        raise invalid_parameter("起站與迄站不能相同")


def check_trip(
    conn: psycopg.Connection,
    train_no: str,
    travel_date: date,
    from_id: str,
    to_id: str,
) -> Trip:
    check_stations(conn, from_id, to_id)

    trains = TrainRepository(conn)
    # isoweekday()：週一 = 1 … 週日 = 7，剛好對應 days 欄位的寫法
    if not in_service_period(travel_date) or not trains.runs_on(
        train_no, travel_date.isoweekday()
    ):
        raise not_found(f"車次 {train_no} 在 {travel_date} 不存在或不行駛")

    from_stop = trains.find_stop(train_no, from_id)
    to_stop = trains.find_stop(train_no, to_id)
    if from_stop is None or to_stop is None:
        raise invalid_parameter(f"車次 {train_no} 沒有停靠起站或迄站")
    if from_stop["stop_seq"] >= to_stop["stop_seq"]:
        raise invalid_parameter("起站必須在迄站之前（行駛方向不符）")

    return Trip(
        train_no=train_no,
        travel_date=travel_date,
        from_station_id=from_id,
        to_station_id=to_id,
        from_seq=from_stop["stop_seq"],
        to_seq=to_stop["stop_seq"],
        departure_time=from_stop["stop_time"],
        arrival_time=to_stop["stop_time"],
    )

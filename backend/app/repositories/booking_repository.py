from datetime import date
from typing import Any

import psycopg

# 查訂單時共用的 SELECT：順便從 train_stops 取出出發、抵達時間
BOOKING_SELECT = """
    SELECT b.booking_id, b.user_id, b.train_no, b.travel_date,
           b.from_station_id, b.to_station_id,
           to_char(fs.stop_time, 'HH24:MI') AS departure_time,
           to_char(ts.stop_time, 'HH24:MI') AS arrival_time,
           b.seat_count, b.preference, b.adjacent, b.status
    FROM bookings b
    JOIN train_stops fs ON fs.train_no = b.train_no AND fs.station_id = b.from_station_id
    JOIN train_stops ts ON ts.train_no = b.train_no AND ts.station_id = b.to_station_id
"""


class BookingRepository:
    """bookings、tickets 資料表的存取。"""

    def __init__(self, conn: psycopg.Connection):
        self.conn = conn

    def next_booking_id(self) -> str:
        """產生新的訂單編號，例如 B0001。

        nextval() 由資料庫保證：就算很多人同時訂票，也不會拿到同一個號碼。
        """
        row = self.conn.execute("SELECT nextval('booking_no_seq') AS n").fetchone()
        return f"B{row['n']:04d}"

    def insert_booking(
        self,
        booking_id: str,
        user_id: str,
        train_no: str,
        travel_date: date,
        from_station_id: str,
        to_station_id: str,
        seat_count: int,
        preference: str | None,
        adjacent: bool,
    ) -> None:
        self.conn.execute(
            """
            INSERT INTO bookings (booking_id, user_id, train_no, travel_date,
                                  from_station_id, to_station_id, seat_count,
                                  preference, adjacent)
            VALUES (%s, %s, %s, %s, %s, %s, %s, %s, %s)
            """,
            (
                booking_id,
                user_id,
                train_no,
                travel_date,
                from_station_id,
                to_station_id,
                seat_count,
                preference,
                adjacent,
            ),
        )

    def insert_ticket(
        self, booking_id: str, train_no: str, car_no: int, row_no: int, letter: str
    ) -> None:
        self.conn.execute(
            """
            INSERT INTO tickets (booking_id, train_no, car_no, row_no, seat_letter)
            VALUES (%s, %s, %s, %s, %s)
            """,
            (booking_id, train_no, car_no, row_no, letter),
        )

    def find_by_user(
        self, user_id: str, booking_id: str | None = None
    ) -> list[dict[str, Any]]:
        """查某使用者的訂單；有給 booking_id 就只查那一筆。"""
        query = BOOKING_SELECT + " WHERE b.user_id = %s"
        params: list[Any] = [user_id]
        if booking_id is not None:
            query += " AND b.booking_id = %s"
            params.append(booking_id)
        query += " ORDER BY b.created_at, b.booking_id"
        return self.conn.execute(query, params).fetchall()

    def list_seats(self, booking_id: str) -> list[dict[str, Any]]:
        """查某筆訂單的所有座位。"""
        return self.conn.execute(
            """
            SELECT car_no, row_no, seat_letter
            FROM tickets
            WHERE booking_id = %s
            ORDER BY car_no, row_no, seat_letter
            """,
            (booking_id,),
        ).fetchall()

    def lock_booking(self, booking_id: str, user_id: str) -> dict[str, Any] | None:
        """鎖住某使用者的某筆訂單（SELECT ... FOR UPDATE），回傳它目前的狀態。

        若兩個取消請求同時進來，第二個會等第一個 COMMIT，
        然後看到 status 已經是 cancelled → 回傳 ALREADY_CANCELLED。
        """
        return self.conn.execute(
            """
            SELECT booking_id, status
            FROM bookings
            WHERE booking_id = %s AND user_id = %s
            FOR UPDATE
            """,
            (booking_id, user_id),
        ).fetchone()

    def mark_cancelled(self, booking_id: str) -> None:
        self.conn.execute(
            """
            UPDATE bookings
            SET status = 'cancelled', cancelled_at = now()
            WHERE booking_id = %s
            """,
            (booking_id,),
        )

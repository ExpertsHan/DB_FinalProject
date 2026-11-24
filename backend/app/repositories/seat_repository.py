from datetime import date
from typing import Any

import psycopg


class SeatRepository:
    """座位相關查詢。"""

    def __init__(self, conn: psycopg.Connection):
        self.conn = conn

    def list_available(
        self, train_no: str, travel_date: date, from_seq: int, to_seq: int
    ) -> list[dict[str, Any]]:
        """列出在 [from_seq, to_seq) 這整段都沒被有效車票占用的座位。

        兩個區間「重疊」的條件：已售的起站 < 我的迄站，而且 已售的迄站 > 我的起站。
        例：已售 臺北(1)→臺中(5)
            板橋(2)→新竹(4)：1 < 4 且 5 > 2 → 重疊，不能賣
            臺中(5)→左營(8)：1 < 8 但 5 > 5 不成立 → 只是相接，可以賣
        """
        return self.conn.execute(
            """
            SELECT s.car_no, s.row_no, s.seat_letter
            FROM seats s
            WHERE s.train_no = %(train_no)s
              AND NOT EXISTS (
                  -- 子查詢：找有沒有「同座位、同日期、仍有效、區間重疊」的車票
                  SELECT 1
                  FROM tickets t
                  JOIN bookings b     ON b.booking_id = t.booking_id
                  JOIN train_stops fs ON fs.train_no = b.train_no
                                     AND fs.station_id = b.from_station_id
                  JOIN train_stops ts ON ts.train_no = b.train_no
                                     AND ts.station_id = b.to_station_id
                  WHERE t.train_no    = s.train_no
                    AND t.car_no      = s.car_no
                    AND t.row_no      = s.row_no
                    AND t.seat_letter = s.seat_letter
                    AND b.travel_date = %(travel_date)s
                    AND b.status      = 'confirmed'
                    AND fs.stop_seq   < %(to_seq)s
                    AND ts.stop_seq   > %(from_seq)s
              )
            ORDER BY s.car_no, s.row_no, s.seat_letter
            """,
            {
                "train_no": train_no,
                "travel_date": travel_date,
                "from_seq": from_seq,
                "to_seq": to_seq,
            },
        ).fetchall()

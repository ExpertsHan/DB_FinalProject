from datetime import time
from typing import Any

import psycopg


class TrainRepository:
    """車次相關資料表（trains、train_days、train_stops）的存取。"""

    def __init__(self, conn: psycopg.Connection):
        self.conn = conn

    def runs_on(self, train_no: str, weekday: int) -> bool:
        """車次存在，而且在這個星期幾有行駛嗎？"""
        row = self.conn.execute(
            "SELECT 1 FROM train_days WHERE train_no = %s AND weekday = %s",
            (train_no, weekday),
        ).fetchone()
        return row is not None

    def find_stop(self, train_no: str, station_id: str) -> dict[str, Any] | None:
        """查某車次在某站的停靠資料；沒停靠就回傳 None。"""
        return self.conn.execute(
            """
            SELECT stop_seq, to_char(stop_time, 'HH24:MI') AS stop_time
            FROM train_stops
            WHERE train_no = %s AND station_id = %s
            """,
            (train_no, station_id),
        ).fetchone()

    def find_schedules(
        self,
        weekday: int,
        from_station_id: str,
        to_station_id: str,
        time_from: time | None,
        time_to: time | None,
    ) -> list[dict[str, Any]]:
        """找出「當天有行駛」而且「先停起站、後停迄站」的車次。

        fs = 起站的停靠資料（from stop），ts = 迄站的停靠資料（to stop）
        """
        query = """
            SELECT d.train_no,
                   fs.stop_seq AS from_seq,
                   ts.stop_seq AS to_seq,
                   to_char(fs.stop_time, 'HH24:MI') AS departure_time,
                   to_char(ts.stop_time, 'HH24:MI') AS arrival_time
            FROM train_days d
            JOIN train_stops fs ON fs.train_no = d.train_no AND fs.station_id = %s
            JOIN train_stops ts ON ts.train_no = d.train_no AND ts.station_id = %s
            WHERE d.weekday = %s
              AND fs.stop_seq < ts.stop_seq
        """
        params: list[Any] = [from_station_id, to_station_id, weekday]

        # 出發時間篩選用「起站」的發車時間；沒給就不限
        if time_from is not None:
            query += " AND fs.stop_time >= %s"
            params.append(time_from)
        if time_to is not None:
            query += " AND fs.stop_time <= %s"
            params.append(time_to)

        query += " ORDER BY fs.stop_time, d.train_no"
        return self.conn.execute(query, params).fetchall()

    def lock_train(self, train_no: str) -> None:
        """鎖住這個車次（SELECT ... FOR UPDATE）。

        同一個車次的訂票交易必須排隊：先拿到鎖的人做完並 COMMIT 之後，
        下一個人才能繼續，而且會看到前一個人剛訂走的座位。
        鎖會在交易 COMMIT 或 ROLLBACK 時自動釋放。
        """
        self.conn.execute(
            "SELECT train_no FROM trains WHERE train_no = %s FOR UPDATE",
            (train_no,),
        )

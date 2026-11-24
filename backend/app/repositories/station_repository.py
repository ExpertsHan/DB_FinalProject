from typing import Any

import psycopg


class StationRepository:
    """stations 資料表的存取。"""

    def __init__(self, conn: psycopg.Connection):
        self.conn = conn

    def list_all(self) -> list[dict[str, Any]]:
        """列出所有車站，由北往南（seq 由小到大）。"""
        return self.conn.execute(
            "SELECT station_id, name FROM stations ORDER BY seq"
        ).fetchall()

    def exists(self, station_id: str) -> bool:
        row = self.conn.execute(
            "SELECT 1 FROM stations WHERE station_id = %s", (station_id,)
        ).fetchone()
        return row is not None

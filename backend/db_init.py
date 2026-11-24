"""建立資料表並匯入 CSV（只在資料庫還沒初始化時執行）。

執行順序：
1. 執行 schema/schema.sql 建立所有資料表
2. 匯入 users.csv、stations.csv（欄位與資料表相同，直接匯入）
3. 讀 timetable.csv，拆成 trains、train_days、train_stops 三張表
4. 依每個車次的車廂數，產生 seats 座位資料

整個過程包在同一個交易裡，任何一步失敗就全部 ROLLBACK，
不會留下「表建好了但資料只匯入一半」的狀況。
"""

import csv
import logging
from datetime import datetime

import psycopg
from psycopg import sql  # 安全地組出含有資料表名稱、欄位名稱的 SQL

from app.core import config
from app.core.database import get_connection

logger = logging.getLogger("db_init")

# 欄位與資料表完全相同、可以直接匯入的 CSV（檔名 = 資料表名稱）
SIMPLE_TABLES = ["users", "stations"]

# timetable.csv 中，車站欄位之前的固定欄位
TIMETABLE_FIXED_COLUMNS = ["train_no", "direction", "days", "cars"]

# 每節車廂的座位配置：4 排，每排 A~E
ROWS_PER_CAR = 4
SEAT_LETTERS = ["A", "B", "C", "D", "E"]


def is_initialized(conn: psycopg.Connection) -> bool:
    """檢查資料庫是否已經初始化過（users 表存在就代表初始化成功過）。"""
    row = conn.execute("SELECT to_regclass('users') IS NOT NULL AS ok").fetchone()
    return row["ok"]


def read_csv(filename: str) -> tuple[list[str], list[list[str | None]]]:
    """讀取 data/ 底下的 CSV，回傳 (欄位名稱, 資料列)。

    - 欄位名稱與值都會去掉前後空白
    - 空字串轉成 None（寫進資料庫就是 NULL）
    - 完全空白的列（例如 Excel 留下的 ",,,"）會被略過
    """
    path = config.DATA_DIR / filename
    # utf-8-sig 會自動去掉 Excel 存檔時加在開頭的 BOM
    with path.open(encoding="utf-8-sig", newline="") as f:
        reader = csv.reader(f)
        columns = [name.strip() for name in next(reader)]
        rows = []
        for row in reader:
            if not any(value.strip() for value in row):
                continue
            rows.append([value.strip() or None for value in row])
    return columns, rows


def import_simple_table(conn: psycopg.Connection, table: str) -> None:
    """把 data/<table>.csv 直接匯入同名資料表。"""
    columns, rows = read_csv(f"{table}.csv")

    # 組出：INSERT INTO table (col1, col2, ...) VALUES (%s, %s, ...)
    # sql.Identifier 會替名稱加上引號，避免 SQL injection
    query = sql.SQL("INSERT INTO {} ({}) VALUES ({})").format(
        sql.Identifier(table),
        sql.SQL(", ").join(map(sql.Identifier, columns)),
        sql.SQL(", ").join(sql.Placeholder() * len(columns)),
    )
    with conn.cursor() as cur:
        cur.executemany(query, rows)
    logger.info("import %s.csv: %d rows", table, len(rows))


def import_timetable(conn: psycopg.Connection) -> None:
    """把 timetable.csv 拆成 trains、train_days、train_stops，並產生 seats。

    timetable.csv 一列是一個車次，例如：
        train_no,direction,days,cars,TPE,BAQ,...,ZUY
        0601,S,1234567,2,06:30,06:38,...,08:20
    車站欄位有時間代表有停靠；空白代表不停靠。
    """
    columns, rows = read_csv("timetable.csv")
    station_columns = columns[len(TIMETABLE_FIXED_COLUMNS) :]

    # 從資料庫讀出每個車站由北往南的順序 seq，用來決定停靠順序
    station_seq = {
        row["station_id"]: row["seq"]
        for row in conn.execute("SELECT station_id, seq FROM stations").fetchall()
    }
    for station_id in station_columns:
        if station_id not in station_seq:
            raise ValueError(f"timetable.csv 的車站 {station_id} 不在 stations.csv 中")

    train_rows = []
    day_rows = []
    stop_rows = []
    seat_rows = []

    for row in rows:
        # 列尾若缺欄位，補成 None
        row = row + [None] * (len(columns) - len(row))
        train_no, direction, days, cars = row[:4]
        cars = int(cars)
        train_rows.append((train_no, direction, cars))

        # days："12345" → 1, 2, 3, 4, 5（set 去除重複）
        for weekday in sorted(set(days)):
            day_rows.append((train_no, int(weekday)))

        # 找出有停靠的站：(車站代碼, 時間)
        stops = []
        for station_id, value in zip(station_columns, row[4:], strict=True):
            if value is not None:
                stop_time = datetime.strptime(value, "%H:%M").time()
                stops.append((station_id, stop_time))

        # 南下：seq 小的先停；北上：seq 大的先停
        stops.sort(key=lambda stop: station_seq[stop[0]], reverse=(direction == "N"))
        for index, (station_id, stop_time) in enumerate(stops, start=1):
            stop_rows.append((train_no, station_id, index, stop_time))

        # 產生座位：每節車廂 4 排 × A~E
        for car_no in range(1, cars + 1):
            for row_no in range(1, ROWS_PER_CAR + 1):
                for letter in SEAT_LETTERS:
                    seat_rows.append((train_no, car_no, row_no, letter))

    with conn.cursor() as cur:
        cur.executemany(
            "INSERT INTO trains (train_no, direction, cars) VALUES (%s, %s, %s)",
            train_rows,
        )
        cur.executemany(
            "INSERT INTO train_days (train_no, weekday) VALUES (%s, %s)",
            day_rows,
        )
        cur.executemany(
            "INSERT INTO train_stops (train_no, station_id, stop_seq, stop_time)"
            " VALUES (%s, %s, %s, %s)",
            stop_rows,
        )
        cur.executemany(
            "INSERT INTO seats (train_no, car_no, row_no, seat_letter)"
            " VALUES (%s, %s, %s, %s)",
            seat_rows,
        )
    logger.info(
        "import timetable.csv: %d trains, %d stops, %d seats",
        len(train_rows),
        len(stop_rows),
        len(seat_rows),
    )


def main() -> None:
    logging.basicConfig(
        level=config.LOG_LEVEL,
        format="%(asctime)s [%(levelname)s] %(name)s: %(message)s",
    )

    with get_connection() as conn:
        if is_initialized(conn):
            logger.info("database already initialized, skip")
            return

        # 明確開始交易；任何一步出錯就 ROLLBACK
        conn.execute("BEGIN")
        try:
            logger.info("run %s", config.SCHEMA_FILE.name)
            conn.execute(config.SCHEMA_FILE.read_text(encoding="utf-8"))

            for table in SIMPLE_TABLES:
                import_simple_table(conn, table)
            import_timetable(conn)

            conn.execute("COMMIT")
        except Exception:
            conn.execute("ROLLBACK")
            raise

    logger.info("database initialized")


if __name__ == "__main__":
    main()

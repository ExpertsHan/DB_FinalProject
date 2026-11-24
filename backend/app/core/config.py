import os
from datetime import date
from pathlib import Path

from dotenv import load_dotenv  # 把 .env 的內容載入成環境變數

# backend/ 資料夾的路徑
BACKEND_DIR = Path(__file__).resolve().parents[2]
# 專案根目錄
ROOT_DIR = BACKEND_DIR.parent
# 建表 SQL 檔
SCHEMA_FILE = ROOT_DIR / "schema" / "schema.sql"
# CSV 資料夾
DATA_DIR = ROOT_DIR / "data"

# 載入專案根目錄的 .env
load_dotenv(ROOT_DIR / ".env")

# os.environ.get(名稱, 預設值)：有設定就用設定值，沒有就用預設值

# 除錯模式：環境變數都是字串，所以跟 "true" 比較
DEBUG = os.environ.get("DEBUG", "false").lower() == "true"

# 最低 log 等級：DEBUG、INFO、WARNING、ERROR 或 CRITICAL
LOG_LEVEL = os.environ.get("LOG_LEVEL", "INFO").upper()

# 資料庫連線資訊
DB_HOST = os.environ.get("DB_HOST", "localhost")
# 本機執行時預設連 localhost:15432（docker-compose 對外開放的埠）；
# 容器內由 docker-compose.yml 設成 DB_PORT=5432，連服務 db 的內部埠
DB_PORT = int(os.environ.get("DB_PORT", "15432"))
DB_NAME = os.environ.get("DB_NAME", "mini_thsr")
DB_USER = os.environ.get("DB_USER", "postgres")
DB_PASSWORD = os.environ.get("DB_PASSWORD", "postgres")

# 營運期間（作業規格附錄 A）：只有這段期間內的日期有車
SERVICE_START = date(2026, 12, 1)
SERVICE_END = date(2027, 1, 31)

# 一筆訂單最多幾張票
MAX_SEATS_PER_BOOKING = 5

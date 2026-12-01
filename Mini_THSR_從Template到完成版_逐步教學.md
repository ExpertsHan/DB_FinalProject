# Mini THSR 高鐵訂票系統：從助教 Template 到完成版的逐步教學

> 比對對象：
> - **Template**：`DB_FinalProject_template_2.zip`（助教給的起始範本）
> - **完成版**：`DB_FinalProject-main.zip`（同學完成的專案）
>
> 這份教學依照「**每做完一步，系統都還能跑、而且能驗證**」的順序排列。每一步都寫了：要改哪些檔案、怎麼改（附程式碼）、**用途**（為什麼要這樣做），以及**結果**（做完之後應該看到什麼）。
>
> 我已把完成版放在本機 PostgreSQL 16 + FastAPI 上實際跑過一次：CSV 匯入筆數、各 API 回應、同學寫的 96 項自動測試（**96 通過、0 失敗**），以及「拿掉鎖會不會超賣」的實驗，結果都寫在對應步驟與附錄 A。

---

## 目錄

- [0. 先看全貌](#0-先看全貌)
- [步驟 1：讓專案不需要 .env 也能一鍵啟動](#步驟-1讓專案不需要-env-也能一鍵啟動)
- [步驟 2：（選擇性）後端框架由 Flask 換成 FastAPI](#步驟-2選擇性後端框架由-flask-換成-fastapi)
- [步驟 3：建立共用基礎：錯誤格式、參數驗證、JSON 讀取](#步驟-3建立共用基礎錯誤格式參數驗證json-讀取)
- [步驟 4：設計資料庫 schema.sql](#步驟-4設計資料庫-schemasql)
- [步驟 5：擴充 db_init.py，匯入所有 CSV](#步驟-5擴充-db_initpy匯入所有-csv)
- [步驟 6：B1 GET /stations（第一次完整走過四層）](#步驟-6b1-get-stations第一次完整走過四層)
- [步驟 7：共用的乘車區間檢查 trip_checker](#步驟-7共用的乘車區間檢查-trip_checker)
- [步驟 8：B3 GET /seats（區間重疊判斷）](#步驟-8b3-get-seats區間重疊判斷)
- [步驟 9：B2 GET /schedules](#步驟-9b2-get-schedules)
- [步驟 10：B4 POST /bookings（配位 + 交易 + 鎖）](#步驟-10b4-post-bookings配位--交易--鎖)
- [步驟 11：B5 查詢訂單、B6 取消訂單](#步驟-11b5-查詢訂單b6-取消訂單)
- [步驟 12：前端串接（Nginx + main.js + HTML）](#步驟-12前端串接nginx--mainjs--html)
- [步驟 13：自動測試](#步驟-13自動測試)
- [步驟 14：文件與繳交打包](#步驟-14文件與繳交打包)
- [附錄 A：我實際跑過的驗證結果](#附錄-a我實際跑過的驗證結果)
- [附錄 B：同學 ZIP 裡不要照抄的東西](#附錄-b同學-zip-裡不要照抄的東西)
- [附錄 C：值得注意的小地方（問答可能被問）](#附錄-c值得注意的小地方問答可能被問)

---

## 0. 先看全貌

### 0-1. Template 給了什麼、缺了什麼

| 部分 | Template 的狀態 | 完成版要達到的狀態 |
| --- | --- | --- |
| 後端框架 | Flask，只有 `GET /users` | FastAPI，實作 B1～B6 全部 API |
| 資料庫 | `schema.sql` 只有 `users` 一張表 | 8 張表 + 約束 + 4 個索引 + 1 個 sequence |
| CSV 匯入 | `db_init.py` 只匯入 `users.csv` | 匯入 users、stations，並把 timetable 拆成 3 張表，再產生座位 |
| 前端 | 畫面都有，但車站、車次、訂單查詢、取消是 TODO | 全部串接，訂票頁多了「查空位」 |
| Nginx | 只代理 `/users`、`/bookings` | 代理全部 API 路徑 |
| Docker Compose | 沒有 `.env` 就啟動失敗；DB 佔用 5432 | 不需要 `.env`；DB 改用 15432 |
| 測試 / 打包 | 無 | `tests/api_test.py`（96 項）、`scripts/make_submission.py` |

### 0-2. 檔案差異總表

**沒有改的檔案**（直接沿用 Template）：
`backend/app/core/database.py`、`backend/app/responses/user.py`、各 `__init__.py`（空檔）、`data/*.csv`、`frontend/css/style.css`、`frontend/js/config.js`、`frontend/examples/ui-example.js`、`frontend/Dockerfile`、`backend/.dockerignore`、`backend/.python-version`。

**修改的檔案**：

| 檔案 | 改了什麼 | 在哪一步 |
| --- | --- | --- |
| `docker-compose.yml`、`.env.example`、`.gitignore` | 預設值、DB 埠、忽略清單 | 1、14 |
| `backend/pyproject.toml`、`uv.lock`、`run.py`、`Dockerfile`、`app/__init__.py`、`app/api/__init__.py`、`app/api/users.py` | Flask → FastAPI | 2 |
| `backend/app/core/config.py` | 預設值、營運期間、單筆最多張數 | 2、3 |
| `backend/app/repositories/user_repository.py` | 新增 `exists()` | 10 |
| `backend/app/services/user_service.py` | 只改註解 | 2 |
| `schema/schema.sql` | 1 張表 → 8 張表 | 4 |
| `backend/db_init.py` | 匯入全部 CSV | 5 |
| `frontend/nginx.conf`、`js/main.js`、`index.html`、`booking.html`、`bookings.html`、`booking-detail.html` | 串接 API | 12 |
| `README.md`、`backend/README.md`、`frontend/README.md` | 說明文件 | 14 |

**新增的檔案**：

```text
backend/app/api/        stations.py  schedules.py  seats.py  bookings.py  json_body.py
backend/app/core/       errors.py  validators.py
backend/app/repositories/  station_repository.py  train_repository.py  seat_repository.py  booking_repository.py
backend/app/services/   station_service.py  schedule_service.py  seat_service.py  booking_service.py
                        trip_checker.py  seat_allocator.py
backend/app/responses/  station.py  schedule.py  seat.py  booking.py
tests/api_test.py
scripts/make_submission.py
docs/解題說明與操作流程.md
```

### 0-3. 最終架構

```text
瀏覽器 ──► Nginx 前端 (localhost:8080) ──► FastAPI 後端 (localhost:8000) ──► PostgreSQL (容器內 db:5432；本機 localhost:15432)
          HTML/CSS/JS，並把 API 請求轉給後端     驗證參數、交易、配位                  存資料、用約束保證正確
```

後端維持 Template 原本的**四層架構**，每新增一個 API，就依序在四層各加一個檔案：

| 層 | 資料夾 | 負責 |
| --- | --- | --- |
| 路由 | `app/api/` | 定義網址，把參數交給 service |
| 商業邏輯 | `app/services/` | 檢查參數、開交易、配位 |
| 資料存取 | `app/repositories/` | **所有 SQL 都在這裡** |
| 回應格式 | `app/responses/` | 定義回傳 JSON 的欄位 |

### 0-4. 每一步做完怎麼驗證

```bash
# 只改了 Python 或前端
docker compose up --build

# 改了 schema.sql 或 db_init.py（資料庫要重建）
docker compose down -v
docker compose up --build

# 直接打 API
curl http://localhost:8000/stations
# 換成 FastAPI 之後，也可以開 http://localhost:8000/docs 在網頁上試打
```

> ⚠️ `docker compose down -v` 會刪掉資料庫裡所有訂單，只在開發時用。

---

## 步驟 1：讓專案不需要 .env 也能一鍵啟動

### 要改的檔案
`docker-compose.yml`、`.env.example`

### 怎麼改

**(1) 所有 `${變數}` 改成 `${變數:-預設值}`，並刪掉 `env_file: ./.env`。**

Template 的寫法：

```yaml
  db-init:
    env_file: ./.env          # ← 沒有 .env 就直接失敗
    environment:
      DB_HOST: db
      DB_PORT: "5432"
```

完成版的寫法（`db-init` 和 `backend` 都一樣）：

```yaml
  db-init:
    build: ./backend
    command: ["python", "db_init.py"]
    depends_on:
      db:
        condition: service_healthy
    environment:
      DEBUG: "false"
      LOG_LEVEL: ${LOG_LEVEL:-INFO}
      DB_HOST: db
      DB_PORT: "5432"
      DB_NAME: ${DB_NAME:-mini_thsr}
      DB_USER: ${DB_USER:-postgres}
      DB_PASSWORD: ${DB_PASSWORD:-postgres}
    volumes:
      - ./data:/app/data:ro
      - ./schema:/app/schema:ro
```

`db` 服務也一樣改成 `${DB_NAME:-mini_thsr}` 等寫法，`healthcheck` 裡的變數也要改。

**(2) DB 對外連接埠由 `5432` 改成 `127.0.0.1:15432`。**

```yaml
  db:
    ports:
      - "127.0.0.1:${DB_PORT:-15432}:5432"
```

**(3) `backend` 加上 `restart: unless-stopped`。**

**(4) `.env.example` 的 `DB_PORT=5432` 改成 `DB_PORT=15432`。**

### 用途

- 繳交的 ZIP **不會含 `.env`**，助教解壓後直接 `docker compose up --build`。Template 那樣寫，助教那邊會直接啟動失敗。`:-預設值` 的意思是「有設定就用設定值，沒有就用預設值」。
- 評測電腦如果本來就裝了 PostgreSQL，5432 會被佔用，整個 compose 起不來。改成 15432 幾乎不會撞到；綁 `127.0.0.1` 代表只有本機連得到，不對外網開放。
- 容器之間仍然走內部的 `db:5432`，所以後端程式不受影響。

### 結果

在**沒有** `.env` 的乾淨資料夾執行 `docker compose up --build` 也能啟動；用 `psql -h localhost -p 15432 -U postgres -d mini_thsr` 可以從本機連進資料庫。

---

## 步驟 2：（選擇性）後端框架由 Flask 換成 FastAPI

> **這一步不是必要的。** 規格允許 Flask 或 FastAPI，後面所有的 SQL、交易、配位邏輯在 Flask 也能照寫。同學選擇換成 FastAPI，理由是：路由宣告清楚、內建 `/docs` 互動文件方便 Demo、同步函式會自動放到執行緒池跑，所以能真的測到並行訂票。
>
> 如果你們決定留在 Flask，跳過這一步，後面每個 `APIRouter` 改成 `Blueprint`、`return dataclass` 改成 `jsonify(asdict(...))` 就好。但**問答時一定要能說出你們為什麼選這個框架**。

### 要改的檔案
`backend/pyproject.toml`、`backend/uv.lock`、`backend/run.py`、`backend/Dockerfile`、`backend/app/__init__.py`、`backend/app/api/__init__.py`、`backend/app/api/users.py`、`backend/app/core/config.py`

### 怎麼改

**(1) 換套件**（在 `backend/` 裡執行，會同時更新 `pyproject.toml` 和 `uv.lock`）：

```bash
cd backend
uv remove flask flask-cors
uv add fastapi uvicorn
```

結果 `pyproject.toml` 的 dependencies 變成：

```toml
dependencies = [
    "fastapi>=0.115.0",
    "psycopg[binary]>=3.3.6",
    "python-dotenv>=1.2.4",
    "uvicorn>=0.32.0",
]
```

並在檔案最後加上（讓 Ruff 不要對 `Depends()` 報警告，步驟 3 會用到）：

```toml
[tool.ruff.lint.flake8-bugbear]
extend-immutable-calls = ["fastapi.Depends"]
```

**(2) `backend/app/__init__.py`：建立 FastAPI app**

```python
import logging

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware

from app.api import register_routers
from app.core import config
from app.core.errors import register_error_handlers   # 步驟 3 才會建立，先寫好也可以


def create_app() -> FastAPI:
    """建立並設定 FastAPI app。"""
    logging.basicConfig(
        level=config.LOG_LEVEL,
        format="%(asctime)s [%(levelname)s] %(name)s: %(message)s",
    )

    app = FastAPI(title="Mini THSR API")

    # 允許其他來源（例如不同 port 的前端）呼叫 API
    app.add_middleware(
        CORSMiddleware,
        allow_origins=["*"],
        allow_methods=["*"],
        allow_headers=["*"],
    )

    register_error_handlers(app)  # 統一錯誤格式
    register_routers(app)  # 註冊所有 API 路由
    return app
```

> 如果你想先確認這一步能跑，可以暫時把 `register_error_handlers` 那兩行註解掉，步驟 3 再加回來。

**(3) `backend/app/api/__init__.py`：Blueprint → Router**

```python
from fastapi import FastAPI

from app.api import bookings, schedules, seats, stations, users


def register_routers(app: FastAPI) -> None:
    """把所有 API 路由掛到 FastAPI app 上。每個功能一個檔案（一個 APIRouter）。"""
    app.include_router(users.router)
    app.include_router(stations.router)
    app.include_router(schedules.router)
    app.include_router(seats.router)
    app.include_router(bookings.router)
```

> 這一步只會有 `users`，其他 router 在後面的步驟做完一個加一個。

**(4) `backend/app/api/users.py`**

```python
from fastapi import APIRouter

from app.services.user_service import UserService

router = APIRouter()
user_service = UserService()


@router.get("/users")
def list_users():
    """GET /users：回傳所有使用者。"""
    return user_service.list_users()
```

和 Flask 版的差別：不用 `jsonify([asdict(u) for u in users])`，FastAPI 會自動把 dataclass 轉成 JSON。

**(5) `backend/run.py`：用 uvicorn 啟動**

```python
import uvicorn

from app.core import config

if __name__ == "__main__":
    # factory=True：呼叫 create_app() 取得 app
    # reload=True：程式碼改了會自動重啟（只在 DEBUG 模式開啟）
    uvicorn.run(
        "app:create_app",
        factory=True,
        host="0.0.0.0",
        port=8000,
        reload=config.DEBUG,
    )
```

**(6) `backend/app/core/config.py`：`os.environ["X"]` 改成 `os.environ.get("X", 預設值)`**

```python
DEBUG = os.environ.get("DEBUG", "false").lower() == "true"
LOG_LEVEL = os.environ.get("LOG_LEVEL", "INFO").upper()

DB_HOST = os.environ.get("DB_HOST", "localhost")
DB_PORT = int(os.environ.get("DB_PORT", "15432"))   # 本機預設連 compose 對外開的 15432
DB_NAME = os.environ.get("DB_NAME", "mini_thsr")
DB_USER = os.environ.get("DB_USER", "postgres")
DB_PASSWORD = os.environ.get("DB_PASSWORD", "postgres")
```

**(7) `backend/Dockerfile`**：只需要刪掉最後關於 Gunicorn 的 TODO 註解，`CMD ["python", "run.py"]` 不變（`run.py` 已經改成啟動 uvicorn）。

### 用途

- 換框架讓後面寫 API 時，參數宣告、錯誤處理、並行處理都比較直接。
- `config.py` 有預設值後，本機開發不一定要有 `.env`，跟步驟 1 的想法一致。

### 結果

`docker compose up --build` 後：
- `http://localhost:8000/users` 回傳和以前一樣的使用者 JSON。
- `http://localhost:8000/docs` 出現 FastAPI 自動產生的 API 文件頁。
- 前端右上角的使用者選單照常載入。

---

## 步驟 3：建立共用基礎：錯誤格式、參數驗證、JSON 讀取

在寫任何新 API 之前，先把「出錯時要回什麼」統一好。規格要求所有錯誤都長這樣：

```json
{ "error": { "code": "NO_SEAT", "message": "指定區間沒有足夠座位" } }
```

### 要新增的檔案
`backend/app/core/errors.py`、`backend/app/core/validators.py`、`backend/app/api/json_body.py`，並在 `config.py` 加兩個常數。

### (1) `core/errors.py`：自訂例外 + 全域錯誤處理器

```python
import logging

from fastapi import FastAPI, Request
from fastapi.exceptions import RequestValidationError
from fastapi.responses import JSONResponse
from starlette.exceptions import HTTPException as StarletteHTTPException

logger = logging.getLogger(__name__)


class ApiError(Exception):
    """API 錯誤：帶有 HTTP 狀態碼、錯誤代碼與說明文字。"""

    def __init__(self, status_code: int, code: str, message: str):
        super().__init__(message)
        self.status_code = status_code
        self.code = code
        self.message = message


# 常用錯誤的捷徑函式
def invalid_parameter(message: str) -> ApiError:
    return ApiError(422, "INVALID_PARAMETER", message)


def not_found(message: str) -> ApiError:
    return ApiError(404, "NOT_FOUND", message)


def error_response(status_code: int, code: str, message: str) -> JSONResponse:
    return JSONResponse(
        status_code=status_code,
        content={"error": {"code": code, "message": message}},
    )


def register_error_handlers(app: FastAPI) -> None:
    """把各種例外轉成統一的錯誤 JSON。"""

    @app.exception_handler(ApiError)
    async def handle_api_error(request: Request, exc: ApiError):
        return error_response(exc.status_code, exc.code, exc.message)

    # FastAPI 自己的參數驗證錯誤（理論上不會發生，因為我們自己驗證參數）
    @app.exception_handler(RequestValidationError)
    async def handle_validation_error(request: Request, exc: RequestValidationError):
        return error_response(422, "INVALID_PARAMETER", "參數格式錯誤")

    # 網址不存在（404）或方法不允許（405）等
    @app.exception_handler(StarletteHTTPException)
    async def handle_http_error(request: Request, exc: StarletteHTTPException):
        if exc.status_code == 404:
            return error_response(404, "NOT_FOUND", "找不到這個 API 路徑")
        if exc.status_code == 405:
            return error_response(405, "METHOD_NOT_ALLOWED", "不支援這個 HTTP 方法")
        return error_response(exc.status_code, "HTTP_ERROR", str(exc.detail))

    # 其他沒預期到的錯誤：記錄 log，回傳 500
    @app.exception_handler(Exception)
    async def handle_unexpected_error(request: Request, exc: Exception):
        logger.exception("unexpected error")
        return error_response(500, "INTERNAL_ERROR", "伺服器內部錯誤")
```

### (2) `core/validators.py`：檢查日期、時間、必填字串

```python
import re
from datetime import date, datetime, time
from typing import Any

from app.core.errors import invalid_parameter

DATE_PATTERN = re.compile(r"^\d{4}-\d{2}-\d{2}$")  # YYYY-MM-DD
TIME_PATTERN = re.compile(r"^\d{2}:\d{2}$")  # HH:MM


def require_text(value: Any, field: str) -> str:
    """必填的字串欄位：必須是字串而且不是空白。"""
    if not isinstance(value, str) or value.strip() == "":
        raise invalid_parameter(f"{field} 為必填，且必須是字串")
    return value


def parse_date(value: Any, field: str = "date") -> date:
    """把 'YYYY-MM-DD' 轉成 date；格式錯或日期不存在（例如 2026-02-30）就報錯。"""
    text = require_text(value, field)
    if not DATE_PATTERN.match(text):
        raise invalid_parameter(f"{field} 格式必須是 YYYY-MM-DD")
    try:
        return date.fromisoformat(text)
    except ValueError:
        raise invalid_parameter(f"{field} 不是有效的日期") from None


def parse_optional_time(value: Any, field: str) -> time | None:
    """選填的 'HH:MM' 時間；沒給（None 或空字串）就回傳 None。"""
    if value is None or value == "":
        return None
    if not isinstance(value, str) or not TIME_PATTERN.match(value):
        raise invalid_parameter(f"{field} 格式必須是 HH:MM")
    try:
        return datetime.strptime(value, "%H:%M").time()
    except ValueError:
        raise invalid_parameter(f"{field} 不是有效的時間") from None
```

### (3) `api/json_body.py`：自己解析 POST 的 JSON

```python
import json

from fastapi import Request

from app.core.errors import ApiError


async def read_json_body(request: Request):
    """讀取請求的 JSON 內容；無法解析就回傳 400 INVALID_JSON。

    用法：在路由函式加上參數 `body = Depends(read_json_body)`。
    """
    raw = await request.body()
    try:
        return json.loads(raw)
    except ValueError:
        raise ApiError(400, "INVALID_JSON", "請求 JSON 無法解析") from None
```

### (4) `core/config.py` 最後加上

```python
from datetime import date   # 檔案開頭的 import

# 營運期間（作業規格附錄 A）：只有這段期間內的日期有車
SERVICE_START = date(2026, 12, 1)
SERVICE_END = date(2027, 1, 31)

# 一筆訂單最多幾張票
MAX_SEATS_PER_BOOKING = 5
```

### 用途

- **統一錯誤格式**：之後程式任何地方只要 `raise ApiError(409, "NO_SEAT", "...")`，就會自動變成規格要求的 JSON，不用每個 API 自己組。
- **為什麼不用 FastAPI 內建驗證？** FastAPI 驗證失敗時會回它自己的格式 `{"detail": [...]}`，不符合規格。所以之後 API 的參數都宣告成 `str | None = None`，讓 FastAPI 只負責「拿到參數」，是否必填、格式對不對由 `validators.py` 自己檢查。
- **為什麼自己解析 JSON？** 規格要求「JSON 壞掉 → 400 `INVALID_JSON`」與「欄位錯 → 422」要分開。如果用 FastAPI 的 Pydantic model，壞掉的 JSON 會變成 422，分不出來。
- `2026-02-30`、`6:00`（少一位數）這類輸入都會被擋成 422。

### 結果

現在打不存在的路徑，例如 `curl http://localhost:8000/nope`，會回：

```json
{"error":{"code":"NOT_FOUND","message":"找不到這個 API 路徑"}}
```

---

## 步驟 4：設計資料庫 schema.sql

### 要改的檔案
`schema/schema.sql`

### 先理解原始資料為什麼要拆

`timetable.csv` 長這樣：

```text
train_no,direction,days,cars,TPE,BAQ,TYN,HSZ,TXG,CYI,TNN,ZUY
0601,S,1234567,2,06:30,06:38,06:55,07:05,07:30,,,08:20
0603,S,12345,1,07:00,,07:20,,07:58,,08:40,08:55
```

它有兩個問題：
1. `days` 一格塞了好幾個值（`12345` = 週一到週五），**不是原子值**，違反 1NF。
2. 每個車站一欄，是**重複群組**：多一站就要多一欄，空格代表不停靠。

所以要拆成 `trains`（車次本身）、`train_days`（哪幾天開）、`train_stops`（停哪些站、幾點、第幾站）。座位則依 `cars` 產生到 `seats`。訂單拆成 `bookings`（一筆訂單）和 `tickets`（訂單裡每個座位）。完整的 1NF → 2NF → 3NF 推導過程在完成版的 `docs/解題說明與操作流程.md` 第 3-4 節，期中報告可以直接參考。

### 8 張表

| 資料表 | 代表什麼 | 主鍵 |
| --- | --- | --- |
| `users` | 使用者（Template 原本就有） | `user_id` |
| `stations` | 車站與由北往南的順序 `seq` | `station_id` |
| `trains` | 車次（方向、車廂數） | `train_no` |
| `train_days` | 車次在星期幾行駛 | `(train_no, weekday)` |
| `train_stops` | 車次停哪些站、第幾站 `stop_seq`、幾點 | `(train_no, station_id)` |
| `seats` | 每個車次的每一個座位 | `(train_no, car_no, row_no, seat_letter)` |
| `bookings` | 訂單 | `booking_id` |
| `tickets` | 車票（訂單中的一個座位） | `(booking_id, car_no, row_no, seat_letter)` |

### 完整 SQL（保留 Template 的 users，其餘新增）

```sql
CREATE TABLE users (
    user_id VARCHAR(20) PRIMARY KEY,
    name    VARCHAR(50) NOT NULL CHECK (btrim(name) <> ''),
    phone   VARCHAR(20)
);

-- seq：由北往南的順序，1 是最北邊的站
CREATE TABLE stations (
    station_id VARCHAR(10) PRIMARY KEY,
    name       VARCHAR(50) NOT NULL CHECK (btrim(name) <> ''),
    seq        INTEGER     NOT NULL UNIQUE CHECK (seq > 0)
);

-- direction：S = 南下，N = 北上；cars：車廂節數，每節 20 席
CREATE TABLE trains (
    train_no  VARCHAR(10) PRIMARY KEY,
    direction CHAR(1)     NOT NULL CHECK (direction IN ('S', 'N')),
    cars      INTEGER     NOT NULL CHECK (cars >= 1)
);

-- weekday：1 = 週一 ... 7 = 週日
CREATE TABLE train_days (
    train_no VARCHAR(10) NOT NULL REFERENCES trains (train_no),
    weekday  SMALLINT    NOT NULL CHECK (weekday BETWEEN 1 AND 7),
    PRIMARY KEY (train_no, weekday)
);

-- stop_seq：依行駛方向的停靠順序，從 1 開始（北上車次從左營算 1）
CREATE TABLE train_stops (
    train_no   VARCHAR(10) NOT NULL REFERENCES trains (train_no),
    station_id VARCHAR(10) NOT NULL REFERENCES stations (station_id),
    stop_seq   INTEGER     NOT NULL CHECK (stop_seq > 0),
    stop_time  TIME        NOT NULL,
    PRIMARY KEY (train_no, station_id),
    UNIQUE (train_no, stop_seq)
);
CREATE INDEX idx_train_stops_station ON train_stops (station_id);

-- 每節車廂 4 排，每排 A B C | 走道 | D E
CREATE TABLE seats (
    train_no    VARCHAR(10) NOT NULL REFERENCES trains (train_no),
    car_no      INTEGER     NOT NULL CHECK (car_no >= 1),
    row_no      INTEGER     NOT NULL CHECK (row_no BETWEEN 1 AND 4),
    seat_letter CHAR(1)     NOT NULL CHECK (seat_letter IN ('A', 'B', 'C', 'D', 'E')),
    PRIMARY KEY (train_no, car_no, row_no, seat_letter)
);

CREATE TABLE bookings (
    booking_id      VARCHAR(20) PRIMARY KEY,
    user_id         VARCHAR(20) NOT NULL REFERENCES users (user_id),
    train_no        VARCHAR(10) NOT NULL REFERENCES trains (train_no),
    travel_date     DATE        NOT NULL
                    CHECK (travel_date BETWEEN DATE '2026-12-01' AND DATE '2027-01-31'),
    from_station_id VARCHAR(10) NOT NULL,
    to_station_id   VARCHAR(10) NOT NULL,
    seat_count      INTEGER     NOT NULL CHECK (seat_count BETWEEN 1 AND 5),
    preference      VARCHAR(10) CHECK (preference IN ('window', 'aisle')),
    adjacent        BOOLEAN     NOT NULL DEFAULT FALSE,
    status          VARCHAR(10) NOT NULL DEFAULT 'confirmed'
                    CHECK (status IN ('confirmed', 'cancelled')),
    created_at      TIMESTAMPTZ NOT NULL DEFAULT now(),
    cancelled_at    TIMESTAMPTZ,

    CHECK (from_station_id <> to_station_id),
    CHECK (preference IS NULL OR seat_count = 1),
    CHECK (adjacent = FALSE OR seat_count >= 2),
    CHECK ((status = 'cancelled') = (cancelled_at IS NOT NULL)),

    -- 起站、迄站都必須是「這個車次有停靠的站」
    FOREIGN KEY (train_no, from_station_id) REFERENCES train_stops (train_no, station_id),
    FOREIGN KEY (train_no, to_station_id)   REFERENCES train_stops (train_no, station_id),

    -- 讓 tickets 可以用 (booking_id, train_no) 參照回來
    UNIQUE (booking_id, train_no)
);
CREATE INDEX idx_bookings_user ON bookings (user_id);
CREATE INDEX idx_bookings_active_trip ON bookings (train_no, travel_date)
    WHERE status = 'confirmed';

-- 刻意多存一份 train_no（反正規化），用外鍵保證座位屬於該車次、且與訂單車次一致
CREATE TABLE tickets (
    booking_id  VARCHAR(20) NOT NULL,
    train_no    VARCHAR(10) NOT NULL,
    car_no      INTEGER     NOT NULL,
    row_no      INTEGER     NOT NULL,
    seat_letter CHAR(1)     NOT NULL,
    PRIMARY KEY (booking_id, car_no, row_no, seat_letter),
    FOREIGN KEY (booking_id, train_no) REFERENCES bookings (booking_id, train_no),
    FOREIGN KEY (train_no, car_no, row_no, seat_letter)
        REFERENCES seats (train_no, car_no, row_no, seat_letter)
);
CREATE INDEX idx_tickets_seat ON tickets (train_no, car_no, row_no, seat_letter);

-- 訂單編號產生器：B0001、B0002 ...
CREATE SEQUENCE booking_no_seq START 1;
```

> 完成版的檔案裡每張表上方都有中文註解，建議直接參考完成版的 `schema/schema.sql`，上面是去掉註解的精簡版。

### 用途：幾個關鍵設計

| 設計 | 為什麼 |
| --- | --- |
| `train_stops.stop_seq` | 把「南下 / 北上」的差異在匯入時就處理掉。之後所有查詢只要比較 `stop_seq` 大小，不用再管方向 |
| `bookings` 的複合外鍵 `(train_no, from_station_id) → train_stops` | 資料庫直接擋掉「訂到這班車沒停的站」 |
| `tickets` 多存 `train_no` | 才能用外鍵保證「座位真的屬於這個車次」（例如只有 1 節車廂的車不會被配到 2-1A）。再用 `(booking_id, train_no)` 外鍵保證這份冗餘和訂單一致 |
| 取消不刪 `tickets`，用 `bookings.status` | 規格要求保留原座位供歷史查詢；判斷占用時只看 `status = 'confirmed'` |
| 部分索引 `WHERE status = 'confirmed'` | 判斷座位占用時只查有效訂單，索引更小 |
| `SEQUENCE` 產生訂單號 | 並行時保證不重複。不能用 `SELECT MAX(...) + 1`，兩個交易同時算會拿到同一號 |
| 各種 `CHECK` | 最後一道防線：就算程式寫錯，資料庫也不會存進不合法的資料 |

> 「起站要在迄站之前」牽涉兩列資料，`CHECK` 做不到，所以由程式（步驟 7 的 `trip_checker.py`）檢查。

### 結果

這一步做完還**不能**直接 `up`，因為 `db_init.py` 還只會匯入 users，其他表會是空的。下一步一起做完再重建資料庫。

---

## 步驟 5：擴充 db_init.py，匯入所有 CSV

### 要改的檔案
`backend/db_init.py`

### 怎麼改

Template 的 `TABLES = ["users"]` + `import_csv()` 只能處理「CSV 欄位 = 資料表欄位」的情況。`stations.csv` 也是這種，可以直接匯入；但 `timetable.csv` 要拆成三張表，需要另外寫。

**(1) 常數與共用的 CSV 讀取函式**

```python
import csv
import logging
from datetime import datetime

import psycopg
from psycopg import sql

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


def read_csv(filename: str) -> tuple[list[str], list[list[str | None]]]:
    """讀取 data/ 底下的 CSV，回傳 (欄位名稱, 資料列)。"""
    path = config.DATA_DIR / filename
    # utf-8-sig 會自動去掉 Excel 存檔時加在開頭的 BOM
    with path.open(encoding="utf-8-sig", newline="") as f:
        reader = csv.reader(f)
        columns = [name.strip() for name in next(reader)]
        rows = []
        for row in reader:
            if not any(value.strip() for value in row):   # 略過空白列
                continue
            rows.append([value.strip() or None for value in row])  # 空字串 → NULL
    return columns, rows
```

**(2) 簡單表：沿用 Template 的動態 INSERT**

```python
def import_simple_table(conn: psycopg.Connection, table: str) -> None:
    """把 data/<table>.csv 直接匯入同名資料表。"""
    columns, rows = read_csv(f"{table}.csv")
    query = sql.SQL("INSERT INTO {} ({}) VALUES ({})").format(
        sql.Identifier(table),
        sql.SQL(", ").join(map(sql.Identifier, columns)),
        sql.SQL(", ").join(sql.Placeholder() * len(columns)),
    )
    with conn.cursor() as cur:
        cur.executemany(query, rows)
    logger.info("import %s.csv: %d rows", table, len(rows))
```

**(3) 時刻表：拆成 trains / train_days / train_stops，並產生 seats**

```python
def import_timetable(conn: psycopg.Connection) -> None:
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

    train_rows, day_rows, stop_rows, seat_rows = [], [], [], []

    for row in rows:
        row = row + [None] * (len(columns) - len(row))   # 列尾若缺欄位，補成 None
        train_no, direction, days, cars = row[:4]
        cars = int(cars)
        train_rows.append((train_no, direction, cars))

        # days："12345" → 1, 2, 3, 4, 5
        for weekday in sorted(set(days)):
            day_rows.append((train_no, int(weekday)))

        # 有時間的車站欄 = 有停靠
        stops = []
        for station_id, value in zip(station_columns, row[4:], strict=True):
            if value is not None:
                stops.append((station_id, datetime.strptime(value, "%H:%M").time()))

        # 南下：seq 小的先停；北上：seq 大的先停；再從 1 開始編號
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
            "INSERT INTO trains (train_no, direction, cars) VALUES (%s, %s, %s)", train_rows)
        cur.executemany(
            "INSERT INTO train_days (train_no, weekday) VALUES (%s, %s)", day_rows)
        cur.executemany(
            "INSERT INTO train_stops (train_no, station_id, stop_seq, stop_time)"
            " VALUES (%s, %s, %s, %s)", stop_rows)
        cur.executemany(
            "INSERT INTO seats (train_no, car_no, row_no, seat_letter)"
            " VALUES (%s, %s, %s, %s)", seat_rows)
    logger.info("import timetable.csv: %d trains, %d stops, %d seats",
                len(train_rows), len(stop_rows), len(seat_rows))
```

**(4) `main()`：交易改成明確的 BEGIN / COMMIT / ROLLBACK**

```python
def main() -> None:
    logging.basicConfig(
        level=config.LOG_LEVEL,
        format="%(asctime)s [%(levelname)s] %(name)s: %(message)s",
    )
    with get_connection() as conn:
        if is_initialized(conn):          # 沿用 Template：users 表存在就跳過
            logger.info("database already initialized, skip")
            return

        conn.execute("BEGIN")
        try:
            conn.execute(config.SCHEMA_FILE.read_text(encoding="utf-8"))
            for table in SIMPLE_TABLES:
                import_simple_table(conn, table)
            import_timetable(conn)        # 一定要在 stations 之後（要讀 seq）
            conn.execute("COMMIT")
        except Exception:
            conn.execute("ROLLBACK")
            raise
    logger.info("database initialized")
```

### 用途

- **不寫死資料**：車站欄位名稱從 CSV 標頭讀、停靠順序用資料庫裡的 `seq` 算、座位依 `cars` 產生。規格說評測時會**換掉 `data/` 裡的同名 CSV**，所以不能把車站、車次寫在程式裡。
- **北上車次的處理**：`reverse=(direction == "N")` 讓北上車從左營算第 1 站。之後所有查詢都只比 `stop_seq`。
- **相容 Excel 存檔**：BOM、空白列、空欄位都處理了。
- **交易**：Template 用 `with conn.transaction():`，完成版改成明確寫 `BEGIN` / `COMMIT` / `ROLLBACK`。規格要求「交易由程式明確控制」，寫成看得到的 SQL 指令，問答時比較好指出來。
- **為什麼 `docker compose down` 再 `up` 訂單還在？** `is_initialized()` 發現 `users` 表存在就跳過，加上資料存在 Docker volume。

### 結果

```bash
docker compose down -v
docker compose up --build
```

`db-init` 的 log 應該出現（我實際執行的輸出）：

```text
[INFO] db_init: run schema.sql
[INFO] db_init: import users.csv: 5 rows
[INFO] db_init: import stations.csv: 8 rows
[INFO] db_init: import timetable.csv: 22 trains, 133 stops, 700 seats
[INFO] db_init: database initialized
```

用 psql 檢查：

```sql
SELECT (SELECT count(*) FROM train_days) AS days, (SELECT count(*) FROM seats) AS seats;
--  days | seats
--   134 |   700
SELECT station_id, stop_seq, stop_time FROM train_stops WHERE train_no = '0602' ORDER BY stop_seq;
-- 北上的 0602 應該是 ZUY 排第 1、TPE 排最後
```

---

## 步驟 6：B1 GET /stations（第一次完整走過四層）

這是最簡單的 API，用來熟悉「新增一個 API 要在四層各加一個檔案」的流程。之後每個 API 都照這個模式。

### 新增 4 個檔案

**`repositories/station_repository.py`**（SQL）

```python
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

    def exists(self, station_id: str) -> bool:      # 步驟 7 會用到
        row = self.conn.execute(
            "SELECT 1 FROM stations WHERE station_id = %s", (station_id,)
        ).fetchone()
        return row is not None
```

**`responses/station.py`**（回應格式）

```python
from dataclasses import dataclass


@dataclass
class StationResponse:
    station_id: str
    name: str
```

**`services/station_service.py`**（商業邏輯）

```python
from app.core.database import get_connection
from app.repositories.station_repository import StationRepository
from app.responses.station import StationResponse


class StationService:
    """B1 車站列表。"""

    def list_stations(self) -> list[StationResponse]:
        with get_connection() as conn:
            rows = StationRepository(conn).list_all()
        return [StationResponse(station_id=r["station_id"], name=r["name"]) for r in rows]
```

**`api/stations.py`**（路由）

```python
from fastapi import APIRouter

from app.services.station_service import StationService

router = APIRouter()
station_service = StationService()


@router.get("/stations")
def list_stations():
    """GET /stations：回傳所有車站，由北往南排列。"""
    return station_service.list_stations()
```

**最後**：在 `api/__init__.py` 加上 `app.include_router(stations.router)`。

### 用途
- 依 `seq` 排序 = 由北往南，符合規格。
- 所有外部輸入都用 `%s` 參數化（例如 `exists()`），防 SQL injection。

### 結果

```bash
curl http://localhost:8000/stations
# [{"station_id":"TPE","name":"Taipei"},{"station_id":"BAQ","name":"Banqiao"}, ... ,{"station_id":"ZUY","name":"Zuoying"}]
```

---

## 步驟 7：共用的乘車區間檢查 trip_checker

查座位（B3）和訂票（B4）都要檢查「這個車次 + 日期 + 起迄站」合不合法，所以先抽成共用函式。

### 新增 / 修改的檔案
- 新增 `repositories/train_repository.py`（先寫 `runs_on`、`find_stop`；`find_schedules` 在步驟 9、`lock_train` 在步驟 10 補）
- 新增 `services/trip_checker.py`

**`repositories/train_repository.py`（這一步需要的部分）**

```python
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
```

**`services/trip_checker.py`**

```python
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


def check_trip(conn, train_no, travel_date, from_id, to_id) -> Trip:
    check_stations(conn, from_id, to_id)                                   # → 422

    trains = TrainRepository(conn)
    # isoweekday()：週一 = 1 … 週日 = 7，剛好對應 days 欄位的寫法
    if not in_service_period(travel_date) or not trains.runs_on(
        train_no, travel_date.isoweekday()
    ):
        raise not_found(f"車次 {train_no} 在 {travel_date} 不存在或不行駛")  # → 404

    from_stop = trains.find_stop(train_no, from_id)
    to_stop = trains.find_stop(train_no, to_id)
    if from_stop is None or to_stop is None:
        raise invalid_parameter(f"車次 {train_no} 沒有停靠起站或迄站")       # → 422
    if from_stop["stop_seq"] >= to_stop["stop_seq"]:
        raise invalid_parameter("起站必須在迄站之前（行駛方向不符）")         # → 422

    return Trip(
        train_no=train_no, travel_date=travel_date,
        from_station_id=from_id, to_station_id=to_id,
        from_seq=from_stop["stop_seq"], to_seq=to_stop["stop_seq"],
        departure_time=from_stop["stop_time"], arrival_time=to_stop["stop_time"],
    )
```

### 用途

- **檢查順序對應規格的狀態碼**：站不存在 / 相同 → 422；車次當天不開 → 404；沒停靠 / 方向反 → 422。順序固定，才能讓不同錯誤組合都回對的碼。
- **「方向反」怎麼判斷**：只要 `from_stop_seq >= to_stop_seq` 就是反方向，因為步驟 5 已經依方向編好號。例如南下的 0601 查「臺中 → 臺北」，臺中是第 5 站、臺北是第 1 站，`5 >= 1` → 422。
- 回傳 `Trip`，後面拿到 `from_seq`、`to_seq` 就能做區間判斷。

### 結果
這一步沒有新 API，下一步的 `/seats` 會用到它。

---

## 步驟 8：B3 GET /seats（區間重疊判斷）

這是整個專題的**核心一**：同一個座位，只要乘車區間不重疊，就能賣給不同人。

### 區間怎麼表示

以 0601 南下為例（它不停嘉義、臺南）：

| 站 | 臺北 | 板橋 | 桃園 | 新竹 | 臺中 | 左營 |
| --- | --- | --- | --- | --- | --- | --- |
| stop_seq | 1 | 2 | 3 | 4 | 5 | 6 |

「臺北 → 臺中」寫成 `[1, 5)`（左閉右開）：**下車那一站不算占用**，下一位乘客可以從那站上車。

兩個區間 `[a, b)` 和 `[c, d)` 重疊，若且唯若 **`a < d` 而且 `c < b`**。

| 已售 臺北 1 → 臺中 5，想買 | 判斷 | 結果 |
| --- | --- | --- |
| 板橋 2 → 新竹 4 | 1 < 4 ✔，2 < 5 ✔ | 重疊，不可售 |
| 新竹 4 → 左營 6 | 1 < 6 ✔，4 < 5 ✔ | 重疊，不可售 |
| 臺中 5 → 左營 6 | 1 < 6 ✔，5 < 5 ✘ | 相接不重疊，**可售** |

### 新增的檔案

**`repositories/seat_repository.py`**

```python
from datetime import date
from typing import Any

import psycopg


class SeatRepository:
    def __init__(self, conn: psycopg.Connection):
        self.conn = conn

    def list_available(
        self, train_no: str, travel_date: date, from_seq: int, to_seq: int
    ) -> list[dict[str, Any]]:
        """列出在 [from_seq, to_seq) 這整段都沒被有效車票占用的座位。"""
        return self.conn.execute(
            """
            SELECT s.car_no, s.row_no, s.seat_letter
            FROM seats s
            WHERE s.train_no = %(train_no)s
              AND NOT EXISTS (
                  -- 找有沒有「同座位、同日期、仍有效、區間重疊」的車票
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
                    AND fs.stop_seq   < %(to_seq)s       -- 已售起站 < 我的迄站
                    AND ts.stop_seq   > %(from_seq)s     -- 已售迄站 > 我的起站
              )
            ORDER BY s.car_no, s.row_no, s.seat_letter
            """,
            {"train_no": train_no, "travel_date": travel_date,
             "from_seq": from_seq, "to_seq": to_seq},
        ).fetchall()
```

**`responses/seat.py`**

```python
from dataclasses import dataclass
from typing import Any


@dataclass
class SeatResponse:
    seat_id: str
    car_no: int
    row_no: int
    seat_letter: str


@dataclass
class SeatAvailabilityResponse:
    available_seat_count: int
    seats: list[SeatResponse]


def to_seat_response(row: dict[str, Any]) -> SeatResponse:
    """座位編號 =「車廂-排座位」，例如第 3 車第 4 排 A 座 → "3-4A"。"""
    return SeatResponse(
        seat_id=f"{row['car_no']}-{row['row_no']}{row['seat_letter']}",
        car_no=row["car_no"], row_no=row["row_no"], seat_letter=row["seat_letter"],
    )
```

**`services/seat_service.py`**

```python
from typing import Any

from app.core.database import get_connection
from app.core.validators import parse_date, require_text
from app.repositories.seat_repository import SeatRepository
from app.responses.seat import SeatAvailabilityResponse, to_seat_response
from app.services.trip_checker import check_trip


class SeatService:
    """B3 座位可用性。"""

    def list_available(self, train_no: Any, date_text: Any,
                       from_station_id: Any, to_station_id: Any) -> SeatAvailabilityResponse:
        train_no = require_text(train_no, "train_no")
        travel_date = parse_date(date_text, "date")
        from_id = require_text(from_station_id, "from_station_id")
        to_id = require_text(to_station_id, "to_station_id")

        with get_connection() as conn:
            trip = check_trip(conn, train_no, travel_date, from_id, to_id)
            rows = SeatRepository(conn).list_available(
                trip.train_no, trip.travel_date, trip.from_seq, trip.to_seq)

        seats = [to_seat_response(row) for row in rows]
        return SeatAvailabilityResponse(available_seat_count=len(seats), seats=seats)
```

**`api/seats.py`**

```python
from fastapi import APIRouter

from app.services.seat_service import SeatService

router = APIRouter()
seat_service = SeatService()


@router.get("/seats")
def list_available_seats(
    train_no: str | None = None,
    date: str | None = None,
    from_station_id: str | None = None,
    to_station_id: str | None = None,
):
    """GET /seats：查詢指定乘車區間的可用座位。"""
    return seat_service.list_available(train_no, date, from_station_id, to_station_id)
```

最後在 `api/__init__.py` 註冊 `seats.router`。

### 用途
- **NOT EXISTS 子查詢**白話：列出這班車的所有座位，**排除**「同座位、同日期、有效、區間重疊」的車票所占用的座位。
- 只看 `status = 'confirmed'`，所以取消的訂單自動不算占用。
- 座位編號 `seat_id` 不存資料庫，由程式組合，避免冗餘。

### 結果

```bash
curl "http://localhost:8000/seats?train_no=0601&date=2026-12-07&from_station_id=TPE&to_station_id=TXG"
# {"available_seat_count":40,"seats":[{"seat_id":"1-1A","car_no":1,"row_no":1,"seat_letter":"A"}, ...]}
```

0601 有 2 節車廂，還沒人訂時是 40 席。

---

## 步驟 9：B2 GET /schedules

### 要改 / 新增的檔案
- `repositories/train_repository.py` 補上 `find_schedules()`
- 新增 `responses/schedule.py`、`services/schedule_service.py`、`api/schedules.py`

**`train_repository.py` 新增的方法**

```python
    def find_schedules(self, weekday: int, from_station_id: str, to_station_id: str,
                       time_from: time | None, time_to: time | None) -> list[dict[str, Any]]:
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
```

**`responses/schedule.py`**

```python
from dataclasses import dataclass


@dataclass
class ScheduleResponse:
    train_no: str
    date: str
    departure_time: str
    arrival_time: str
    remain_seats: int
```

**`services/schedule_service.py`**

```python
from typing import Any

from app.core.database import get_connection
from app.core.validators import parse_date, parse_optional_time, require_text
from app.repositories.seat_repository import SeatRepository
from app.repositories.train_repository import TrainRepository
from app.responses.schedule import ScheduleResponse
from app.services.trip_checker import check_stations, in_service_period


class ScheduleService:
    """B2 車次查詢。"""

    def search(self, date_text: Any, from_station_id: Any, to_station_id: Any,
               time_from_text: Any, time_to_text: Any) -> list[ScheduleResponse]:
        # 1. 檢查參數格式（錯誤 → 422）
        travel_date = parse_date(date_text, "date")
        from_id = require_text(from_station_id, "from_station_id")
        to_id = require_text(to_station_id, "to_station_id")
        time_from = parse_optional_time(time_from_text, "departure_time_from")
        time_to = parse_optional_time(time_to_text, "departure_time_to")

        with get_connection() as conn:
            # 2. 起迄站要存在且不同（錯誤 → 422）
            check_stations(conn, from_id, to_id)

            # 3. 不在營運期間 → 沒有任何車次，回傳空列表（不是錯誤）
            if not in_service_period(travel_date):
                return []

            # 4. 找出符合的車次，再逐一計算這段區間的剩餘座位
            trains = TrainRepository(conn).find_schedules(
                travel_date.isoweekday(), from_id, to_id, time_from, time_to)
            seat_repo = SeatRepository(conn)
            results = []
            for train in trains:
                available = seat_repo.list_available(
                    train["train_no"], travel_date, train["from_seq"], train["to_seq"])
                results.append(ScheduleResponse(
                    train_no=train["train_no"],
                    date=travel_date.isoformat(),
                    departure_time=train["departure_time"],
                    arrival_time=train["arrival_time"],
                    remain_seats=len(available),
                ))
        return results
```

**`api/schedules.py`**

```python
from fastapi import APIRouter

from app.services.schedule_service import ScheduleService

router = APIRouter()
schedule_service = ScheduleService()


@router.get("/schedules")
def search_schedules(
    date: str | None = None,
    from_station_id: str | None = None,
    to_station_id: str | None = None,
    departure_time_from: str | None = None,
    departure_time_to: str | None = None,
):
    """GET /schedules：查詢符合條件的班次與剩餘座位。"""
    return schedule_service.search(
        date, from_station_id, to_station_id, departure_time_from, departure_time_to)
```

註冊 `schedules.router`。

### 用途
- `train_stops` JOIN 兩次（`fs`、`ts`），用 `fs.stop_seq < ts.stop_seq` **同時**處理「兩站都有停」和「方向正確」。
- 剩餘座位數直接重用步驟 8 的 `list_available()`，**0 席也照樣回傳**。
- 營運期間外回 `[]`（200），不是錯誤，這是規格的特殊規定。

### 結果

```bash
curl "http://localhost:8000/schedules?date=2026-12-07&from_station_id=TPE&to_station_id=TXG"
# [{"train_no":"0601","date":"2026-12-07","departure_time":"06:30","arrival_time":"07:30","remain_seats":40},
#  {"train_no":"0603","date":"2026-12-07","departure_time":"07:00","arrival_time":"07:58","remain_seats":20}, ...]
```

（2026-12-07 是週一，以上是我實際執行的輸出。）

---

## 步驟 10：B4 POST /bookings（配位 + 交易 + 鎖）

這是**核心二（防超賣）**和**核心三（配位）**。分四個小步驟做。

### 10-1. 配位演算法 `services/seat_allocator.py`（純 Python，不碰資料庫）

```python
from typing import Any

from app.core.errors import ApiError

SEAT_LETTERS = "ABCDE"
# 靠窗：A、E；靠走道：C、D；B 是中間座
PREFERENCE_LETTERS = {"window": {"A", "E"}, "aisle": {"C", "D"}}


def choose_seats(available: list[dict[str, Any]], seat_count: int,
                 preference: str | None, adjacent: bool) -> list[dict[str, Any]]:
    # 規格要求的判斷順序：先看總數，再看偏好 / 連號
    if len(available) < seat_count:
        raise ApiError(409, "NO_SEAT", "指定區間沒有足夠座位")

    if preference is not None:
        wanted = PREFERENCE_LETTERS[preference]
        matched = [seat for seat in available if seat["seat_letter"] in wanted]
        if not matched:
            raise ApiError(409, "NO_PREFERENCE", "沒有符合偏好的空位")
        return matched[:1]

    if adjacent:
        group = find_adjacent_seats(available, seat_count)
        if group is None:
            raise ApiError(409, "NO_ADJACENT_SEATS", "找不到足夠張數的連號座位")
        return group

    # 沒有任何需求：直接拿前面幾個空位
    return available[:seat_count]


def find_adjacent_seats(available, seat_count):
    """找同車廂、同排、字母連續的 seat_count 個座位（走道不算間隔，C、D 相鄰）。"""
    rows: dict[tuple[int, int], dict[str, dict[str, Any]]] = {}
    for seat in available:
        key = (seat["car_no"], seat["row_no"])
        rows.setdefault(key, {})[seat["seat_letter"]] = seat

    for key in sorted(rows):
        free = rows[key]
        # 滑動視窗：要 3 張就檢查 ABC、BCD、CDE
        for start in range(len(SEAT_LETTERS) - seat_count + 1):
            letters = SEAT_LETTERS[start : start + seat_count]
            if all(letter in free for letter in letters):
                return [free[letter] for letter in letters]
    return None
```

**用途**：獨立成純函式，好測試、好改（現場改 code 常考「新增一種偏好」，只要改 `PREFERENCE_LETTERS`）。

### 10-2. 資料存取

**`repositories/user_repository.py` 新增 `exists()`**

```python
    def exists(self, user_id: str) -> bool:
        row = self.conn.execute(
            "SELECT 1 FROM users WHERE user_id = %s", (user_id,)
        ).fetchone()
        return row is not None
```

**`repositories/train_repository.py` 新增 `lock_train()`**

```python
    def lock_train(self, train_no: str) -> None:
        """鎖住這個車次（SELECT ... FOR UPDATE）。
        同一個車次的訂票交易必須排隊；鎖會在 COMMIT 或 ROLLBACK 時自動釋放。
        """
        self.conn.execute(
            "SELECT train_no FROM trains WHERE train_no = %s FOR UPDATE",
            (train_no,),
        )
```

**新增 `repositories/booking_repository.py`**（這一步需要的方法；`lock_booking`、`mark_cancelled` 在步驟 11）

```python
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
    def __init__(self, conn: psycopg.Connection):
        self.conn = conn

    def next_booking_id(self) -> str:
        """nextval() 由資料庫保證：很多人同時訂票也不會拿到同一個號碼。"""
        row = self.conn.execute("SELECT nextval('booking_no_seq') AS n").fetchone()
        return f"B{row['n']:04d}"

    def insert_booking(self, booking_id, user_id, train_no, travel_date,
                       from_station_id, to_station_id, seat_count, preference, adjacent):
        self.conn.execute(
            """
            INSERT INTO bookings (booking_id, user_id, train_no, travel_date,
                                  from_station_id, to_station_id, seat_count,
                                  preference, adjacent)
            VALUES (%s, %s, %s, %s, %s, %s, %s, %s, %s)
            """,
            (booking_id, user_id, train_no, travel_date, from_station_id,
             to_station_id, seat_count, preference, adjacent),
        )

    def insert_ticket(self, booking_id, train_no, car_no, row_no, letter):
        self.conn.execute(
            """
            INSERT INTO tickets (booking_id, train_no, car_no, row_no, seat_letter)
            VALUES (%s, %s, %s, %s, %s)
            """,
            (booking_id, train_no, car_no, row_no, letter),
        )

    def find_by_user(self, user_id: str, booking_id: str | None = None):
        """查某使用者的訂單；有給 booking_id 就只查那一筆。"""
        query = BOOKING_SELECT + " WHERE b.user_id = %s"
        params: list[Any] = [user_id]
        if booking_id is not None:
            query += " AND b.booking_id = %s"
            params.append(booking_id)
        query += " ORDER BY b.created_at, b.booking_id"
        return self.conn.execute(query, params).fetchall()

    def list_seats(self, booking_id: str):
        return self.conn.execute(
            """
            SELECT car_no, row_no, seat_letter FROM tickets
            WHERE booking_id = %s ORDER BY car_no, row_no, seat_letter
            """,
            (booking_id,),
        ).fetchall()
```

### 10-3. 回應格式 `responses/booking.py`

```python
from dataclasses import dataclass
from typing import Any

from app.responses.seat import SeatResponse, to_seat_response


@dataclass
class BookingResponse:
    """建立訂單、取消訂單、查詢訂單共用的訂單格式。"""
    booking_id: str
    user_id: str
    train_no: str
    date: str
    from_station_id: str
    to_station_id: str
    departure_time: str
    arrival_time: str
    seat_count: int
    seats: list[SeatResponse]
    preference: str | None
    preference_met: bool | None
    adjacent_met: bool | None
    status: str


def to_booking_response(row: dict[str, Any], seat_rows: list[dict[str, Any]]) -> BookingResponse:
    """preference_met / adjacent_met：沒指定 → null；有指定 → true
    （配不到時訂單根本不會建立，所以存在的訂單一定是達成的）"""
    return BookingResponse(
        booking_id=row["booking_id"], user_id=row["user_id"], train_no=row["train_no"],
        date=row["travel_date"].isoformat(),
        from_station_id=row["from_station_id"], to_station_id=row["to_station_id"],
        departure_time=row["departure_time"], arrival_time=row["arrival_time"],
        seat_count=row["seat_count"],
        seats=[to_seat_response(seat) for seat in seat_rows],
        preference=row["preference"],
        preference_met=True if row["preference"] is not None else None,
        adjacent_met=True if row["adjacent"] else None,
        status=row["status"],
    )
```

### 10-4. 商業邏輯 `services/booking_service.py`（`create_booking` 部分）

**先檢查 JSON 格式（不查資料庫）**

```python
def check_user(conn, user_id: Any) -> str:
    """user_id 必填，而且使用者必須存在（否則 422）。"""
    user_id = require_text(user_id, "user_id")
    if not UserRepository(conn).exists(user_id):
        raise invalid_parameter(f"使用者 {user_id} 不存在")
    return user_id


def parse_booking_request(body: Any) -> dict[str, Any]:
    if not isinstance(body, dict):
        raise invalid_parameter("請求內容必須是 JSON 物件")

    # seat_count 必須是整數（Python 的 True 也算 int，所以要排除 bool）
    seat_count = body.get("seat_count")
    if not isinstance(seat_count, int) or isinstance(seat_count, bool):
        raise invalid_parameter("seat_count 為必填，且必須是整數")
    if not 1 <= seat_count <= config.MAX_SEATS_PER_BOOKING:
        raise invalid_parameter("seat_count 必須介於 1 到 5")

    preference = body.get("preference")
    if preference is not None and preference not in ("window", "aisle"):
        raise invalid_parameter("preference 只能是 window、aisle 或 null")

    adjacent = body.get("adjacent")
    if adjacent is None:
        adjacent = False
    if not isinstance(adjacent, bool):
        raise invalid_parameter("adjacent 必須是 true 或 false")

    if seat_count > 1 and preference is not None:
        raise invalid_parameter("座位偏好只適用於 1 張票")
    if seat_count == 1 and adjacent:
        raise invalid_parameter("連號只適用於 2 張以上")

    return {
        "user_id": body.get("user_id"),
        "train_no": require_text(body.get("train_no"), "train_no"),
        "travel_date": parse_date(body.get("date"), "date"),
        "from_station_id": require_text(body.get("from_station_id"), "from_station_id"),
        "to_station_id": require_text(body.get("to_station_id"), "to_station_id"),
        "seat_count": seat_count,
        "preference": preference,
        "adjacent": adjacent,
    }


def load_booking(conn, user_id: str, booking_id: str) -> BookingResponse:
    repo = BookingRepository(conn)
    row = repo.find_by_user(user_id, booking_id)[0]
    return to_booking_response(row, repo.list_seats(booking_id))
```

**交易本體（最重要的一段）**

```python
class BookingService:
    def create_booking(self, body: Any) -> BookingResponse:
        request = parse_booking_request(body)                       # 1. 格式 → 422

        with get_connection() as conn:
            user_id = check_user(conn, request["user_id"])          # 2. 使用者 → 422
            trip = check_trip(conn, request["train_no"], request["travel_date"],
                              request["from_station_id"], request["to_station_id"])

            conn.execute("BEGIN")                                   # 3. 交易開始
            try:
                # 3-1. 鎖住車次：同一車次的訂票在這裡排隊
                TrainRepository(conn).lock_train(trip.train_no)

                # 3-2. 拿到鎖之後才查空位，保證看到的是最新狀態
                available = SeatRepository(conn).list_available(
                    trip.train_no, trip.travel_date, trip.from_seq, trip.to_seq)

                # 3-3. 挑座位；挑不到會丟 409，跳到 except 做 ROLLBACK
                chosen = choose_seats(available, request["seat_count"],
                                      request["preference"], request["adjacent"])

                # 3-4. 寫入訂單與每一張車票
                repo = BookingRepository(conn)
                booking_id = repo.next_booking_id()
                repo.insert_booking(booking_id, user_id, trip.train_no, trip.travel_date,
                                    trip.from_station_id, trip.to_station_id,
                                    request["seat_count"], request["preference"],
                                    request["adjacent"])
                for seat in chosen:
                    repo.insert_ticket(booking_id, trip.train_no, seat["car_no"],
                                       seat["row_no"], seat["seat_letter"])

                conn.execute("COMMIT")                              # 3-5. 提交，同時釋放鎖
            except Exception:
                conn.execute("ROLLBACK")                            # 任何錯誤：全部撤銷
                raise

            return load_booking(conn, user_id, booking_id)
```

### 10-5. 路由 `api/bookings.py`（先寫 POST）

```python
from typing import Any

from fastapi import APIRouter, Depends

from app.api.json_body import read_json_body
from app.services.booking_service import BookingService

router = APIRouter()
booking_service = BookingService()


@router.post("/bookings")
def create_booking(body: Any = Depends(read_json_body)):
    """POST /bookings：建立訂單並自動配位。"""
    return booking_service.create_booking(body)
```

註冊 `bookings.router`。

### 用途：為什麼要「先鎖、再查、再寫」

沒有鎖時，剩 1 席、A 和 B 同時訂：

```text
時間  A                         B
 1    查空位 → 有 1-1A
 2                              查空位 → 也看到 1-1A
 3    寫入車票 1-1A
 4                              寫入車票 1-1A   ← 重複賣出！
```

加了 `SELECT ... FOR UPDATE` 鎖車次列之後：

```text
時間  A                                  B
 1    BEGIN; 鎖車次 ✔
 2                                       BEGIN; 鎖車次 → 等待…
 3    查空位 → 1-1A；寫入；COMMIT（放鎖）
 4                                       拿到鎖 ✔；查空位 → 沒了 → 409 NO_SEAT；ROLLBACK
```

- PostgreSQL 預設隔離層級 **READ COMMITTED**：每條 SQL 會看到「開始前已 COMMIT 的資料」。B 拿到鎖後才查空位，那時 A 已經 COMMIT，所以一定看得到。**鎖一定要在查空位之前**。
- **為什麼鎖「車次」不鎖「座位」？** 還沒被訂的座位沒有車票列可以鎖；而且同一座位不同區間可以賣給不同人，判斷時要看整組車票。鎖車次最簡單、最好證明正確。缺點是同車次不同日期也會排隊，但每筆交易只有幾毫秒。
- **為什麼不用 SERIALIZABLE？** 衝突時 PostgreSQL 會讓其中一個交易失敗，程式必須自己重試。`FOR UPDATE` 是排隊等，不需要重試。
- **不會死結**：每個交易只拿一個鎖。
- 使用者、車站等檢查放在 `BEGIN` 之前，讓持有鎖的時間越短越好。
- 對應規格 A1（不足就整筆失敗、不留占位）、A2（並行防超賣）。

### 結果

```bash
curl -X POST http://localhost:8000/bookings -H "Content-Type: application/json" \
  -d '{"user_id":"U002","train_no":"0601","date":"2026-12-14","from_station_id":"TPE","to_station_id":"TXG","seat_count":1,"preference":"window"}'
```

我實際執行的回應：

```json
{"booking_id":"B0088","user_id":"U002","train_no":"0601","date":"2026-12-14",
 "from_station_id":"TPE","to_station_id":"TXG","departure_time":"06:30","arrival_time":"07:30",
 "seat_count":1,"seats":[{"seat_id":"1-1A","car_no":1,"row_no":1,"seat_letter":"A"}],
 "preference":"window","preference_met":true,"adjacent_met":null,"status":"confirmed"}
```

（編號是 B0088 是因為我先跑過測試。全新資料庫的第一筆會是 B0001。）

再查同一段區間的 `/seats`，`available_seat_count` 會從 40 變 39。送壞掉的 JSON：

```bash
curl -X POST http://localhost:8000/bookings -d '{bad'
# {"error":{"code":"INVALID_JSON","message":"請求 JSON 無法解析"}}
```

---

## 步驟 11：B5 查詢訂單、B6 取消訂單

### 新增到 `booking_repository.py`

```python
    def lock_booking(self, booking_id: str, user_id: str):
        """鎖住某使用者的某筆訂單，回傳它目前的狀態。"""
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
```

### 新增到 `BookingService`

```python
    def list_bookings(self, user_id: Any, booking_id: Any) -> list[BookingResponse]:
        if booking_id == "":           # booking_id 選填；空字串視為沒給
            booking_id = None

        with get_connection() as conn:
            user_id = check_user(conn, user_id)
            repo = BookingRepository(conn)
            rows = repo.find_by_user(user_id, booking_id)
            return [to_booking_response(row, repo.list_seats(row["booking_id"]))
                    for row in rows]

    def cancel_booking(self, booking_id: str, body: Any) -> BookingResponse:
        if not isinstance(body, dict):
            raise invalid_parameter("請求內容必須是 JSON 物件")

        with get_connection() as conn:
            user_id = check_user(conn, body.get("user_id"))
            repo = BookingRepository(conn)

            conn.execute("BEGIN")
            try:
                booking = repo.lock_booking(booking_id, user_id)
                if booking is None:
                    raise not_found("找不到這位使用者的這筆訂單")
                if booking["status"] == "cancelled":
                    raise ApiError(409, "ALREADY_CANCELLED", "訂單已經取消過了")
                repo.mark_cancelled(booking_id)
                conn.execute("COMMIT")
            except Exception:
                conn.execute("ROLLBACK")
                raise

            return load_booking(conn, user_id, booking_id)
```

### 新增到 `api/bookings.py`

```python
@router.get("/bookings")
def list_bookings(user_id: str | None = None, booking_id: str | None = None):
    """GET /bookings：查詢使用者的全部訂單，或指定的一筆訂單。"""
    return booking_service.list_bookings(user_id, booking_id)


@router.post("/bookings/{booking_id}/cancel")
def cancel_booking(booking_id: str, body: Any = Depends(read_json_body)):
    """POST /bookings/{booking_id}/cancel：取消整筆訂單。"""
    return booking_service.cancel_booking(booking_id, body)
```

### 用途
- **查詢**：訂單不存在或不屬於這位使用者 → 回 `[]`（200）；使用者不存在 → 422。出發 / 抵達時間不存在 `bookings`，查詢時從 `train_stops` JOIN（避免遞移相依）。
- **取消不刪車票**：只改 `status`，因為步驟 8 的 SQL 只看 `confirmed`，座位就自動釋出，車票資料保留供歷史查詢。
- **`FOR UPDATE` 鎖訂單**：同一筆訂單同時送兩個取消請求時，第二個會等第一個 COMMIT，然後讀到 `cancelled` → 409，不會兩個都成功。

### 結果

```bash
curl "http://localhost:8000/bookings?user_id=U002"
curl -X POST http://localhost:8000/bookings/B0001/cancel -H "Content-Type: application/json" -d '{"user_id":"U002"}'
# 回傳的訂單 status 變成 "cancelled"；再查一次 /seats，空位數加回來
# 再取消一次 → 409 ALREADY_CANCELLED；用別人的 user_id 取消 → 404 NOT_FOUND
```

到這裡，**後端 B1～B6、A1～A4 全部完成**。

---

## 步驟 12：前端串接（Nginx + main.js + HTML）

> Template 的前端其實已經做了不少：`POST /bookings`、訂單明細頁的 `GET /bookings`、`renderStations()`、`renderSchedules()`、張數改變時自動停用偏好 / 連號，這些都已經寫好。要補的只有 **4 個 TODO + 1 個新功能**。

### 12-1. `frontend/nginx.conf`：代理所有 API

Template 只代理 `/users` 和 `/bookings`。完成版改成每個 API 一個 `location`，而且 `proxy_pass` 只寫主機、不寫路徑：

```nginx
    # proxy_pass 後面只寫主機、不寫路徑，代表「原本的路徑與查詢參數照原樣轉送」
    location = /users {
        proxy_pass http://backend:8000;
        proxy_http_version 1.1;
        proxy_set_header Host $host;
        proxy_set_header X-Forwarded-For $proxy_add_x_forwarded_for;
    }
    location = /stations   { proxy_pass http://backend:8000; ... }
    location = /schedules  { proxy_pass http://backend:8000; ... }
    location = /seats      { proxy_pass http://backend:8000; ... }
    location = /bookings   { proxy_pass http://backend:8000; ... }

    # POST /bookings/{booking_id}/cancel（注意：沒有 =，是前綴比對）
    location /bookings/ {
        proxy_pass http://backend:8000;
        ...
    }
```

（`...` 是同樣的三行 `proxy_http_version`、`proxy_set_header`，完成版每個 location 都有寫。）

**用途**：前端在 8080，API 在 8000。透過 Nginx 代理，前端用相對路徑 `/stations` 就能打到後端。`location = /bookings` 是完全比對，接不到 `/bookings/B0001/cancel`，所以要另外加前綴比對的 `location /bookings/`。

### 12-2. `frontend/js/main.js`：補完 4 個 TODO

**TODO 1：首頁載入車站**（`initializeSearch()` 裡）

```js
    // Load stations from GET /stations and fill both dropdowns.
    async function loadStations() {
      try {
        const stations = await requestBookingsJson("/stations", { method: "GET" });
        renderStations(stations);
      } catch (error) {
        const reason = error.name === "AbortError" ? "The request timed out." : error.message;
        setMessage("search-message", "Unable to load stations. " + reason, true);
      }
    }
    loadStations();
```

**TODO 2：查車次**（同一個函式的 submit handler，記得加 `async`）

```js
    form.addEventListener("submit", async function (event) {
      ...
      setMessage("search-message", "Searching trains…");
      try {
        const schedules = await requestBookingsJson("/schedules?" + params.toString(), { method: "GET" });
        renderSchedules(schedules, params);
        setMessage("search-message", schedules.length + " train(s) found.");
      } catch (error) {
        const reason = error.name === "AbortError" ? "The request timed out." : error.message;
        setMessage("search-message", "Unable to search trains. " + reason, true);
      }
    });
```

**TODO 3：訂單總覽查詢**（`initializeBookings()`）

```js
    form.addEventListener("submit", async function (event) {
      event.preventDefault();
      if (!currentUserId) { setMessage("bookings-message", "Select a user first.", true); return; }
      const params = collectBookingsQuery();
      const userId = currentUserId;

      setMessage("bookings-message", "Searching bookings…");
      try {
        const bookings = await requestBookingsJson(BOOKINGS_URL + "?" + params.toString(), { method: "GET" });
        // Do not show a stale response if the user changed while the request was pending.
        if (userId !== currentUserId) return;
        renderBookings(bookings);
        setMessage("bookings-message", bookings.length + " booking(s) found.");
      } catch (error) {
        if (userId !== currentUserId) return;
        const reason = error.name === "AbortError" ? "The request timed out." : error.message;
        setMessage("bookings-message", "Unable to search bookings. " + reason, true);
      }
    });
```

**TODO 4：取消訂單**（`initializeDetail()`）

```js
    cancel.addEventListener("click", async function () {
      if (!currentUserId) { setMessage("detail-message", "Select a user first.", true); return; }
      const bookingId = query.get("booking_id") || "";
      if (!bookingId) { setMessage("detail-message", "Select a booking from the Booking Overview page.", true); return; }
      if (!window.confirm("Cancel booking " + bookingId + " and all of its tickets?")) return;

      cancel.disabled = true;
      setMessage("detail-message", "Cancelling booking…");
      try {
        const booking = await requestBookingsJson(BOOKINGS_URL + "/" + encodeURIComponent(bookingId) + "/cancel", {
          method: "POST",
          headers: { "Content-Type": "application/json" },
          body: JSON.stringify({ user_id: getCurrentUserId() })
        });
        renderBookingDetails([booking]);   // 用後端回傳的狀態更新畫面，不要自己先改
        setMessage("detail-message", "Booking cancelled. Its seats are available for sale again.");
      } catch (error) {
        const reason = error.name === "AbortError" ? "The request timed out." : error.message;
        setMessage("detail-message", "Unable to cancel booking. " + reason, true);
        cancel.disabled = !displayedBooking || displayedBooking.status === "cancelled";
      }
    });
```

**新功能：訂票頁查空位**（新增函式，並在檔案最後的初始化區加一行 `initializeSeats();`）

```js
  function initializeSeats() {
    const button = document.getElementById("check-seats");
    if (!button) return;
    button.addEventListener("click", async function () {
      const list = document.getElementById("seat-list");
      list.textContent = "";
      if (!selectedTrip || !selectedTrip.train_no || !selectedTrip.date ||
          !selectedTrip.from_station_id || !selectedTrip.to_station_id) {
        setMessage("seats-message", "Select a train from the search results first.", true); return;
      }
      const params = new URLSearchParams({
        train_no: selectedTrip.train_no,
        date: selectedTrip.date,
        from_station_id: selectedTrip.from_station_id,
        to_station_id: selectedTrip.to_station_id
      });
      setMessage("seats-message", "Loading seats…");
      try {
        const data = await requestBookingsJson("/seats?" + params.toString(), { method: "GET" });
        setMessage("seats-message", data.available_seat_count + " seat(s) available for the whole trip.");
        list.textContent = data.seats.map(function (seat) { return seat.seat_id; }).join(", ");
      } catch (error) {
        const reason = error.name === "AbortError" ? "The request timed out." : error.message;
        setMessage("seats-message", "Unable to load seats. " + reason, true);
      }
    });
  }
```

另外把 `requestBookingsJson()` 錯誤訊息裡的 `"Booking API"` 改成 `"API"`（因為現在不只訂票會用它），並更新檔案開頭的說明註解。

### 12-3. HTML

**`booking.html`**：
1. 在「Booking Information」區塊**之前**新增查空位區塊：

```html
    <section class="panel" aria-labelledby="seats-title">
      <h2 id="seats-title">Available Seats</h2>
      <p class="help">Shows the seats that are free for the whole selected trip.</p>
      <div class="actions"><button id="check-seats" class="button button-secondary" type="button">Check Available Seats</button></div>
      <p id="seats-message" class="message" role="status" aria-live="polite"></p>
      <p id="seat-list" class="help"></p>
    </section>
```

2. 偏好欄位由文字框改成下拉選單（避免使用者輸入 `abc`）：

```html
            <select id="preference" name="preference" aria-describedby="preference-help">
              <option value="">No preference</option>
              <option value="window">window (A / E seats)</option>
              <option value="aisle">aisle (C / D seats)</option>
            </select>
            <p id="preference-help" class="help">For a single ticket only: window seat (A, E) or aisle seat (C, D).</p>
```

`main.js` 原本用 `.value` 讀偏好、空字串送 `null`，`<select>` 也適用，所以 JS 不用改。

**`index.html`、`bookings.html`、`booking-detail.html`**：只把註解裡的 `TODO:` 改成已完成的說明，不影響功能。

### 用途
- 規格說「前端修改不加分」，但 Demo 和**現場改 code 是用前端測**，所以一定要接通。
- 錯誤會顯示後端的 `code: message`，例如 `NO_SEAT: 指定區間沒有足夠座位`，Demo 時很直觀。

### 結果
開 <http://localhost:8080>：選使用者 → 查車次（車站下拉選單有 8 站）→ `Book This Train` → `Check Available Seats` 顯示空位 → `Confirm Booking` 跳到明細頁 → 訂單總覽能查到 → 明細頁能取消。

---

## 步驟 13：自動測試

### 新增的檔案
`tests/api_test.py`（519 行，只用 Python 內建模組，不用安裝套件）

### 結構

| 函式 | 測什麼 |
| --- | --- |
| `test_b1_stations` | 車站順序與欄位 |
| `test_b2_schedules` | 排序、時間篩選含端點、南下 / 北上、未停靠、行駛日、營運期間外、各種 422 |
| `test_b3_seats` | 座位數、排序與格式、404 與 422 的各種情況 |
| `test_b4_validation` | 21 種不合法輸入、合法邊界 |
| `test_b4_b6_segments_and_cancel` | 訂滿臺北→臺中後：重疊區間 0 席、相接區間 20 席；取消後立即可再售 |
| `test_b5_bookings` | 含已取消、別人的訂單回 `[]` |
| `test_a1_atomic` | 剩 4 席要 5 張 → 409，且失敗後仍剩 4 席 |
| `test_a2_concurrency` | 兩筆 3 張同時搶 4 席恰好一筆成功；20 人搶 1 席；50 人搶 40 席恰好 40 人成功且不重複 |
| `test_a3_a4_preference_and_adjacent` | 靠窗 / 走道、5 張連號、「空位夠但沒連號」、「沒有靠窗」 |
| `test_misc` | 不存在的路徑 → 404 |

並行測試用 `threading.Barrier` 讓多個執行緒在同一瞬間送出請求。

### 用途
- 規格的 B1～B6、A1～A4 是用 **API 測試**評分（含隱藏測試），自己先寫一套能大幅降低風險。
- 現場改 code 後跑一次，確認沒改壞其他功能。

### 結果

```bash
docker compose down -v
docker compose up --build -d
python3 tests/api_test.py          # 也可以 python3 tests/api_test.py http://localhost:8080 經過 Nginx 測
```

最後一行應該是 `結果：96 通過，0 失敗`（我實際跑過，見附錄 A）。

---

## 步驟 14：文件與繳交打包

### 新增 / 修改的檔案

| 檔案 | 內容 |
| --- | --- |
| `README.md` | 重寫：快速開始、專案結構、使用方式、API 一覽與錯誤碼、**相對於範本改了什麼**、設計理由、驗證結果、繳交方式 |
| `backend/README.md`、`frontend/README.md` | 更新成 FastAPI 與已串接的狀態 |
| `docs/解題說明與操作流程.md` | 909 行完整解題說明：ERD、正規化推導、每個 API 的解題過程、15 題問答準備、5 個現場改 code 範例、繳交檢查清單 |
| `scripts/make_submission.py` | 產生 `DB_Final_Group<組號>.zip` |
| `.gitignore` | 加上 `.gstack/` 和 `DB_Final_Group*.zip` |

### `make_submission.py` 做了什麼

```bash
python3 scripts/make_submission.py 07     # 產生 DB_Final_Group07.zip
```

- 打包**目前資料夾裡的檔案**（不需要先 commit）
- 排除 `.venv/`、`__pycache__/`、`.ruff_cache/`、`.env`、`.git/`、`node_modules/`、`TA_requirements/`、`.DS_Store` 等（規格說含虛擬環境會**扣 10 分**）
- **保留空的 `data/` 資料夾**（規格要求，助教會放自己的 CSV）
- 最後檢查 `README.md`、`schema/schema.sql`、`docker-compose.yml` 都在

### 用途
- 問答佔 30%、現場改 code 佔 20%，文件讓每個組員都能說明設計、快速找到要改的檔案。
- 打包腳本避免最後一刻手動壓縮時夾帶 `.venv` 被扣分。

### 結果
繳交前建議模擬一次助教流程：解壓 ZIP 到新資料夾 → 放入 CSV → `docker compose up --build` → 跑測試。

---

## 附錄 A：我實際跑過的驗證結果

環境：沙盒裡沒有 Docker daemon，所以我用本機 **PostgreSQL 16** + `uvicorn` 直接跑完成版的後端（程式碼未修改），結果如下：

| 項目 | 結果 |
| --- | --- |
| `db_init.py` 第一次執行 | users 5、stations 8、trains 22、train_days 134、train_stops 133、seats 700 |
| `db_init.py` 第二次執行 | `database already initialized, skip`（不會覆蓋資料） |
| `GET /stations`、`/schedules`、`/seats`、`POST /bookings` | 回應格式與上面各步驟的「結果」相同 |
| 壞 JSON、不存在的路徑 | `INVALID_JSON`（400）、`NOT_FOUND`（404） |
| `tests/api_test.py` | **96 通過，0 失敗** |

**實驗：把 `lock_train()` 那行拿掉會怎樣？**（問答 Q5 的實證）

我把 `booking_service.py` 裡的 `TrainRepository(conn).lock_train(trip.train_no)` 換成 `pass`，然後對 0603（1 節車廂、20 席）先訂掉 19 席，再讓 20 個執行緒同時搶最後 1 席，跑了三個不同日期：

| 版本 | 成功人數 |
| --- | --- |
| 有鎖（原版） | 1（正確） |
| 拿掉鎖，第 1 次 | 0（那天已被前面的測試訂滿） |
| 拿掉鎖，第 2 次（2027-01-04） | **7 人同時買到同一個座位 1-4E** |
| 拿掉鎖，第 3 次 | 1 |

用 SQL 確認：

```sql
SELECT b.travel_date, t.car_no, t.row_no, t.seat_letter, count(*)
FROM tickets t JOIN bookings b USING (booking_id)
WHERE b.train_no = '0603' AND b.status = 'confirmed'
GROUP BY 1,2,3,4 HAVING count(*) > 1;
--  2027-01-04 | 1 | 4 | E | 7
```

**重點**：沒有鎖時超賣**不一定每次都發生**（第 3 次就剛好沒撞到），這就是並行 bug 難抓的原因，也是測試裡要讓 20、50 個執行緒一起搶的理由。另外，資料庫本身沒有擋下重複，因為 `tickets` 的主鍵含 `booking_id`，不同訂單的同一座位不會衝突（同座位在不同區間本來就可以重複賣），所以**防超賣完全靠程式的鎖**。

---

## 附錄 B：同學 ZIP 裡不要照抄的東西

同學的 ZIP 是直接從 macOS 壓縮的，裡面有一些不屬於專案的檔案。如果你是把它當參考、自己從 Template 一步步改，**不要**把這些複製過去：

| 路徑 | 是什麼 | 為什麼不要 |
| --- | --- | --- |
| `backend/.venv/` | 同學本機的 Python 虛擬環境 | 繳交含 `.venv` 會扣 10 分；而且裡面的 `bin/python` 是指向同學電腦路徑的連結，在你電腦上無效 |
| `backend/.ruff_cache/` | Ruff 快取 | 自動產生 |
| `.gstack/` | 某個瀏覽器自動化工具的 log | 與專案無關 |
| `.DS_Store`、`__MACOSX/` | macOS 系統檔 | 與專案無關 |
| `TA_requirements/` | 助教規格文件的存檔 | 參考用，不用繳交（打包腳本也會排除） |

---

## 附錄 C：值得注意的小地方（問答可能被問）

1. **`seat_repository.py` 的註解範例和實際序號不一致**：註解寫「臺中(5)→左營(8)」，用的是車站的 `seq`；但 SQL 比的是車次的 `stop_seq`，0601 不停嘉義、臺南，左營其實是第 **6** 站。邏輯沒錯，只是註解容易讓人誤會「比的是 seq」。問答時要講清楚：**比的是 `train_stops.stop_seq`**。
2. **鎖的粒度是整個車次**：同車次不同日期的訂票也會排隊。如果被問「怎麼改得更細」，答案是改成鎖 `(train_no, travel_date)`，例如另建 `train_runs` 表。
3. **`/schedules` 每個車次各查一次空位**（N+1 查詢）：一天最多 22 班，效能足夠；被問優化時，可以說改成一條 SQL 用子查詢一次算完。
4. **訂單編號可能跳號**：sequence 的號碼不會因 ROLLBACK 退回。完成版是在配位成功後才取號，所以 `NO_SEAT` 這類失敗不會用掉號碼，但規格只要求唯一，不要求連續。
5. **最早時間晚於最晚時間**：後端不報錯，自然回 `[]`；前端則會先擋下並顯示訊息。
6. **框架選擇**：如果你們組最後是用 Flask，上面所有 service、repository、SQL 都能原封不動沿用，只有路由層、錯誤處理器、JSON 讀取要用 Flask 的寫法改。

---

> 想更深入了解設計理由、ERD、正規化推導與 15 題問答準備，請讀完成版的 `docs/解題說明與操作流程.md`，它和這份教學互補：這份講「怎麼一步步改出來」，那份講「為什麼這樣設計、怎麼回答問題」。

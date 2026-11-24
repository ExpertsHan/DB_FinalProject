# Mini THSR Backend

本專案為資料庫系統期末專題「Mini THSR 高鐵訂票系統」的後端，以 **FastAPI + psycopg 3 + PostgreSQL** 實作所有 API：`/users`、`/stations`、`/schedules`、`/seats`、`/bookings`、`/bookings/{booking_id}/cancel`。

## Tech Stack

| 項目     | 使用                       |
| -------- | -------------------------- |
| 語言     | Python 3.12                |
| 框架     | FastAPI + uvicorn          |
| 資料庫   | PostgreSQL 17              |
| DB 驅動  | psycopg 3                  |
| 套件管理 | uv                         |
| 格式化   | Ruff                       |
| 容器     | Docker + Docker Compose    |

## Project Structure

```text
backend/
├── Dockerfile             # 後端映像檔：Python 環境、安裝套件、啟動指令
├── pyproject.toml         # 專案設定：相依套件、Ruff 設定
├── uv.lock                # uv 鎖定的套件版本
├── run.py                 # 後端進入點：用 uvicorn 啟動 FastAPI
├── db_init.py             # 資料庫初始化：建表 + 匯入 CSV + 產生座位
└── app/
    ├── __init__.py        # create_app()：建立並設定 FastAPI app
    ├── core/
    │   ├── config.py      # 讀取環境變數、路徑、營運期間
    │   ├── database.py    # 建立資料庫連線
    │   ├── errors.py      # ApiError 與統一錯誤格式 {"error": {...}}
    │   └── validators.py  # 檢查日期、時間、必填字串
    ├── api/               # 路由層：定義 API 端點（APIRouter）
    │   ├── users.py  stations.py  schedules.py  seats.py  bookings.py
    │   └── json_body.py   # 讀取 JSON，壞掉時回 400 INVALID_JSON
    ├── services/          # 商業邏輯層：驗證、交易、配位
    │   ├── trip_checker.py    # 檢查車次 + 日期 + 起迄站
    │   ├── seat_allocator.py  # 配位規則（偏好、連號）
    │   └── *_service.py
    ├── repositories/      # 資料存取層：所有 SQL 都在這裡
    └── responses/         # API 回應格式（dataclass）
```

### Request Flow

```text
HTTP 請求 → api（路由）→ services（驗證、交易、配位）→ repositories（SQL）→ PostgreSQL
                                   ↓
HTTP 回應 ← FastAPI 轉 JSON ← responses（回應格式）
```

## Prerequisites

開始前請先安裝以下工具。

### uv

uv 是以 Rust 撰寫的 Python 套件管理工具，安裝速度遠快於 pip，只需一個工具即可管理 Python 版本、虛擬環境 ( `.venv` ) 與套件依賴 ( `pyproject.toml` )。

uv 會依 `.python-version` 自動下載對應版本的 Python ( **不需另外安裝 Python** ) 並建立虛擬環境，再依 `uv.lock` 安裝鎖定版本的套件，確保每個人的開發環境一致。

**Windows ( PowerShell )**

```powershell
powershell -ExecutionPolicy ByPass -c "irm https://astral.sh/uv/install.ps1 | iex"
```

**macOS / Linux**

```bash
curl -LsSf https://astral.sh/uv/install.sh | sh
```

安裝後重新開啟終端機，確認：

```bash
uv --version
```

常用指令（在 `backend/` 執行）：

| 指令                       | 用途                                       |
| -------------------------- | ------------------------------------------ |
| `uv sync`                  | 依 `uv.lock` 建立 `.venv` 並安裝 |
| `uv run <指令>`            | 在專案虛擬環境中執行指令                   |
| `uv add <套件>`            | 新增套件 ( 更新 `pyproject.toml` 與 `uv.lock` ) |
| `uv add --dev <套件>`      | 新增開發用套件                             |
| `uv remove <套件>`         | 移除套件                                   |
| `uv lock --upgrade`        | 升級所有套件並更新 `uv.lock`               |

### Docker

Docker 是一個容器化平台，能將應用程式與其執行環境 ( 語言版本、系統套件、相依套件 ) 一併打包成獨立的容器。容器與本機彼此隔離，在容器內安裝任何軟體都不會影響本機設定；所需的執行環境也已預先打包在容器中，省去繁瑣的安裝與環境配置。

Docker Compose 用於同時管理多個容器。本專案以 `Dockerfile` 定義後端映像檔的建置方式，並以 `docker-compose.yml` 定義各服務的映像檔版本與啟動方式。

**Windows / macOS**

安裝 [Docker Desktop](https://www.docker.com/products/docker-desktop/) ( 已內含 Compose；Windows 需啟用 WSL 2 )，安裝後需**開啟 Docker Desktop** 才能使用。

**Linux**

```bash
curl -fsSL https://get.docker.com | sh       # 安裝 Docker Engine 與 Compose plugin
sudo usermod -aG docker $USER                # 免 sudo 執行 docker，重新登入後生效
```

安裝後確認：

```bash
docker --version
docker compose version
```

常用指令 ( 在專案根目錄執行 )：

| 指令                          | 用途                                 |
| ----------------------------- | ------------------------------------ |
| `docker compose up --build`   | 建置映像檔並啟動所有服務             |
| `docker compose up -d`        | 在背景啟動服務                       |
| `docker compose ps -a`        | 查看服務狀態                         |
| `docker compose logs -f <服務>` | 查看指定服務的 log                 |
| `docker compose stop`         | 停止服務，保留資料                   |
| `docker compose down -v`      | 移除容器與資料庫資料 ( 重置 )        |

## Getting Started

### Run with Docker

在專案根目錄執行：

```bash
docker compose up --build
```

啟動後會依序執行三個服務：`db` ( PostgreSQL ) → `db-init` 建表並匯入 CSV → `backend` ( FastAPI ) 。修改後端程式碼或套件後，需加上 `--build` 重新建置映像檔。

| 服務       | 網址                                                              |
| ---------- | ----------------------------------------------------------------- |
| Backend        | <http://localhost:8000/>                                     |
| PostgreSQL | `localhost:15432`（只綁 127.0.0.1；容器之間仍用 `db:5432`） |

### Run with local uv

開發時建議只用 Docker 啟動資料庫，後端改在本機以 uv 執行。如此一來，修改程式碼後不需重新建置映像檔，uvicorn 偵測到檔案變更也會自動重新載入（`.env` 的 `DEBUG=true` 時）。

```bash
cp .env.example .env             # 第一次使用：建立本機設定
docker compose up -d db-init     # 啟動 db 並完成初始化，不啟動 backend 容器
cd backend
uv sync                          # 安裝套件
uv run python run.py             # 啟動後端
```

- 可用 `docker compose logs db-init` 確認初始化結果 ( `database initialized` 或 `already initialized, skip` )
- 結束時按 `Ctrl + C` 停止後端，再於專案根目錄執行 `docker compose stop` 停止資料庫

### Configuration (`.env`)

`.env` 位於**專案根目錄**，是選用的設定檔：本機執行的後端與 `docker-compose.yml` 的 `${...}` 會讀取它；沒有 `.env` 時一律使用下表的預設值（容器內的 `DEBUG` 固定為 `false`）。

| 變數          | 預設值      | 說明                                     |
| ------------- | ----------- | ---------------------------------------- |
| `DEBUG`       | `false`     | `true` 時本機執行會自動重新載入 |
| `LOG_LEVEL`   | `INFO`      | 最低 log 等級                            |
| `DB_HOST`     | `localhost` | 資料庫主機    |
| `DB_PORT`     | `15432`     | 本機連資料庫的連接埠（compose 把 `127.0.0.1:15432` 對應到容器的 5432；刻意避開 5432 以免與本機已安裝的 PostgreSQL 衝突） |
| `DB_NAME`     | `mini_thsr` | 資料庫名稱                               |
| `DB_USER`     | `postgres`  | 帳號                                     |
| `DB_PASSWORD` | `postgres`  | 密碼                                     |

> [!WARNING]
> `.env` 通常包含帳號、密碼等敏感資訊，已由專案根目錄的 `.gitignore` 排除。請提交 `.env.example` 作為設定範本，不要提交本機 `.env`。

## Data Initialization

第一次啟動時，`db-init` 會自動執行 `schema/schema.sql` 建表，並匯入 `data/` 中的 CSV 檔案。整個過程包在同一個交易裡，任一步驟失敗即全部 rollback。若資料表已存在則略過初始化，不會重複匯入。

### CSV Files

CSV 放在專案根目錄的 `data/` 資料夾，編碼 UTF-8（可含 Excel 的 BOM），第一列為欄位名稱：

| 檔案 | 匯入到 |
| --- | --- |
| `users.csv` | `users`（直接匯入） |
| `stations.csv` | `stations`（直接匯入） |
| `timetable.csv` | 拆成 `trains`、`train_days`、`train_stops`，並依車廂數產生 `seats` |

`timetable.csv` 的車站欄位名稱必須是 `stations.csv` 中的 `station_id`；停靠順序依 `stations.seq` 與行駛方向計算，不依賴欄位順序。

### Reset Database

由於初始化只在資料表尚未建立時執行，更換 CSV、修改 `schema.sql` 或 `.env` 中的資料庫帳密後，需清空資料庫重新初始化：

```bash
docker compose down -v
docker compose up
```

## Development Workflow

新增 API 時，依分層建立對應的檔案：`responses/`（回應格式）→ `repositories/`（SQL）→ `services/`（邏輯）→ `api/`（路由），最後在 `api/__init__.py` 用 `app.include_router()` 註冊。

### Format with Ruff

提交程式碼前，請在 `backend/` 執行：

```bash
uv run ruff check --fix .     # 檢查程式碼並自動修正 ( 含 import 排序 )
uv run ruff format .          # 格式化程式碼
```

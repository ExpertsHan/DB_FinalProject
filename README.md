# Mini THSR 高鐵訂票系統

資料庫系統期末專題。使用 **Python 3.12 + FastAPI + psycopg 3 + PostgreSQL 17**，以 Docker Compose 一個指令啟動資料庫、CSV 匯入、後端 API 與前端網頁。

- 全部 SQL 手寫、參數化查詢，**未使用 ORM**
- 交易由程式明確執行 `BEGIN` / `COMMIT` / `ROLLBACK`
- 並行控制使用 `SELECT ... FOR UPDATE`
- 已完成基本功能 B1～B6 與進階功能 A1～A4

更完整的解題過程、ERD、正規化說明、問答準備與現場改 code 範例，請見 [`docs/解題說明與操作流程.md`](docs/解題說明與操作流程.md)。

---

## 目錄

1. [快速開始（環境需求與啟動步驟）](#1-快速開始環境需求與啟動步驟)
2. [專案結構](#2-專案結構)
3. [怎麼使用](#3-怎麼使用)
4. [API 一覽與錯誤碼](#4-api-一覽與錯誤碼)
5. [相對於助教範本改了哪些東西](#5-相對於助教範本改了哪些東西)
6. [為什麼這樣設計](#6-為什麼這樣設計)
7. [驗證方式與結果](#7-驗證方式與結果)
8. [繳交方式](#8-繳交方式)
9. [技術說明與引用](#9-技術說明與引用)

---

## 1. 快速開始（環境需求與啟動步驟）

### 環境需求

| 項目 | 需求 |
| --- | --- |
| 作業系統 | Windows 10/11、macOS 或常見 Linux 發行版 |
| Docker | Docker Desktop，或 Docker Engine + Docker Compose v2（`docker compose` 指令） |
| 瀏覽器 | Chrome、Edge、Firefox 等現代瀏覽器 |
| Python（選用） | 3.10 以上，只有執行測試腳本 `tests/api_test.py` 與打包腳本時需要，**不需安裝任何套件** |

不需要在主機上安裝 PostgreSQL、Nginx 或任何 Python 套件，全部都在容器裡。

### 使用的連接埠

| 連接埠 | 服務 | 說明 |
| --- | --- | --- |
| `8080` | 前端網頁 | <http://localhost:8080> |
| `8000` | 後端 API | <http://localhost:8000>，所有端點掛在根路徑（規格要求） |
| `15432` | PostgreSQL | 只綁 `127.0.0.1`，方便用 psql / DBeaver 查看；**刻意不用 5432**，避免與本機已安裝的 PostgreSQL 衝突 |

### 啟動步驟

1. 開啟 Docker Desktop，等它顯示正在執行。
2. 確認 `data/` 裡有 `stations.csv`、`timetable.csv`、`users.csv`。
3. 在專案根目錄執行：

   ```bash
   docker compose up --build
   ```

4. 看到 `Uvicorn running on http://0.0.0.0:8000` 後即可使用：
   - 前端：<http://localhost:8080>
   - 後端 API：<http://localhost:8000/stations>
   - API 互動文件（FastAPI 自動產生）：<http://localhost:8000/docs>

啟動時會自動依序執行，**不需要任何手動步驟**，也**不需要 `.env`**：

```text
db（PostgreSQL，等到 healthy）
  └─► db-init（執行 schema/schema.sql 建表，並匯入 data/ 的所有 CSV，完成後結束）
        └─► backend（FastAPI，db-init 成功結束才啟動）
              └─► frontend（Nginx，提供網頁並把 API 請求轉給 backend）
```

### 停止與重置

```bash
docker compose down        # 停止服務；資料庫資料保留（重啟後訂單仍在）
docker compose down -v     # 停止並刪除資料庫資料；下次啟動會從 data/ 的 CSV 重新匯入
```

更換 `data/` 裡的 CSV 後，要先 `docker compose down -v` 再啟動，才會重新匯入（這也是助教的重置流程）。

---

## 2. 專案結構

```text
.
├── README.md                    # 本文件：啟動步驟、環境需求、使用方式、設計說明
├── docker-compose.yml           # 一鍵啟動 db → db-init → backend → frontend
├── .env.example                 # 本機開發用設定範本（選用，Docker 啟動不需要）
├── schema/
│   └── schema.sql               # 建表 DDL（含主外鍵、CHECK、UNIQUE、索引）
├── data/                        # 助教提供的 CSV；繳交時為空資料夾
├── backend/                     # FastAPI + psycopg 後端
│   ├── Dockerfile
│   ├── db_init.py               # 建表 + 匯入 CSV（整個包在一個交易裡）
│   ├── run.py                   # 啟動 uvicorn
│   └── app/
│       ├── api/                 # 路由層：只負責接收 HTTP 參數、呼叫 service
│       ├── services/            # 商業邏輯：驗證、交易、配位
│       │   ├── trip_checker.py  #   檢查「車次 + 日期 + 起迄站」是否合法
│       │   ├── seat_allocator.py#   配位規則（偏好 / 連號），純 Python
│       │   └── booking_service.py#  訂票交易、查詢、取消
│       ├── repositories/        # 資料存取層：所有手寫 SQL 都在這裡
│       ├── responses/           # API 回應格式（dataclass）
│       └── core/                # 設定、資料庫連線、錯誤格式、輸入驗證
├── frontend/                    # 助教範本 HTML / CSS / JS（已串接所有 API）+ Nginx
├── tests/
│   └── api_test.py              # API 自動測試（96 項，只用 Python 內建模組）
├── scripts/
│   └── make_submission.py       # 產生繳交用 ZIP（自動排除 .venv 等、保留空的 data/）
└── docs/
    └── 解題說明與操作流程.md      # 詳細解題過程、ERD、正規化、問答準備
```

---

## 3. 怎麼使用

### 3-1. 用前端操作（Demo 時用這個）

打開 <http://localhost:8080>，右上角先在 **Current User** 下拉選單選一位使用者（清單來自 `GET /users`，會記在瀏覽器裡，換頁也不會消失）。

| 步驟 | 頁面 | 操作 | 呼叫的 API |
| --- | --- | --- | --- |
| 1 | **Train Search**（`index.html`） | 選日期（2026-12-01～2027-01-31）、起站、迄站，可選出發時間範圍，按 **Search Trains**。結果會列出車次、出發／抵達時間、該區間剩餘座位數 | `GET /stations`、`GET /schedules` |
| 2 | 同上 | 在想要的車次按 **Book This Train** | — |
| 3 | **Book Tickets**（`booking.html`） | 按 **Check Available Seats** 可看整段區間都空著的座位 | `GET /seats` |
| 4 | 同上 | 填張數（1～5）。**1 張**時可選偏好 window（A/E）或 aisle（C/D）；**2～5 張**時可勾 **Adjacent Seats** 要求連號。按 **Confirm Booking** | `POST /bookings` |
| 5 | **Booking Details**（`booking-detail.html`） | 訂票成功會自動跳到這頁，顯示訂單編號、座位、偏好是否達成等。按 **Cancel Booking** 可取消整筆訂單 | `GET /bookings?booking_id=`、`POST /bookings/{id}/cancel` |
| 6 | **Booking Overview**（`bookings.html`） | 列出目前使用者的所有訂單（含已取消），也可輸入訂單編號只查一筆 | `GET /bookings` |

失敗時頁面會直接顯示後端的錯誤碼，例如 `NO_SEAT: 指定區間沒有足夠座位`。

> 前端的偏好欄位只在 1 張時能選、連號只在 2 張以上能勾，這只是使用體驗；**後端仍會完整驗證**，因為助教的自動測試會直接呼叫 API。

### 3-2. 直接呼叫 API（不經過前端）

```bash
# 車站列表（由北往南）
curl "http://localhost:8000/stations"

# 查車次：2026-12-07 臺北→臺中，06:00～09:00 出發
curl "http://localhost:8000/schedules?date=2026-12-07&from_station_id=TPE&to_station_id=TXG&departure_time_from=06:00&departure_time_to=09:00"

# 查空位
curl "http://localhost:8000/seats?train_no=0601&date=2026-12-07&from_station_id=TPE&to_station_id=TXG"

# 訂 1 張、靠窗
curl -X POST http://localhost:8000/bookings -H "Content-Type: application/json" \
  -d '{"user_id":"U001","train_no":"0601","date":"2026-12-07","from_station_id":"TPE","to_station_id":"TXG","seat_count":1,"preference":"window"}'

# 訂 3 張、連號
curl -X POST http://localhost:8000/bookings -H "Content-Type: application/json" \
  -d '{"user_id":"U001","train_no":"0601","date":"2026-12-07","from_station_id":"TPE","to_station_id":"TXG","seat_count":3,"adjacent":true}'

# 查訂單（全部 / 指定一筆）
curl "http://localhost:8000/bookings?user_id=U001"
curl "http://localhost:8000/bookings?user_id=U001&booking_id=B0001"

# 取消訂單
curl -X POST http://localhost:8000/bookings/B0001/cancel -H "Content-Type: application/json" -d '{"user_id":"U001"}'
```

也可以開 <http://localhost:8000/docs> 在瀏覽器裡直接試打每一支 API。

> Windows PowerShell 的引號規則不同，建議用 `/docs` 頁面或前端操作。

### 3-3. 直接看資料庫

```bash
docker compose exec db psql -U postgres -d mini_thsr
```

```sql
\dt                                                         -- 列出所有資料表
\d bookings                                                 -- 看欄位、約束、索引
SELECT * FROM train_stops WHERE train_no = '0601' ORDER BY stop_seq;
SELECT * FROM bookings ORDER BY created_at DESC LIMIT 5;
\q
```

用 DBeaver 等 GUI 工具時連 `localhost:15432`，資料庫 `mini_thsr`，帳號密碼 `postgres` / `postgres`。

### 3-4. 執行自動測試

測試要從乾淨的資料庫開始，並使用 `data/` 的公開範例 CSV：

```bash
docker compose down -v
docker compose up --build -d
python3 tests/api_test.py          # Windows 用 python tests/api_test.py
```

結果應為 `結果：96 通過，0 失敗`。若顯示「資料庫不是乾淨的狀態」，代表已經有訂單，先 `docker compose down -v` 再重來。

### 3-5. 本機開發（選用，現場改 code 時較快）

只用 Docker 跑資料庫，後端在本機跑，改程式會自動重新載入：

```bash
cp .env.example .env               # 第一次使用（DEBUG=true、DB_PORT=15432）
docker compose up -d db-init       # 只啟動資料庫並初始化
docker compose stop backend        # 若 backend 容器在跑，先停掉讓出 8000
cd backend
uv sync                            # 安裝套件（需先安裝 uv）
uv run python run.py
```

改完要回到 Docker 版本時，執行 `docker compose up --build`。

---

## 4. API 一覽與錯誤碼

| 編號 | 方法與路徑 | 功能 |
| --- | --- | --- |
| — | `GET /users` | 使用者列表（前端切換目前使用者用） |
| B1 | `GET /stations` | 車站列表，由北往南 |
| B2 | `GET /schedules` | 依日期、起迄站（可選出發時間範圍）查車次，含區間剩餘座位數，依出發時間、車次排序 |
| B3 | `GET /seats` | 整段區間都未被有效車票占用的座位，依車廂、排、字母排序 |
| B4 / A1～A4 | `POST /bookings` | 建立訂單並自動配位；1～5 張、window / aisle 偏好、adjacent 連號 |
| B5 | `GET /bookings` | 查使用者全部訂單（含已取消），或指定一筆 |
| B6 | `POST /bookings/{booking_id}/cancel` | 核對使用者後取消整筆訂單，座位立即可再售 |

所有錯誤都回傳同一格式：`{"error": {"code": "NO_SEAT", "message": "..."}}`

| 狀態碼 | `error.code` | 何時發生 |
| --- | --- | --- |
| 400 | `INVALID_JSON` | 請求內容不是合法 JSON |
| 422 | `INVALID_PARAMETER` | 缺必要參數、格式錯誤（日期 / 時間）、車站不存在、起迄站相同、未停靠或方向不對、使用者不存在、`seat_count` 不在 1～5、`preference` 不合法、`preference` 搭配多張、`adjacent` 搭配 1 張 |
| 404 | `NOT_FOUND` | 車次不存在或指定日期不行駛（含營運期間外）；取消時找不到屬於該使用者的訂單 |
| 409 | `NO_SEAT` | 可用座位總數不足張數 |
| 409 | `NO_PREFERENCE` | 總數足夠，但沒有符合偏好的座位 |
| 409 | `NO_ADJACENT_SEATS` | 總數足夠，但找不到符合張數的連號座位 |
| 409 | `ALREADY_CANCELLED` | 重複取消同一筆訂單 |

---

## 5. 相對於助教範本改了哪些東西

助教範本（git 第一個 commit）提供 Flask 後端骨架（只有 `GET /users`）、只有 `users` 表的 `schema.sql`、未串接 API 的前端，以及必須有 `.env` 才能啟動的 `docker-compose.yml`。以下是我們的修改：

### 後端

| 檔案 / 資料夾 | 修改內容 | 原因 |
| --- | --- | --- |
| `backend/pyproject.toml`、`uv.lock` | Flask、flask-cors → **FastAPI + uvicorn** | 規格允許 FastAPI；路由宣告清楚、內建 `/docs` 互動文件方便測試與 Demo |
| `app/__init__.py`、`run.py` | 改成 FastAPI 的 `create_app()`，以 uvicorn 啟動 | 配合框架更換 |
| `app/api/*.py`（新增 stations、schedules、seats、bookings、json_body） | 每個功能一個路由檔；`json_body.py` 自行解析 JSON | 自行解析才能把壞掉的 JSON 回成規格要求的 `400 INVALID_JSON`，而不是框架預設格式 |
| `app/core/errors.py`（新增） | `ApiError` 與全域錯誤處理器 | 所有錯誤（含 404 路徑、405、500）都輸出 `{"error": {...}}` 統一格式 |
| `app/core/validators.py`（新增） | 日期 `YYYY-MM-DD`、時間 `HH:MM`、必填字串的檢查 | 嚴格依規格回 422，例如 `2026-02-30`、`6:00` 都會被擋下 |
| `app/core/config.py` | 新增營運期間、單筆最多張數；本機預設 DB 埠改為 15432 | 集中設定，避免散落在程式各處 |
| `app/services/*.py`（新增） | 車次查詢、座位查詢、訂票交易、取消、配位演算法 | 商業邏輯與 SQL 分開，好讀好改 |
| `app/repositories/*.py`（新增） | 所有手寫 SQL（參數化） | 資料存取集中一處，問答時容易指出 SQL 在哪 |
| `app/responses/*.py`（新增） | 各 API 回應的 dataclass | 欄位名稱與規格完全一致 |
| `db_init.py` | 從「只匯入 users」擴充為：匯入 users、stations；把 timetable 拆成 `trains`、`train_days`、`train_stops`；依車廂數產生 `seats`；整個過程包在一個交易 | 規格要求啟動時自動匯入所有 CSV，且不可寫死資料 |
| `Dockerfile` | 移除 Flask 相關註解，預設指令改為啟動 uvicorn | 與實際架構一致 |

### 資料庫

| 檔案 | 修改內容 |
| --- | --- |
| `schema/schema.sql` | 保留範本的 `users` 表，新增 `stations`、`trains`、`train_days`、`train_stops`、`seats`、`bookings`、`tickets` 共 7 張表、各種約束、4 個索引與訂單編號 sequence（設計理由見第 6 節） |

### 前端

| 檔案 | 修改內容 |
| --- | --- |
| `frontend/js/main.js` | 補完所有 TODO：串接 `/stations`、`/schedules`、`/seats`、`/bookings`（建立、查詢）、`/cancel`；顯示後端錯誤碼；1 張時才能選偏好、2 張以上才能勾連號 |
| `frontend/booking.html` | 偏好欄位由自由輸入改為下拉選單；新增「查詢可用座位」區塊 |
| `frontend/index.html` 等 | 更新註解中的 TODO 說明 |
| `frontend/nginx.conf` | 新增 `/stations`、`/schedules`、`/seats`、`/bookings`、`/bookings/...` 的反向代理（範本只代理 `/users`） |

### 部署與其他

| 檔案 | 修改內容 | 原因 |
| --- | --- | --- |
| `docker-compose.yml` | 所有變數改成 `${變數:-預設值}`，移除 `env_file` | 範本沒有 `.env` 就無法啟動，但繳交的 ZIP 不會含 `.env`；助教評測時必須「一個指令就能啟動」 |
| `docker-compose.yml` | DB 對外埠由 `5432` 改為 `127.0.0.1:15432` | 評測電腦若已裝 PostgreSQL，5432 會被占用而**啟動失敗**；15432 幾乎不會衝突，且只對本機開放 |
| `.env.example` | 對應更新 `DB_PORT=15432` | 本機開發時與 compose 一致 |
| `tests/api_test.py`（新增） | 96 項 API 測試，含並行測試 | 自我驗證 B1～B6、A1～A4 與所有錯誤碼 |
| `scripts/make_submission.py`（新增） | 產生 `DB_Final_Group組號.zip` | 自動排除 `.venv`（會被扣 10 分）、保留空的 `data/`；不必先 commit |
| `docs/解題說明與操作流程.md`（新增） | 完整解題說明 | 期中報告素材、問答與現場改 code 準備 |

---

## 6. 為什麼這樣設計

### 6-1. 資料表設計與正規化

| 資料表 | 主鍵 | 代表什麼 | 來源 |
| --- | --- | --- | --- |
| `users` | `user_id` | 使用者 | `users.csv` |
| `stations` | `station_id` | 車站，`seq` 為由北往南的順序（UNIQUE） | `stations.csv` |
| `trains` | `train_no` | 車次：方向 `S`/`N`、車廂數 | `timetable.csv` |
| `train_days` | `(train_no, weekday)` | 車次的行駛日，一個星期幾一列 | `timetable.csv` 的 `days` |
| `train_stops` | `(train_no, station_id)` | 停靠站、**停靠序號** `stop_seq`、時刻 | `timetable.csv` 的車站欄位 |
| `seats` | `(train_no, car_no, row_no, seat_letter)` | 每個車次的每個座位 | 依車廂數產生（每節 4 排 × A～E） |
| `bookings` | `booking_id` | 訂單：使用者、車次、日期、起迄站、張數、偏好、狀態 | API 寫入 |
| `tickets` | `(booking_id, car_no, row_no, seat_letter)` | 車票：一張票一個座位 | API 寫入 |

**為什麼這樣拆？**

- `timetable.csv` 一列一個車次、每個車站一欄，`days` 欄位如 `12345` 一格放多個值，違反 1NF。拆成 `train_days`（一個行駛日一列）與 `train_stops`（一個停靠站一列）後符合 1NF；`direction`、`cars` 只依賴 `train_no`，放 `trains` 表，消除部分相依，達到 2NF / 3NF。
- **停靠序號 `stop_seq`**（依行駛方向從 1 起算，北上車次從左營算 1）是整個系統的關鍵：南下、北上都能用同一個「起站序號 < 迄站序號」來判斷方向與區間，不必為兩個方向寫兩套邏輯。
- 訂單（`bookings`）與車票（`tickets`）分開：一筆訂單 1～5 張票，訂單層級的資訊（使用者、區間、狀態）只存一次；取消時只改訂單的 `status`，**車票列保留**供歷史查詢。
- `bookings` 不存起迄站的序號與時刻，因為可由 `train_stops` 查到，避免重複資料不一致。

**刻意保留的反正規化：`tickets.train_no`**

`train_no` 可以從 `bookings` 查到，但我們在 `tickets` 多存一份，目的是讓資料庫本身用外鍵保證正確：

- `FOREIGN KEY (train_no, car_no, row_no, seat_letter) REFERENCES seats` → 座位一定真的存在於該車次（例如 1 節車廂的車次不可能出現 2 號車廂的票）
- `FOREIGN KEY (booking_id, train_no) REFERENCES bookings (booking_id, train_no)` → 票的車次一定與訂單一致

**約束如何保護資料（不只靠程式）**

| 約束 | 擋掉什麼 |
| --- | --- |
| `CHECK (direction IN ('S','N'))`、`CHECK (weekday BETWEEN 1 AND 7)`、`CHECK (row_no BETWEEN 1 AND 4)`、`CHECK (seat_letter IN ('A'..'E'))` | 不合法的值 |
| `UNIQUE (train_no, stop_seq)` | 同一車次兩站序號相同 |
| `CHECK (from_station_id <> to_station_id)` | 起迄站相同 |
| `FOREIGN KEY (train_no, from_station_id) REFERENCES train_stops` | 訂了車次沒停的站 |
| `CHECK (seat_count BETWEEN 1 AND 5)`、`CHECK (preference IS NULL OR seat_count = 1)`、`CHECK (adjacent = FALSE OR seat_count >= 2)` | 不合法的張數 / 偏好組合 |
| `CHECK (travel_date BETWEEN '2026-12-01' AND '2027-01-31')` | 營運期間外的訂單（營運期間由規格附錄 A 定義，不是測試資料） |
| `CHECK ((status = 'cancelled') = (cancelled_at IS NOT NULL))` | 狀態與取消時間不一致 |

### 6-2. 座位分段販售：區間重疊判斷

把乘車區間用停靠序號表示成半開區間 `[起站序號, 迄站序號)`。兩段區間**重疊**的條件是：

```text
已售起站序號 < 我的迄站序號  AND  已售迄站序號 > 我的起站序號
```

以南下、同一座位已售臺北(1)→臺中(5) 為例：

| 想買的區間 | 判斷 | 結果 |
| --- | --- | --- |
| 板橋(2)→新竹(4) | 1 < 4 且 5 > 2 | 重疊，不可售 |
| 新竹(4)→左營(8) | 1 < 8 且 5 > 4 | 重疊，不可售 |
| 臺中(5)→左營(8) | 1 < 8 但 5 > 5 不成立 | 相接，可售 |

SQL 在 `backend/app/repositories/seat_repository.py` 的 `list_available()`：用 `NOT EXISTS` 子查詢找「同座位、同日期、`status = 'confirmed'`、區間重疊」的車票，沒有就代表可用。`GET /schedules` 的剩餘座位、`GET /seats`、`POST /bookings` 的配位**都共用這一支查詢**，保證三者結果一致。取消的訂單 `status` 變成 `cancelled`，自然不會被算進去，所以取消後座位**立即**可再售。

### 6-3. 交易與並行控制：防超賣

訂票流程（`backend/app/services/booking_service.py` 的 `create_booking()`）：

```text
（交易外）驗證 JSON、使用者、車站、車次、停靠順序    ← 不需要鎖，讓交易越短越好
BEGIN
  SELECT ... FROM trains WHERE train_no = ? FOR UPDATE   ← ① 鎖住車次
  查詢這個區間的可用座位                                  ← ② 拿到鎖之後才查
  依張數 / 偏好 / 連號配位，配不到就丟 409               ← ③
  INSERT bookings；INSERT 每一張 tickets                 ← ④
COMMIT（失敗則 ROLLBACK）                                 ← ⑤ 同時釋放鎖
```

**為什麼不會超賣？** 同一車次的訂票交易在 ① 排隊。PostgreSQL 預設隔離層級是 READ COMMITTED，每條 SQL 都看得到「它開始前已 COMMIT 的資料」；後到的交易是在前一筆 COMMIT、放鎖**之後**才執行 ② 查空位，所以一定看得到剛被訂走的座位。

**為什麼鎖「車次」而不是鎖「座位」？** 要保護的是「空位的集合」，而還沒被訂走的座位沒有車票列可以鎖；同一座位又可以在不同區間賣給不同人，判斷時必須看所有相關車票。鎖車次這一列最簡單、最容易證明正確，而且不同車次之間完全不互相影響。代價是同車次不同日期也會排隊，但每筆交易只有幾毫秒。

**為什麼不用 SERIALIZABLE？** 它也能防超賣，但衝突時會讓交易失敗，程式要自己重試；`FOR UPDATE` 是讓交易排隊等待，不需重試，行為好預測。

**多張票原子性（A1）與失敗不留占位（A2）**：訂單與所有車票在同一個交易寫入，任何一步失敗都 `ROLLBACK`，不會留下半筆訂單或占位。

**取消**：`SELECT ... FROM bookings WHERE booking_id = ? AND user_id = ? FOR UPDATE` 鎖住該筆訂單，兩個取消請求同時進來時，第二個會等第一個 COMMIT 後看到 `cancelled`，回傳 `409 ALREADY_CANCELLED`。

**會不會死結？** 訂票交易只主動鎖一列車次、取消交易只鎖一列訂單，兩者不會互相等待，不會形成循環等待。

**訂單編號**：`booking_no_seq` sequence 產生 `B0001`、`B0002`…，並行時資料庫保證不重複；而且是配位成功後才取號，`NO_SEAT` 等失敗不會用掉號碼。

### 6-4. 配位規則（`backend/app/services/seat_allocator.py`）

依規格順序判斷：

1. 可用座位總數 < 張數 → `409 NO_SEAT`
2. 有 `preference`：window = A、E；aisle = C、D。有符合的空位就配第一個，沒有 → `409 NO_PREFERENCE`
3. 有 `adjacent: true`：把空位依（車廂, 排）分組，每排用**滑動視窗**檢查 `ABCDE` 中連續 N 個字母是否都空著（走道不算間隔，C、D 相鄰）。要 3 張就檢查 ABC、BCD、CDE。找不到 → `409 NO_ADJACENT_SEATS`
4. 都沒指定：取前 N 個空位（依車廂、排、字母排序）

配位邏輯是純 Python 函式、不碰資料庫，方便單獨閱讀與修改（現場改 code 常考加新的偏好）。

`preference_met` / `adjacent_met`：未指定為 `null`；指定時一定是 `true`，因為達不到就直接回 409，訂單根本不會建立。

### 6-5. 驗證順序

`backend/app/services/trip_checker.py` 依規格狀態碼的語意固定檢查順序：

1. 參數格式（缺欄位、日期 / 時間格式、張數、偏好組合）→ 422
2. 使用者存在 → 422
3. 起迄站存在且不同 → 422
4. 車次存在且在該日期行駛（含營運期間）→ 404
5. 車次有停靠起迄站，且起站序號 < 迄站序號 → 422
6. 座位條件 → 409

例外：`GET /schedules` 的日期若在營運期間外，依規格回傳空列表 `[]`，不是錯誤。

### 6-6. 索引

除了主鍵與 UNIQUE 自動建立的索引外：

| 索引 | 用途 |
| --- | --- |
| `train_stops (station_id)` | 查車次時找「停靠某站的車次」；主鍵以 `train_no` 開頭，只用站查時用不到 |
| `bookings (user_id)` | `GET /bookings?user_id=` |
| `bookings (train_no, travel_date) WHERE status = 'confirmed'` | 判斷座位占用時只看有效訂單；**部分索引**不含已取消訂單，更小更快 |
| `tickets (train_no, car_no, row_no, seat_letter)` | 用座位找車票；主鍵以 `booking_id` 開頭，用座位查時用不到 |

### 6-7. CSV 匯入與「不寫死資料」

規格說明助教會換上不同的車站、車次、使用者。因此：

- 車站欄位從 `timetable.csv` 的**標題列**動態讀取，不寫死站名或站數
- 停靠序號由 `stations.seq` 與 `direction` 計算：南下依 seq 由小到大，北上由大到小
- 座位依每個車次的 `cars` 產生
- 支援 UTF-8 BOM（Excel 存檔）、CRLF 換行、空白列、前後空白、`9:05` 這種單位數小時
- 整個初始化包在**一個交易**中，任何一步失敗就 ROLLBACK，不會留下「表建好但資料只匯入一半」的狀態
- 以 `users` 表是否存在判斷是否已初始化：重啟不會重複匯入（訂單保留），`down -v` 後會重新匯入

### 6-8. 分層架構

```text
api（路由） → services（驗證、交易、配位） → repositories（手寫 SQL） → PostgreSQL
```

- 路由層的參數都宣告成「選填字串」，由 service 自己驗證，錯誤才會是規格的 `{"error": {...}}` 格式，而不是 FastAPI 預設的驗證錯誤格式
- 每個 repository 接收同一個 `conn`，讓多個 repository 的 SQL 能在**同一個交易**裡執行

---

## 7. 驗證方式與結果

以下驗證都在本機實際執行過：

| 驗證項目 | 方式 | 結果 |
| --- | --- | --- |
| 自動測試 | `docker compose down -v` → `up --build` → `python3 tests/api_test.py` | 96 通過，0 失敗 |
| 助教評測流程模擬 | 用 `scripts/make_submission.py` 產生 ZIP → 解壓到新資料夾 → 放入 CSV → `docker compose up --build` → 跑測試 | 不需任何手動步驟即可啟動，96 通過 |
| 換成不同的 CSV | 4 個中文名稱車站、UTF-8 BOM + CRLF、3 節車廂、`9:05` 時間格式、不同使用者 | 正確匯入；查詢、北上 / 南下、5 張連號訂票皆正確 |
| 高強度並行 | 150 個請求同時送出（混合 1～5 張、不同區間、部分要求連號），再用 SQL 檢查 | 0 組重疊占位、0 筆張數與車票數不符、無 500 錯誤 |
| 重啟保留資料 | 訂票後 `docker compose down` → `up` | 訂單數量不變，db-init 顯示 `already initialized, skip` |
| 規格邊界 | 400 / 422 / 404 / 409 / 405 各種輸入逐一以 curl 測試 | 狀態碼與 `error.code` 皆符合規格 |
| 程式風格 | `ruff check`、`ruff format --check` | 全部通過 |

---

## 8. 繳交方式

在專案根目錄執行（把 `07` 換成你們的組號）：

```bash
python3 scripts/make_submission.py 07
```

會產生 `DB_Final_Group07.zip`，並自動：

- 排除 `.venv/`、`__pycache__/`、`.ruff_cache/`、`.env`、`.git/`、`node_modules/`、`TA_requirements/`、`.DS_Store` 等（含虛擬環境會被扣 10 分）
- 保留 `data/` 資料夾但裡面**沒有檔案**（規格要求）
- 檢查 `README.md`、`schema/schema.sql`、`docker-compose.yml` 都在

繳交前建議再跑一次第 7 節的「助教評測流程模擬」：解壓 ZIP、放入 CSV、`docker compose up --build`、跑測試。

---

## 9. 技術說明與引用

| 項目 | 使用 |
| --- | --- |
| 後端語言 | Python 3.12 |
| 後端框架 | FastAPI（以 uvicorn 執行） |
| 資料庫 | PostgreSQL 17（預設隔離層級 READ COMMITTED） |
| 資料庫驅動 | psycopg 3（全部手寫 SQL、參數化查詢，未使用 ORM） |
| 交易 | 程式明確執行 `BEGIN` / `COMMIT` / `ROLLBACK` |
| 並行控制 | `SELECT ... FOR UPDATE` 鎖定車次列（訂票）與訂單列（取消） |
| 前端 | 助教範本 HTML / CSS / JavaScript，經 Nginx 反向代理 API |
| 套件管理 | uv（`uv.lock` 鎖定版本，Docker 建置時以 `--frozen` 安裝） |

本專案除助教提供的範本外，未引用外部程式碼。

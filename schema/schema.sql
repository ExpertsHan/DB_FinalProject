-- =====================================================================
-- Mini THSR 高鐵訂票系統：資料表定義（DDL）
--
-- 建立順序：被參照的表要先建立（例如先有 trains，才能有 train_stops）。
-- 資料表一覽：
--   users        使用者
--   stations     車站
--   trains       車次（列車號、方向、車廂數）
--   train_days   車次的行駛日（一個車次可以有多個行駛日）
--   train_stops  車次的停靠站與時刻（一個車次停很多站）
--   seats        每個車次的座位（依車廂數自動產生）
--   bookings     訂單（一位使用者的一次訂票）
--   tickets      車票（一張車票 = 訂單中的一個座位）
-- =====================================================================


-- ---------------------------------------------------------------------
-- 使用者（由 data/users.csv 匯入）
-- ---------------------------------------------------------------------
CREATE TABLE users (
    user_id VARCHAR(20) PRIMARY KEY,
    name    VARCHAR(50) NOT NULL CHECK (btrim(name) <> ''),
    phone   VARCHAR(20)
);


-- ---------------------------------------------------------------------
-- 車站（由 data/stations.csv 匯入）
-- seq：由北往南的順序，1 是最北邊的站；不可重複。
-- ---------------------------------------------------------------------
CREATE TABLE stations (
    station_id VARCHAR(10) PRIMARY KEY,
    name       VARCHAR(50) NOT NULL CHECK (btrim(name) <> ''),
    seq        INTEGER     NOT NULL UNIQUE CHECK (seq > 0)
);


-- ---------------------------------------------------------------------
-- 車次（由 data/timetable.csv 拆出來）
-- direction：S = 南下，N = 北上
-- cars：車廂節數，每節車廂 20 個座位
-- ---------------------------------------------------------------------
CREATE TABLE trains (
    train_no  VARCHAR(10) PRIMARY KEY,
    direction CHAR(1)     NOT NULL CHECK (direction IN ('S', 'N')),
    cars      INTEGER     NOT NULL CHECK (cars >= 1)
);


-- ---------------------------------------------------------------------
-- 車次行駛日（timetable.csv 的 days 欄位，例如 "12345" 拆成 5 列）
-- weekday：1 = 週一 ... 7 = 週日
-- 拆成獨立表格是為了符合第一正規化（1NF）：一個欄位只放一個值。
-- ---------------------------------------------------------------------
CREATE TABLE train_days (
    train_no VARCHAR(10) NOT NULL REFERENCES trains (train_no),
    weekday  SMALLINT    NOT NULL CHECK (weekday BETWEEN 1 AND 7),
    PRIMARY KEY (train_no, weekday)
);


-- ---------------------------------------------------------------------
-- 車次停靠站（timetable.csv 每個車站欄位有時間的，就是一個停靠站）
-- stop_seq：依行駛方向的停靠順序，從 1 開始（北上車次從左營算 1）
-- stop_time：該站發車時刻；終點站則是抵達時刻
-- ---------------------------------------------------------------------
CREATE TABLE train_stops (
    train_no   VARCHAR(10) NOT NULL REFERENCES trains (train_no),
    station_id VARCHAR(10) NOT NULL REFERENCES stations (station_id),
    stop_seq   INTEGER     NOT NULL CHECK (stop_seq > 0),
    stop_time  TIME        NOT NULL,
    PRIMARY KEY (train_no, station_id),
    -- 同一車次不能有兩個站的停靠序號相同
    UNIQUE (train_no, stop_seq)
);

-- 查車次時會用「哪些車次停靠某站」來找，所以替 station_id 建索引
CREATE INDEX idx_train_stops_station ON train_stops (station_id);


-- ---------------------------------------------------------------------
-- 座位（匯入時依每個車次的車廂數自動產生，不從 CSV 讀）
-- 每節車廂 4 排，每排 A B C | 走道 | D E，共 20 席
-- 座位編號格式為「車廂-排座位」，例如 3-4A，由程式組合，不另外存。
-- ---------------------------------------------------------------------
CREATE TABLE seats (
    train_no    VARCHAR(10) NOT NULL REFERENCES trains (train_no),
    car_no      INTEGER     NOT NULL CHECK (car_no >= 1),
    row_no      INTEGER     NOT NULL CHECK (row_no BETWEEN 1 AND 4),
    seat_letter CHAR(1)     NOT NULL CHECK (seat_letter IN ('A', 'B', 'C', 'D', 'E')),
    PRIMARY KEY (train_no, car_no, row_no, seat_letter)
);


-- ---------------------------------------------------------------------
-- 訂單
-- 一筆訂單 = 一位使用者在某車次、某日期、某區間買 1~5 張票
-- 乘車區間的停靠序號可以由 train_stops 查到，所以這裡不重複存。
-- ---------------------------------------------------------------------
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

    -- 起迄站不能相同
    CHECK (from_station_id <> to_station_id),
    -- 座位偏好只能用在 1 張票；連號只能用在 2 張以上
    CHECK (preference IS NULL OR seat_count = 1),
    CHECK (adjacent = FALSE OR seat_count >= 2),
    -- 狀態是 cancelled 時一定要有取消時間；confirmed 時一定沒有
    CHECK ((status = 'cancelled') = (cancelled_at IS NOT NULL)),

    -- 起站、迄站都必須是「這個車次有停靠的站」
    FOREIGN KEY (train_no, from_station_id) REFERENCES train_stops (train_no, station_id),
    FOREIGN KEY (train_no, to_station_id)   REFERENCES train_stops (train_no, station_id),

    -- 讓 tickets 可以用 (booking_id, train_no) 參照回來（見 tickets 表的說明）
    UNIQUE (booking_id, train_no)
);

-- 依使用者查訂單（GET /bookings?user_id=...）
CREATE INDEX idx_bookings_user ON bookings (user_id);

-- 找「某車次某天仍有效的訂單」是訂票時最常做的查詢，
-- 只對 status = 'confirmed' 的列建索引（部分索引），已取消的訂單不會用到
CREATE INDEX idx_bookings_active_trip ON bookings (train_no, travel_date)
    WHERE status = 'confirmed';


-- ---------------------------------------------------------------------
-- 車票（一張車票對應一個座位）
-- 這裡刻意多存一份 train_no（反正規化），目的是：
--   1. 用外鍵 (train_no, car_no, row_no, seat_letter) 保證座位真的存在於該車次
--   2. 用外鍵 (booking_id, train_no) 保證這個 train_no 與訂單的車次一致
-- 這樣資料庫本身就能擋掉「把 A 車次的座位配到 B 車次訂單」的錯誤。
-- ---------------------------------------------------------------------
CREATE TABLE tickets (
    booking_id  VARCHAR(20) NOT NULL,
    train_no    VARCHAR(10) NOT NULL,
    car_no      INTEGER     NOT NULL,
    row_no      INTEGER     NOT NULL,
    seat_letter CHAR(1)     NOT NULL,
    -- 同一筆訂單裡，同一個座位不會出現兩次
    PRIMARY KEY (booking_id, car_no, row_no, seat_letter),
    FOREIGN KEY (booking_id, train_no) REFERENCES bookings (booking_id, train_no),
    FOREIGN KEY (train_no, car_no, row_no, seat_letter)
        REFERENCES seats (train_no, car_no, row_no, seat_letter)
);

-- 判斷「某個座位有沒有被占用」時，是用座位去找車票，所以替座位欄位建索引
CREATE INDEX idx_tickets_seat ON tickets (train_no, car_no, row_no, seat_letter);


-- ---------------------------------------------------------------------
-- 訂單編號產生器：B0001、B0002 ...（數字由這個 sequence 產生）
-- sequence 在並行時也保證不會發出重複的號碼。
-- ---------------------------------------------------------------------
CREATE SEQUENCE booking_no_seq START 1;

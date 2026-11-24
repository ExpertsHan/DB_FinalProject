"""Mini THSR API 自動測試（只用 Python 內建模組，不需要安裝任何套件）。

使用方式（請先重置資料庫，讓測試從乾淨的狀態開始）：
    docker compose down -v
    docker compose up --build -d
    python3 tests/api_test.py                # 預設測 http://localhost:8000
    python3 tests/api_test.py http://localhost:8080   # 也可以經過前端的 Nginx 測

測試使用課程提供的公開 CSV（data/ 裡的範例資料）。
"""

import json
import sys
import threading
import urllib.error
import urllib.parse
import urllib.request
from datetime import date, timedelta

BASE_URL = sys.argv[1].rstrip("/") if len(sys.argv) > 1 else "http://localhost:8000"

passed = 0
failed = 0


# ---------------------------------------------------------------------
# 小工具
# ---------------------------------------------------------------------
def call(method, path, params=None, body=None, raw_body=None):
    """送出 HTTP 請求，回傳 (狀態碼, JSON 內容)。"""
    url = BASE_URL + path
    if params:
        url += "?" + urllib.parse.urlencode(params)
    data = None
    if raw_body is not None:
        data = raw_body.encode()
    elif body is not None:
        data = json.dumps(body).encode()
    request = urllib.request.Request(url, data=data, method=method)
    request.add_header("Content-Type", "application/json")
    try:
        with urllib.request.urlopen(request, timeout=30) as response:
            status, text = response.status, response.read()
    except urllib.error.HTTPError as error:
        status, text = error.code, error.read()
    try:
        return status, json.loads(text)
    except ValueError:
        return status, None  # 回應不是 JSON（例如 Nginx 自己的錯誤頁）


def check(name, condition, detail=""):
    global passed, failed
    if condition:
        passed += 1
        print(f"  [PASS] {name}")
    else:
        failed += 1
        print(f"  [FAIL] {name}  {detail}")


def error_code(result):
    status, data = result
    if isinstance(data, dict) and "error" in data:
        return status, data["error"].get("code")
    return status, None


def weekdays_in_december(weekday):
    """2026 年 12 月中，所有星期 weekday（1=週一 … 7=週日）的日期字串。"""
    day = date(2026, 12, 1)
    result = []
    while day.month == 12:
        if day.isoweekday() == weekday:
            result.append(day.isoformat())
        day += timedelta(days=1)
    return result


def book(user, train, day, start, end, count=1, preference=None, adjacent=None):
    body = {
        "user_id": user,
        "train_no": train,
        "date": day,
        "from_station_id": start,
        "to_station_id": end,
        "seat_count": count,
        "preference": preference,
    }
    if adjacent is not None:
        body["adjacent"] = adjacent
    return call("POST", "/bookings", body=body)


def cancel(booking_id, user):
    return call("POST", f"/bookings/{booking_id}/cancel", body={"user_id": user})


def seat_count(train, day, start, end):
    status, data = call(
        "GET",
        "/seats",
        {"train_no": train, "date": day, "from_station_id": start, "to_station_id": end},
    )
    return data["available_seat_count"] if status == 200 else None


# 每個情境用不同的日期，互不干擾（0603 只在平日行駛、只有 1 節車廂 = 20 席）
MONDAYS = weekdays_in_december(1)  # 12/7, 12/14, 12/21, 12/28
TUESDAYS = weekdays_in_december(2)
WEDNESDAYS = weekdays_in_december(3)
SATURDAY = weekdays_in_december(6)[0]


# ---------------------------------------------------------------------
def test_b1_stations():
    print("B1 車站列表")
    status, data = call("GET", "/stations")
    check("回傳 200", status == 200)
    check("由北往南排列", [s["station_id"] for s in data][:2] == ["TPE", "BAQ"])
    check("欄位為 station_id、name", set(data[0]) == {"station_id", "name"})
    status, data = call("GET", "/users")
    check("GET /users 回傳使用者", status == 200 and data[0]["user_id"] == "U001")


def test_b2_schedules():
    print("B2 車次查詢")
    day = MONDAYS[0]
    params = {"date": day, "from_station_id": "TPE", "to_station_id": "TXG"}
    status, data = call("GET", "/schedules", params)
    check("回傳 200", status == 200)
    times = [s["departure_time"] for s in data]
    check("依出發時間排序", times == sorted(times))
    check("只有南下車次", all(int(s["train_no"]) % 2 == 1 for s in data))
    first = data[0]
    check(
        "0601 臺北 06:30 → 臺中 07:30、剩 40 席",
        first["train_no"] == "0601"
        and first["departure_time"] == "06:30"
        and first["arrival_time"] == "07:30"
        and first["remain_seats"] == 40
        and first["date"] == day,
        str(first),
    )

    status, data = call(
        "GET",
        "/schedules",
        {**params, "departure_time_from": "06:30", "departure_time_to": "07:00"},
    )
    check(
        "時間範圍包含端點（06:30~07:00 → 0601、0603）",
        [s["train_no"] for s in data] == ["0601", "0603"],
        str(data),
    )

    status, data = call(
        "GET", "/schedules", {**params, "departure_time_from": "21:30"}
    )
    check("只給最早時間也可以（21:30 之後沒車）", status == 200 and data == [])

    # 北上：板橋 → 臺北
    status, data = call(
        "GET",
        "/schedules",
        {"date": day, "from_station_id": "BAQ", "to_station_id": "TPE"},
    )
    check(
        "北上車次（板橋→臺北）只有偶數車次",
        status == 200 and data and all(int(s["train_no"]) % 2 == 0 for s in data),
    )

    # 未停靠：0603 不停板橋，所以 臺北→板橋 不會出現 0603
    status, data = call(
        "GET",
        "/schedules",
        {"date": day, "from_station_id": "TPE", "to_station_id": "BAQ"},
    )
    check("不停靠的車次不出現", "0603" not in [s["train_no"] for s in data])

    # 行駛日：0611 只在週六日行駛，0603 只在平日
    status, data = call(
        "GET",
        "/schedules",
        {"date": SATURDAY, "from_station_id": "TPE", "to_station_id": "TXG"},
    )
    numbers = [s["train_no"] for s in data]
    check("週六有 0611、沒有 0603", "0611" in numbers and "0603" not in numbers)

    status, data = call(
        "GET",
        "/schedules",
        {"date": "2027-02-01", "from_station_id": "TPE", "to_station_id": "TXG"},
    )
    check("營運期間外 → 200 空列表", status == 200 and data == [])

    bad_cases = [
        ("日期格式錯誤", {**params, "date": "2026/12/07"}),
        ("不存在的日期", {**params, "date": "2026-02-30"}),
        ("缺少日期", {"from_station_id": "TPE", "to_station_id": "TXG"}),
        ("車站不存在", {**params, "from_station_id": "XXX"}),
        ("起迄站相同", {**params, "to_station_id": "TPE"}),
        ("時間格式錯誤", {**params, "departure_time_from": "6點"}),
        ("時間不存在", {**params, "departure_time_to": "25:00"}),
    ]
    for name, bad_params in bad_cases:
        result = error_code(call("GET", "/schedules", bad_params))
        check(f"{name} → 422", result == (422, "INVALID_PARAMETER"), str(result))


def test_b3_seats():
    print("B3 座位可用性")
    day = MONDAYS[0]
    params = {
        "train_no": "0601",
        "date": day,
        "from_station_id": "TPE",
        "to_station_id": "TXG",
    }
    status, data = call("GET", "/seats", params)
    check("0601 有 2 節車廂 = 40 席", status == 200 and data["available_seat_count"] == 40)
    check(
        "座位格式與排序",
        data["seats"][0]
        == {"seat_id": "1-1A", "car_no": 1, "row_no": 1, "seat_letter": "A"}
        and data["seats"][-1]["seat_id"] == "2-4E",
    )

    cases = [
        ("車次不存在 → 404", {**params, "train_no": "9999"}, (404, "NOT_FOUND")),
        (
            "車次當天不行駛 → 404",
            {**params, "train_no": "0603", "date": SATURDAY},
            (404, "NOT_FOUND"),
        ),
        (
            "營運期間外 → 404",
            {**params, "date": "2027-03-01"},
            (404, "NOT_FOUND"),
        ),
        (
            "未停靠的站 → 422",
            {**params, "train_no": "0603", "from_station_id": "BAQ"},
            (422, "INVALID_PARAMETER"),
        ),
        (
            "方向相反 → 422",
            {**params, "from_station_id": "TXG", "to_station_id": "TPE"},
            (422, "INVALID_PARAMETER"),
        ),
        (
            "車站不存在 → 422",
            {**params, "to_station_id": "NOPE"},
            (422, "INVALID_PARAMETER"),
        ),
        ("缺少車次 → 422", {**params, "train_no": ""}, (422, "INVALID_PARAMETER")),
    ]
    for name, bad_params, expected in cases:
        result = error_code(call("GET", "/seats", bad_params))
        check(name, result == expected, str(result))


def test_b4_b6_segments_and_cancel():
    print("B4 建立訂位 / 座位分段販售 / B6 取消")
    day = MONDAYS[1]
    # 把 0603（20 席）的 臺北→臺中 全部訂完：4 筆 × 5 張
    ids = []
    for _ in range(4):
        status, data = book("U001", "0603", day, "TPE", "TXG", count=5)
        ids.append(data.get("booking_id"))
    check("臺北→臺中 訂滿 20 席", seat_count("0603", day, "TPE", "TXG") == 0)

    status, data = call(
        "GET", "/schedules", {"date": day, "from_station_id": "TPE", "to_station_id": "TXG"}
    )
    row = [s for s in data if s["train_no"] == "0603"]
    check("沒座位的車次仍顯示（remain_seats = 0）", row and row[0]["remain_seats"] == 0)

    check("桃園→左營 重疊 → 0 席", seat_count("0603", day, "TYN", "ZUY") == 0)
    check("臺中→左營 相接 → 20 席", seat_count("0603", day, "TXG", "ZUY") == 20)
    result = error_code(book("U002", "0603", day, "TYN", "TNN"))
    check("重疊區間訂票 → 409 NO_SEAT", result == (409, "NO_SEAT"), str(result))
    status, data = book("U002", "0603", day, "TXG", "ZUY")
    check("相接區間可以訂", status == 200 and data["seats"][0]["seat_id"] == "1-1A")

    # 取消第一筆（1-1A ~ 1-1E），臺北→臺中 立刻多出 5 席
    status, data = cancel(ids[0], "U001")
    check("取消成功、狀態變 cancelled", status == 200 and data["status"] == "cancelled")
    check("取消後保留原座位資料", len(data["seats"]) == 5)
    check("取消後座位立即可再售", seat_count("0603", day, "TPE", "TXG") == 5)
    check(
        "重複取消 → 409 ALREADY_CANCELLED",
        error_code(cancel(ids[0], "U001")) == (409, "ALREADY_CANCELLED"),
    )
    check(
        "別人的訂單不能取消 → 404",
        error_code(cancel(ids[1], "U002")) == (404, "NOT_FOUND"),
    )
    check(
        "不存在的訂單 → 404",
        error_code(cancel("B99999", "U001")) == (404, "NOT_FOUND"),
    )
    check(
        "取消時 JSON 壞掉 → 400",
        error_code(call("POST", f"/bookings/{ids[1]}/cancel", raw_body="{"))
        == (400, "INVALID_JSON"),
    )
    check(
        "取消時缺少 user_id → 422",
        error_code(call("POST", f"/bookings/{ids[1]}/cancel", body={}))
        == (422, "INVALID_PARAMETER"),
    )


def test_b4_validation():
    print("B4 建立訂位：參數檢查")
    day = MONDAYS[0]
    base = {
        "user_id": "U003",
        "train_no": "0601",
        "date": day,
        "from_station_id": "TPE",
        "to_station_id": "TXG",
        "seat_count": 1,
    }
    cases = [
        ("JSON 壞掉 → 400", None, (400, "INVALID_JSON")),
        ("JSON 不是物件 → 422", [1, 2], (422, "INVALID_PARAMETER")),
        ("缺少 train_no", {k: v for k, v in base.items() if k != "train_no"}, None),
        ("缺少 seat_count", {k: v for k, v in base.items() if k != "seat_count"}, None),
        ("使用者不存在", {**base, "user_id": "U999"}, None),
        ("起站不存在", {**base, "from_station_id": "XXX"}, None),
        ("起迄站相同", {**base, "to_station_id": "TPE"}, None),
        ("方向相反", {**base, "from_station_id": "TXG", "to_station_id": "TPE"}, None),
        ("未停靠（0603 不停板橋）", {**base, "train_no": "0603", "from_station_id": "BAQ"}, None),
        ("日期格式錯誤", {**base, "date": "12/07/2026"}, None),
        ("seat_count = 0", {**base, "seat_count": 0}, None),
        ("seat_count = 6", {**base, "seat_count": 6}, None),
        ("seat_count 是字串", {**base, "seat_count": "1"}, None),
        ("seat_count 是小數", {**base, "seat_count": 1.5}, None),
        ("seat_count 是布林", {**base, "seat_count": True}, None),
        ("preference 不合法", {**base, "preference": "WINDOW"}, None),
        ("多張票帶 preference", {**base, "seat_count": 2, "preference": "aisle"}, None),
        ("1 張票帶 adjacent=true", {**base, "adjacent": True}, None),
        ("adjacent 不是布林", {**base, "seat_count": 2, "adjacent": "yes"}, None),
        ("車次不存在 → 404", {**base, "train_no": "8888"}, (404, "NOT_FOUND")),
        ("車次當天不行駛 → 404", {**base, "train_no": "0603", "date": SATURDAY}, (404, "NOT_FOUND")),
    ]
    for name, body, expected in cases:
        expected = expected or (422, "INVALID_PARAMETER")
        if body is None:
            result = error_code(call("POST", "/bookings", raw_body="{not json"))
        else:
            result = error_code(call("POST", "/bookings", body=body))
        check(name, result == expected, str(result))

    # 合法的邊界情況
    status, _ = call("POST", "/bookings", body={**base, "adjacent": False})
    check("1 張票帶 adjacent=false 可以", status == 200)
    status, data = call("POST", "/bookings", body={**base, "seat_count": 5})
    check("一次 5 張可以", status == 200 and len(data["seats"]) == 5)
    check("未指定連號 → adjacent_met = null", data.get("adjacent_met") is None)


def test_b5_bookings():
    print("B5 訂單查詢")
    status, data = call("GET", "/bookings", {"user_id": "U001"})
    check("查詢全部訂單（含已取消）", status == 200 and any(b["status"] == "cancelled" for b in data))
    check("只回傳自己的訂單", all(b["user_id"] == "U001" for b in data))
    one = data[0]
    status, data = call("GET", "/bookings", {"user_id": "U001", "booking_id": one["booking_id"]})
    check("依訂單編號查一筆", status == 200 and len(data) == 1 and data[0] == one)
    keys = {
        "booking_id", "user_id", "train_no", "date", "from_station_id", "to_station_id",
        "departure_time", "arrival_time", "seat_count", "seats", "preference",
        "preference_met", "adjacent_met", "status",
    }
    check("訂單欄位完整", set(one) == keys, str(set(one) ^ keys))
    status, data = call("GET", "/bookings", {"user_id": "U002", "booking_id": one["booking_id"]})
    check("別人的訂單 → 200 空列表", status == 200 and data == [])
    status, data = call("GET", "/bookings", {"user_id": "U001", "booking_id": "B99999"})
    check("訂單不存在 → 200 空列表", status == 200 and data == [])
    check("缺少 user_id → 422", error_code(call("GET", "/bookings")) == (422, "INVALID_PARAMETER"))
    check(
        "使用者不存在 → 422",
        error_code(call("GET", "/bookings", {"user_id": "U999"})) == (422, "INVALID_PARAMETER"),
    )


def test_a1_atomic():
    print("A1 多張票原子性")
    day = TUESDAYS[0]
    book("U001", "0603", day, "TPE", "ZUY", count=5)
    book("U001", "0603", day, "TPE", "ZUY", count=5)
    book("U001", "0603", day, "TPE", "ZUY", count=5)
    book("U001", "0603", day, "TPE", "ZUY", count=1)  # 剩 4 席
    check("剩 4 席", seat_count("0603", day, "TPE", "ZUY") == 4)
    result = error_code(book("U002", "0603", day, "TPE", "ZUY", count=5))
    check("要 5 張只剩 4 席 → 409 NO_SEAT", result == (409, "NO_SEAT"), str(result))
    check("失敗後不留任何占位（仍剩 4 席）", seat_count("0603", day, "TPE", "ZUY") == 4)
    result = error_code(book("U002", "0603", day, "TPE", "ZUY", count=5, adjacent=True))
    check("要求連號但總數不足 → 先回 NO_SEAT", result == (409, "NO_SEAT"), str(result))
    status, data = book("U002", "0603", day, "TPE", "ZUY", count=4)
    check("剛好 4 張可以", status == 200 and data["seat_count"] == 4)


def run_parallel(requests):
    """用多個執行緒「同時」送出請求（Barrier 讓大家一起出發）。"""
    barrier = threading.Barrier(len(requests))
    results = [None] * len(requests)

    def worker(index, func):
        barrier.wait()
        results[index] = func()

    threads = [threading.Thread(target=worker, args=(i, f)) for i, f in enumerate(requests)]
    for thread in threads:
        thread.start()
    for thread in threads:
        thread.join()
    return results


def test_a2_concurrency():
    print("A2 多張票並行 / 防超賣")
    day = TUESDAYS[1]
    for _ in range(3):
        book("U001", "0603", day, "TPE", "ZUY", count=5)
    book("U001", "0603", day, "TPE", "ZUY", count=1)  # 剩 4 席
    results = run_parallel(
        [lambda: book("U002", "0603", day, "TPE", "TXG", count=3)] * 2
    )
    statuses = sorted(status for status, _ in results)
    check("兩筆各 3 張同時送出 → 恰好一筆成功", statuses == [200, 409], str(statuses))
    check("失敗者不留占位（剩 1 席）", seat_count("0603", day, "TPE", "ZUY") == 1)

    # 只剩 1 席時，20 個人同時搶
    day = TUESDAYS[2]
    for _ in range(3):
        book("U001", "0603", day, "TPE", "ZUY", count=5)
    book("U001", "0603", day, "TPE", "ZUY", count=4)  # 剩 1 席
    results = run_parallel(
        [lambda: book("U003", "0603", day, "TYN", "TXG")] * 20
    )
    successes = [data for status, data in results if status == 200]
    check("剩 1 席、20 人同時搶 → 只有 1 人成功", len(successes) == 1, str(len(successes)))
    check("座位為 0", seat_count("0603", day, "TPE", "ZUY") == 0)

    # 大量並行：40 席、50 人各訂 1 張，不能超賣，座位不能重複
    day = WEDNESDAYS[0]
    results = run_parallel([lambda: book("U004", "0601", day, "TPE", "ZUY")] * 50)
    successes = [data for status, data in results if status == 200]
    seats = [data["seats"][0]["seat_id"] for data in successes]
    check("40 席 50 人搶 → 恰好 40 人成功", len(successes) == 40, str(len(successes)))
    check("沒有重複座位", len(set(seats)) == len(seats))


def test_a3_a4_preference_and_adjacent():
    print("A3 座位偏好 / A4 連號")
    day = MONDAYS[2]
    status, data = book("U001", "0601", day, "TPE", "TXG", preference="aisle")
    check(
        "aisle → C 或 D 座",
        status == 200 and data["seats"][0]["seat_letter"] in "CD" and data["preference_met"] is True,
    )
    status, data = book("U001", "0601", day, "TPE", "TXG", preference="window")
    check("window → A 或 E 座", status == 200 and data["seats"][0]["seat_letter"] in "AE")
    status, data = book("U001", "0601", day, "TPE", "TXG", count=5, adjacent=True)
    letters = [s["seat_letter"] for s in data["seats"]]
    rows = {(s["car_no"], s["row_no"]) for s in data["seats"]}
    check(
        "5 張連號 → 同車廂同排 ABCDE",
        status == 200 and letters == list("ABCDE") and len(rows) == 1 and data["adjacent_met"] is True,
        str(data.get("seats")),
    )

    # 製造「空位夠、但沒有連號也沒有靠窗」的情況：
    # 0603（20 席）用 20 筆單張訂滿，再取消所有 B、D 座 → 只剩 8 個 B/D 座
    day = MONDAYS[3]
    bookings = [book("U005", "0603", day, "TPE", "TXG")[1] for _ in range(20)]
    for booking in bookings:
        if booking["seats"][0]["seat_letter"] in "BD":
            cancel(booking["booking_id"], "U005")
    check("剩 8 席（只有 B、D 座）", seat_count("0603", day, "TPE", "TXG") == 8)
    result = error_code(book("U001", "0603", day, "TPE", "TXG", count=2, adjacent=True))
    check("空位夠但沒有連號 → 409 NO_ADJACENT_SEATS", result == (409, "NO_ADJACENT_SEATS"), str(result))
    result = error_code(book("U001", "0603", day, "TPE", "TXG", preference="window"))
    check("沒有靠窗空位 → 409 NO_PREFERENCE", result == (409, "NO_PREFERENCE"), str(result))
    status, data = book("U001", "0603", day, "TPE", "TXG", preference="aisle")
    check("還有走道座位（D）→ 一定要配給", status == 200 and data["seats"][0]["seat_letter"] == "D")
    status, data = book("U001", "0603", day, "TPE", "TXG", count=2)
    check("未要求連號 → 任意座位都可以", status == 200 and data["adjacent_met"] is None)


def test_misc():
    print("其他")
    result = error_code(call("GET", "/no-such-path"))
    check("不存在的路徑 → 404", result[0] == 404)


if __name__ == "__main__":
    print(f"測試對象：{BASE_URL}\n")
    status, existing = call("GET", "/bookings", {"user_id": "U001"})
    if status != 200 or existing:
        print("資料庫不是乾淨的狀態（已有訂單）。請先執行：")
        print("  docker compose down -v && docker compose up --build -d")
        sys.exit(1)
    test_b1_stations()
    test_b2_schedules()
    test_b3_seats()
    test_b4_validation()
    test_b4_b6_segments_and_cancel()
    test_b5_bookings()
    test_a1_atomic()
    test_a2_concurrency()
    test_a3_a4_preference_and_adjacent()
    test_misc()
    print(f"\n結果：{passed} 通過，{failed} 失敗")
    sys.exit(1 if failed else 0)

"""配位規則（純 Python，不碰資料庫，方便單獨測試）。

輸入：目前可用的座位列表（已依 車廂、排、字母 排序）
輸出：要配給這筆訂單的座位；配不到就丟出 409 錯誤
"""

from typing import Any

from app.core.errors import ApiError

SEAT_LETTERS = "ABCDE"
# 靠窗：A、E；靠走道：C、D；B 是中間座
PREFERENCE_LETTERS = {"window": {"A", "E"}, "aisle": {"C", "D"}}


def choose_seats(
    available: list[dict[str, Any]],
    seat_count: int,
    preference: str | None,
    adjacent: bool,
) -> list[dict[str, Any]]:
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


def find_adjacent_seats(
    available: list[dict[str, Any]], seat_count: int
) -> list[dict[str, Any]] | None:
    """找同車廂、同排、字母連續的 seat_count 個座位（走道不算間隔，C、D 相鄰）。

    作法：
    1. 把空位依 (車廂, 排) 分組，例如 (1, 2) → {"A": 座位, "B": 座位, "D": 座位}
    2. 每一排用「滑動視窗」檢查 ABCDE 中連續的字母，例如要 3 張就檢查
       ABC、BCD、CDE，只要整組都是空位就成功
    """
    rows: dict[tuple[int, int], dict[str, dict[str, Any]]] = {}
    for seat in available:
        key = (seat["car_no"], seat["row_no"])
        rows.setdefault(key, {})[seat["seat_letter"]] = seat

    for key in sorted(rows):
        free = rows[key]
        for start in range(len(SEAT_LETTERS) - seat_count + 1):
            letters = SEAT_LETTERS[start : start + seat_count]
            if all(letter in free for letter in letters):
                return [free[letter] for letter in letters]
    return None

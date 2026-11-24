"""B4 建立訂位、B5 訂單查詢、B6 取消訂單，以及進階功能 A1~A4。"""

from typing import Any

from app.core import config
from app.core.database import get_connection
from app.core.errors import ApiError, invalid_parameter, not_found
from app.core.validators import parse_date, require_text
from app.repositories.booking_repository import BookingRepository
from app.repositories.seat_repository import SeatRepository
from app.repositories.train_repository import TrainRepository
from app.repositories.user_repository import UserRepository
from app.responses.booking import BookingResponse, to_booking_response
from app.services.seat_allocator import choose_seats
from app.services.trip_checker import check_trip


def check_user(conn, user_id: Any) -> str:
    """user_id 必填，而且使用者必須存在（否則 422）。"""
    user_id = require_text(user_id, "user_id")
    if not UserRepository(conn).exists(user_id):
        raise invalid_parameter(f"使用者 {user_id} 不存在")
    return user_id


def parse_booking_request(body: Any) -> dict[str, Any]:
    """檢查 POST /bookings 的 JSON 內容，只檢查「格式」，不查資料庫。"""
    if not isinstance(body, dict):
        raise invalid_parameter("請求內容必須是 JSON 物件")

    # seat_count 必須是整數（注意：Python 的 True 也算 int，所以要排除 bool）
    seat_count = body.get("seat_count")
    if not isinstance(seat_count, int) or isinstance(seat_count, bool):
        raise invalid_parameter("seat_count 為必填，且必須是整數")
    if not 1 <= seat_count <= config.MAX_SEATS_PER_BOOKING:
        raise invalid_parameter("seat_count 必須介於 1 到 5")

    # preference 只能是 "window"、"aisle" 或 null（沒給也等於 null）
    preference = body.get("preference")
    if preference is not None and preference not in ("window", "aisle"):
        raise invalid_parameter("preference 只能是 window、aisle 或 null")

    # adjacent 必須是布林值；沒給（或 null）視為 false
    adjacent = body.get("adjacent")
    if adjacent is None:
        adjacent = False
    if not isinstance(adjacent, bool):
        raise invalid_parameter("adjacent 必須是 true 或 false")

    # 不合法的組合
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
    """從資料庫讀出一筆完整訂單（含座位）。"""
    repo = BookingRepository(conn)
    row = repo.find_by_user(user_id, booking_id)[0]
    return to_booking_response(row, repo.list_seats(booking_id))


class BookingService:
    def create_booking(self, body: Any) -> BookingResponse:
        # 1. 先檢查 JSON 欄位格式（錯誤 → 422）
        request = parse_booking_request(body)

        with get_connection() as conn:
            # 2. 查資料庫的檢查：使用者（422）、車站（422）、車次（404）、停靠順序（422）
            user_id = check_user(conn, request["user_id"])
            trip = check_trip(
                conn,
                request["train_no"],
                request["travel_date"],
                request["from_station_id"],
                request["to_station_id"],
            )

            # 3. 交易開始：從這裡到 COMMIT，要嘛全部成功，要嘛全部取消
            conn.execute("BEGIN")
            try:
                # 3-1. 鎖住車次：同一車次的訂票在這裡排隊，避免超賣
                TrainRepository(conn).lock_train(trip.train_no)

                # 3-2. 拿到鎖之後才查空位，保證看到的是最新狀態
                available = SeatRepository(conn).list_available(
                    trip.train_no, trip.travel_date, trip.from_seq, trip.to_seq
                )

                # 3-3. 依需求挑座位；挑不到會丟出 409，跳到 except 做 ROLLBACK
                chosen = choose_seats(
                    available,
                    request["seat_count"],
                    request["preference"],
                    request["adjacent"],
                )

                # 3-4. 寫入訂單與每一張車票
                repo = BookingRepository(conn)
                booking_id = repo.next_booking_id()
                repo.insert_booking(
                    booking_id,
                    user_id,
                    trip.train_no,
                    trip.travel_date,
                    trip.from_station_id,
                    trip.to_station_id,
                    request["seat_count"],
                    request["preference"],
                    request["adjacent"],
                )
                for seat in chosen:
                    repo.insert_ticket(
                        booking_id,
                        trip.train_no,
                        seat["car_no"],
                        seat["row_no"],
                        seat["seat_letter"],
                    )

                # 3-5. 全部成功才提交，同時釋放車次的鎖
                conn.execute("COMMIT")
            except Exception:
                # 任何錯誤：撤銷這個交易做過的所有事（不會留下半筆訂單或占位）
                conn.execute("ROLLBACK")
                raise

            return load_booking(conn, user_id, booking_id)

    def list_bookings(self, user_id: Any, booking_id: Any) -> list[BookingResponse]:
        # booking_id 選填；空字串視為沒給
        if booking_id == "":
            booking_id = None

        with get_connection() as conn:
            user_id = check_user(conn, user_id)
            repo = BookingRepository(conn)
            rows = repo.find_by_user(user_id, booking_id)
            return [
                to_booking_response(row, repo.list_seats(row["booking_id"]))
                for row in rows
            ]

    def cancel_booking(self, booking_id: str, body: Any) -> BookingResponse:
        if not isinstance(body, dict):
            raise invalid_parameter("請求內容必須是 JSON 物件")

        with get_connection() as conn:
            user_id = check_user(conn, body.get("user_id"))
            repo = BookingRepository(conn)

            conn.execute("BEGIN")
            try:
                # 鎖住這筆訂單，避免兩個取消請求同時執行
                booking = repo.lock_booking(booking_id, user_id)
                if booking is None:
                    raise not_found("找不到這位使用者的這筆訂單")
                if booking["status"] == "cancelled":
                    raise ApiError(409, "ALREADY_CANCELLED", "訂單已經取消過了")

                # 整筆訂單一起取消；車票資料保留供歷史查詢，
                # 但因為訂單不再是 confirmed，這些座位就不再被占用
                repo.mark_cancelled(booking_id)
                conn.execute("COMMIT")
            except Exception:
                conn.execute("ROLLBACK")
                raise

            return load_booking(conn, user_id, booking_id)

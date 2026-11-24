from fastapi import APIRouter

from app.services.schedule_service import ScheduleService

router = APIRouter()
schedule_service = ScheduleService()


# 參數都宣告成「選填字串」，是否必填、格式對不對由 service 自己檢查，
# 這樣錯誤訊息才會是規格要求的 {"error": {...}} 格式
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
        date, from_station_id, to_station_id, departure_time_from, departure_time_to
    )

from fastapi import APIRouter

from app.services.station_service import StationService

router = APIRouter()
station_service = StationService()


@router.get("/stations")
def list_stations():
    """GET /stations：回傳所有車站，由北往南排列。"""
    return station_service.list_stations()

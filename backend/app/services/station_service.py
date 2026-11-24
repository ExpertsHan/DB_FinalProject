from app.core.database import get_connection
from app.repositories.station_repository import StationRepository
from app.responses.station import StationResponse


class StationService:
    """B1 車站列表。"""

    def list_stations(self) -> list[StationResponse]:
        with get_connection() as conn:
            rows = StationRepository(conn).list_all()
        return [
            StationResponse(station_id=row["station_id"], name=row["name"])
            for row in rows
        ]

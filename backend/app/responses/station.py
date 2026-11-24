from dataclasses import dataclass


@dataclass
class StationResponse:
    """GET /stations 每一筆的格式。"""

    station_id: str
    name: str

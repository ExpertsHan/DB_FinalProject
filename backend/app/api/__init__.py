from fastapi import FastAPI

from app.api import bookings, schedules, seats, stations, users


def register_routers(app: FastAPI) -> None:
    """把所有 API 路由掛到 FastAPI app 上。

    每個功能一個檔案（一個 APIRouter），方便尋找與修改。
    """
    app.include_router(users.router)
    app.include_router(stations.router)
    app.include_router(schedules.router)
    app.include_router(seats.router)
    app.include_router(bookings.router)

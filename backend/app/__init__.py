import logging

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware

from app.api import register_routers
from app.core import config
from app.core.errors import register_error_handlers


def create_app() -> FastAPI:
    """建立並設定 FastAPI app。"""

    # 顯示 LOG_LEVEL 以上的 log，格式為「時間 [等級] 模組: 訊息」
    logging.basicConfig(
        level=config.LOG_LEVEL,
        format="%(asctime)s [%(levelname)s] %(name)s: %(message)s",
    )

    app = FastAPI(title="Mini THSR API")

    # 允許其他來源（例如不同 port 的前端）呼叫 API
    app.add_middleware(
        CORSMiddleware,
        allow_origins=["*"],
        allow_methods=["*"],
        allow_headers=["*"],
    )

    register_error_handlers(app)  # 統一錯誤格式
    register_routers(app)  # 註冊所有 API 路由
    return app

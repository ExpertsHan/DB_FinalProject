"""統一的錯誤格式。

規格要求所有錯誤都回傳：
    {"error": {"code": "NO_SEAT", "message": "指定區間沒有足夠座位"}}

程式中任何地方只要 `raise ApiError(409, "NO_SEAT", "...")`，
下面註冊的 handler 就會把它轉成上面的 JSON 與對應的 HTTP 狀態碼。
"""

import logging

from fastapi import FastAPI, Request
from fastapi.exceptions import RequestValidationError
from fastapi.responses import JSONResponse
from starlette.exceptions import HTTPException as StarletteHTTPException

logger = logging.getLogger(__name__)


class ApiError(Exception):
    """API 錯誤：帶有 HTTP 狀態碼、錯誤代碼與說明文字。"""

    def __init__(self, status_code: int, code: str, message: str):
        super().__init__(message)
        self.status_code = status_code
        self.code = code
        self.message = message


# 常用錯誤的捷徑函式，讓呼叫端寫起來更短
def invalid_parameter(message: str) -> ApiError:
    return ApiError(422, "INVALID_PARAMETER", message)


def not_found(message: str) -> ApiError:
    return ApiError(404, "NOT_FOUND", message)


def error_response(status_code: int, code: str, message: str) -> JSONResponse:
    return JSONResponse(
        status_code=status_code,
        content={"error": {"code": code, "message": message}},
    )


def register_error_handlers(app: FastAPI) -> None:
    """把各種例外轉成統一的錯誤 JSON。"""

    @app.exception_handler(ApiError)
    async def handle_api_error(request: Request, exc: ApiError):
        return error_response(exc.status_code, exc.code, exc.message)

    # FastAPI 自己的參數驗證錯誤（理論上不會發生，因為我們自己驗證參數）
    @app.exception_handler(RequestValidationError)
    async def handle_validation_error(request: Request, exc: RequestValidationError):
        return error_response(422, "INVALID_PARAMETER", "參數格式錯誤")

    # 網址不存在（404）或方法不允許（405）等
    @app.exception_handler(StarletteHTTPException)
    async def handle_http_error(request: Request, exc: StarletteHTTPException):
        if exc.status_code == 404:
            return error_response(404, "NOT_FOUND", "找不到這個 API 路徑")
        if exc.status_code == 405:
            return error_response(405, "METHOD_NOT_ALLOWED", "不支援這個 HTTP 方法")
        return error_response(exc.status_code, "HTTP_ERROR", str(exc.detail))

    # 其他沒預期到的錯誤：記錄 log，回傳 500
    @app.exception_handler(Exception)
    async def handle_unexpected_error(request: Request, exc: Exception):
        logger.exception("unexpected error")
        return error_response(500, "INTERNAL_ERROR", "伺服器內部錯誤")

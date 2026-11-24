import json

from fastapi import Request

from app.core.errors import ApiError


async def read_json_body(request: Request):
    """讀取請求的 JSON 內容；無法解析就回傳 400 INVALID_JSON。

    用法：在路由函式加上參數 `body = Depends(read_json_body)`。
    """
    raw = await request.body()
    try:
        return json.loads(raw)
    except ValueError:
        raise ApiError(400, "INVALID_JSON", "請求 JSON 無法解析") from None

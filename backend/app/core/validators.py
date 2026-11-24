"""檢查外部輸入（查詢參數、JSON 欄位）的小工具。

所有檢查失敗都丟出 422 INVALID_PARAMETER。
"""

import re
from datetime import date, datetime, time
from typing import Any

from app.core.errors import invalid_parameter

DATE_PATTERN = re.compile(r"^\d{4}-\d{2}-\d{2}$")  # YYYY-MM-DD
TIME_PATTERN = re.compile(r"^\d{2}:\d{2}$")  # HH:MM


def require_text(value: Any, field: str) -> str:
    """必填的字串欄位：必須是字串而且不是空白。"""
    if not isinstance(value, str) or value.strip() == "":
        raise invalid_parameter(f"{field} 為必填，且必須是字串")
    return value


def parse_date(value: Any, field: str = "date") -> date:
    """把 'YYYY-MM-DD' 轉成 date；格式錯或日期不存在（例如 2026-02-30）就報錯。"""
    text = require_text(value, field)
    if not DATE_PATTERN.match(text):
        raise invalid_parameter(f"{field} 格式必須是 YYYY-MM-DD")
    try:
        return date.fromisoformat(text)
    except ValueError:
        raise invalid_parameter(f"{field} 不是有效的日期") from None


def parse_optional_time(value: Any, field: str) -> time | None:
    """選填的 'HH:MM' 時間；沒給（None 或空字串）就回傳 None。"""
    if value is None or value == "":
        return None
    if not isinstance(value, str) or not TIME_PATTERN.match(value):
        raise invalid_parameter(f"{field} 格式必須是 HH:MM")
    try:
        return datetime.strptime(value, "%H:%M").time()
    except ValueError:
        raise invalid_parameter(f"{field} 不是有效的時間") from None

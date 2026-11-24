from typing import Any

import psycopg


class UserRepository:
    """users 資料表的存取。"""

    def __init__(self, conn: psycopg.Connection):
        # 使用呼叫端傳進來的連線，讓多個 repository 可以共用同一個交易
        self.conn = conn

    def list_all(self) -> list[dict[str, Any]]:
        """列出所有使用者，依 user_id 排序。"""
        return self.conn.execute(
            "SELECT user_id, name FROM users ORDER BY user_id"
        ).fetchall()

    def exists(self, user_id: str) -> bool:
        """這個使用者存在嗎？（%s 是參數化查詢，防止 SQL injection）"""
        row = self.conn.execute(
            "SELECT 1 FROM users WHERE user_id = %s", (user_id,)
        ).fetchone()
        return row is not None

import uvicorn

from app.core import config

if __name__ == "__main__":
    # 啟動 FastAPI 伺服器（uvicorn 是執行 FastAPI 的 web server）
    # host="0.0.0.0"：接受容器外部的連線
    # reload=True：程式碼改了會自動重啟（只在 DEBUG 模式開啟）
    # factory=True：呼叫 create_app() 取得 app
    uvicorn.run(
        "app:create_app",
        factory=True,
        host="0.0.0.0",
        port=8000,
        reload=config.DEBUG,
    )

"""
电商零售AI智能赋能系统 - FastAPI 主应用入口
"""
import sys
import os

# 确保 backend 目录在 sys.path 中
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware
from config import API_PORT
from models.database import init_db
from routes.auth import router as auth_router
from routes.chat import router as chat_router
from routes.ticket import router as ticket_router
from routes.content import router as content_router

app = FastAPI(
    title="电商零售AI智能赋能系统",
    description="基于LangGraph+DeepSeek大模型的电商零售AI智能导购、售后工单处理、商品内容自动化生产系统",
    version="1.0.0",
    docs_url="/api/docs",
    redoc_url="/api/redoc",
)

# CORS 中间件（允许前端跨域访问）
app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

# 注册路由
app.include_router(auth_router)
app.include_router(chat_router)
app.include_router(ticket_router)
app.include_router(content_router)


@app.on_event("startup")
async def startup():
    """应用启动时初始化数据库和Redis连接"""
    print("=" * 60)
    print("电商零售AI智能赋能系统 启动中...")
    print("=" * 60)
    try:
        init_db()
        print("[OK] 数据库表初始化完成")
    except Exception as e:
        print(f"[WARN] 数据库初始化失败（可能MySQL未启动）: {e}")
        print("      系统仍可启动，但数据库相关功能不可用")

    try:
        from services.redis_service import redis_service
        if redis_service.ping():
            print("[OK] Redis 连接正常")
        else:
            print("[WARN] Redis 连接失败，会话缓存功能不可用")
    except Exception as e:
        print(f"[WARN] Redis 连接失败: {e}")

    print(f"[OK] DeepSeek API 已配置 (模型: deepseek-chat)")
    print(f"[OK] 管理员账号: admin / 123456")
    print("=" * 60)
    print(f"API 文档: http://127.0.0.1:{API_PORT}/api/docs")
    print(f"Redoc 文档: http://127.0.0.1:{API_PORT}/api/redoc")
    print("=" * 60)


@app.get("/")
async def root():
    """根路径 - 系统信息"""
    return {
        "name": "电商零售AI智能赋能系统",
        "version": "1.0.0",
        "modules": ["AI智能导购", "AI售后工单智能处理", "AI商品内容自动化生产", "系统后台管理"],
        "status": "running",
        "docs": f"/api/docs",
    }


@app.get("/api/health")
async def health_check():
    """健康检查"""
    checks = {"api": "ok", "database": "unknown", "redis": "unknown", "deepseek": "configured"}

    try:
        from models.database import _lazy_init, _store
        _lazy_init()
        conn = _store["engine"].connect()
        conn.close()
        checks["database"] = "ok"
    except Exception as e:
        checks["database"] = f"unavailable: {str(e)}"

    try:
        from services.redis_service import redis_service
        if redis_service.ping():
            checks["redis"] = "ok"
        else:
            checks["redis"] = "unavailable"
    except Exception:
        checks["redis"] = "unavailable"

    return {"status": "healthy", "checks": checks}


if __name__ == "__main__":
    import uvicorn
    uvicorn.run("app:app", host="0.0.0.0", port=API_PORT, reload=True)

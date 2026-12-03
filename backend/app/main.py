"""Điểm vào của Backend (FastAPI)."""
import pyodbc
from fastapi import FastAPI

from app.core.config import get_settings
from app.routers import admin_resources as admin_resources_router
from app.routers import admin_users as admin_users_router
from app.routers import analyze as analyze_router
from app.routers import auth as auth_router
from app.routers import chia_se as chia_se_router
from app.routers import cong_khai as cong_khai_router
from app.routers import khoa_api as khoa_api_router
from app.routers import logs as logs_router
from app.routers import moderation as moderation_router
from app.routers import retention as retention_router
from app.routers import rules as rules_router
from app.routers import ten_mien as ten_mien_router
from app.routers import thong_ke as thong_ke_router
from app.routers import user as user_router

app = FastAPI(title="Hệ thống phát hiện tin giả và nội dung độc hại", version="0.1.0")
app.include_router(auth_router.router)
app.include_router(analyze_router.router)
app.include_router(admin_users_router.router)
app.include_router(admin_resources_router.router)
app.include_router(logs_router.router)
app.include_router(retention_router.router)
app.include_router(moderation_router.router)
app.include_router(rules_router.router)
app.include_router(user_router.router)
app.include_router(thong_ke_router.router)
app.include_router(ten_mien_router.router)
app.include_router(chia_se_router.router)
app.include_router(cong_khai_router.router)
app.include_router(khoa_api_router.quan_ly)
app.include_router(khoa_api_router.v1)


@app.get("/health")
def health() -> dict[str, str]:
    """Kiểm tra ứng dụng đang chạy."""
    return {"status": "ok"}


@app.get("/health/db")
def health_db() -> dict[str, str]:
    """Kiểm tra kết nối cơ sở dữ liệu."""
    conn = pyodbc.connect(get_settings().db_connection, timeout=5)
    try:
        row = conn.cursor().execute("SELECT DB_NAME()").fetchone()
    finally:
        conn.close()
    return {"status": "ok", "database": row[0]}

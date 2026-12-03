"""Cấu hình ứng dụng, đọc từ biến môi trường và file backend/.env."""
from functools import lru_cache
from pathlib import Path

from pydantic_settings import BaseSettings, SettingsConfigDict

BACKEND_DIR = Path(__file__).resolve().parents[2]


class Settings(BaseSettings):
    """Các thiết lập bắt buộc và tùy chọn của Backend."""

    model_config = SettingsConfigDict(env_file=BACKEND_DIR / ".env", extra="ignore")

    db_connection: str
    jwt_secret: str
    jwt_ttl_minutes: int = 60
    model_dir: str = "../models"
    result_dir: str = "../results"
    ai_service_url: str = "http://localhost:8001"
    train_command: str = ""
    train_dir: str = "../data/huan_luyen"
    train_timeout_seconds: int = 7200
    # Bảo mật tài khoản và gửi thư (để trống smtp_host thì thư chỉ được ghi vào nhật ký máy chủ, dùng khi phát triển)
    require_email_verification: bool = False
    frontend_url: str = "http://localhost:5173"
    reset_ttl_minutes: int = 30
    verify_ttl_hours: int = 24
    smtp_host: str = ""
    smtp_port: int = 587
    smtp_user: str = ""
    smtp_password: str = ""
    smtp_from: str = ""


@lru_cache
def get_settings() -> Settings:
    """Trả về cấu hình, chỉ đọc file một lần."""
    return Settings()

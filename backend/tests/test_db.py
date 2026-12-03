"""Kiểm tra kết nối SQLAlchemy tới bảng users (mục 5.2.1)."""
from app.core.db import SessionLocal
from app.models.user import User


def test_doc_duoc_bang_users():
    with SessionLocal() as db:
        so_nguoi = db.query(User).count()
    assert so_nguoi >= 0

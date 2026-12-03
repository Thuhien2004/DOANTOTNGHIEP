"""Kiểm tra đăng ký, đăng nhập và truy cập bảo vệ (mục 5.2.1, 5.2.4)."""
import uuid

from app.core.db import SessionLocal
from app.main import app
from app.models.system_log import SystemLog
from app.models.user import User
from fastapi.testclient import TestClient

client = TestClient(app)


def _don_dep_user(user_id: int | None):
    if user_id is None:
        return
    with SessionLocal() as db:
        db.query(SystemLog).filter(SystemLog.actor_id == user_id).delete(synchronize_session=False)
        db.query(User).filter(User.user_id == user_id).delete(synchronize_session=False)
        db.commit()


def test_dang_ky_dang_nhap_va_lay_thong_tin():
    email = f"test_{uuid.uuid4().hex[:10]}@example.com"
    mat_khau = "MatKhauTest123"
    uid = None
    try:
        r = client.post("/api/auth/register", json={"email": email, "password": mat_khau})
        assert r.status_code == 201
        assert r.json()["role"] == "USER"
        uid = r.json()["user_id"]

        r = client.post("/api/auth/login", json={"email": email, "password": mat_khau})
        assert r.status_code == 200
        token = r.json()["access_token"]
        assert r.json()["token"] == token and r.json()["role"] == "USER"

        r = client.get("/api/auth/me", headers={"Authorization": f"Bearer {token}"})
        assert r.status_code == 200
        assert r.json()["email"] == email

        r = client.post("/api/auth/login", json={"email": email, "password": "SaiMatKhau"})
        assert r.status_code == 401

        with SessionLocal() as db:
            log = db.query(SystemLog).filter(
                SystemLog.action == "LOGIN_FAILED", SystemLog.actor_id == uid).first()
            assert log is not None
            assert email not in log.target
    finally:
        _don_dep_user(uid)

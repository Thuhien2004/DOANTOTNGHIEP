"""Kiểm tra API quản trị người dùng và phân quyền (mục 5.2.2)."""
import uuid

from app.core.db import SessionLocal
from app.core.security import create_access_token, hash_password
from app.main import app
from app.models.system_log import SystemLog
from app.models.user import User
from fastapi.testclient import TestClient

client = TestClient(app)


def _tao_user_trong_db(role: str) -> User:
    email = f"test_{uuid.uuid4().hex[:10]}@example.com"
    with SessionLocal() as db:
        user = User(email=email, password_hash=hash_password("MatKhauTest123"), role=role, status="ACTIVE")
        db.add(user)
        db.commit()
        db.refresh(user)
        return user


def _xoa(user_ids):
    with SessionLocal() as db:
        db.query(SystemLog).filter(SystemLog.actor_id.in_(user_ids)).delete(synchronize_session=False)
        db.query(User).filter(User.user_id.in_(user_ids)).delete(synchronize_session=False)
        db.commit()


def test_khong_co_token_bi_tu_choi():
    assert client.get("/api/admin/users").status_code == 401


def test_user_thuong_bi_tu_choi():
    nguoi = _tao_user_trong_db("USER")
    try:
        token = create_access_token(nguoi.user_id, "USER")
        r = client.get("/api/admin/users", headers={"Authorization": f"Bearer {token}"})
        assert r.status_code == 403
    finally:
        _xoa([nguoi.user_id])


def test_admin_tao_va_khoa_nguoi_dung():
    admin = _tao_user_trong_db("ADMIN")
    ids = [admin.user_id]
    headers = {"Authorization": f"Bearer {create_access_token(admin.user_id, 'ADMIN')}"}
    try:
        email = f"test_{uuid.uuid4().hex[:10]}@example.com"
        r = client.post("/api/admin/users", headers=headers,
                        json={"email": email, "password": "MatKhauTest123", "role": "MODERATOR"})
        assert r.status_code == 201
        moi = r.json()
        ids.append(moi["user_id"])
        assert moi["role"] == "MODERATOR"

        r = client.patch(f"/api/admin/users/{moi['user_id']}", headers=headers, json={"status": "LOCKED"})
        assert r.status_code == 200
        assert r.json()["status"] == "LOCKED"

        r = client.get("/api/admin/users", headers=headers)
        assert r.status_code == 200
        assert any(u["email"] == email for u in r.json()["items"])

        r = client.patch(f"/api/admin/users/{admin.user_id}", headers=headers, json={"status": "LOCKED"})
        assert r.status_code == 400
    finally:
        _xoa(ids)

"""Kiểm tra nhật ký hệ thống và lọc dữ liệu nhạy cảm (mục 5.2.4)."""
import uuid

from app.core.db import SessionLocal
from app.core.security import create_access_token, hash_password
from app.main import app
from app.models.system_log import SystemLog
from app.models.user import User
from app.services.log_service import lam_sach
from fastapi.testclient import TestClient

client = TestClient(app)


def test_lam_sach_an_khoa_nhay_cam():
    ket_qua = lam_sach({"email": "a@example.com", "password": "BiMat123", "role": "USER"})
    assert "BiMat123" not in ket_qua
    assert "a@example.com" in ket_qua
    assert lam_sach(None) is None


def test_tao_nguoi_dung_duoc_ghi_nhat_ky():
    email_admin = f"test_{uuid.uuid4().hex[:10]}@example.com"
    with SessionLocal() as db:
        admin = User(email=email_admin, password_hash=hash_password("MatKhauTest123"),
                     role="ADMIN", status="ACTIVE")
        db.add(admin)
        db.commit()
        db.refresh(admin)
    h = {"Authorization": f"Bearer {create_access_token(admin.user_id, 'ADMIN')}"}
    uid = None
    try:
        email = f"test_{uuid.uuid4().hex[:10]}@example.com"
        r = client.post("/api/admin/users", headers=h,
                        json={"email": email, "password": "MatKhauTest123", "role": "USER"})
        assert r.status_code == 201
        uid = r.json()["user_id"]

        r = client.get("/api/admin/logs?action=USER_CREATE&size=200", headers=h)
        assert r.status_code == 200
        ban = [i for i in r.json()["items"] if i["target"] == f"user:{uid}"]
        assert len(ban) == 1
        assert ban[0]["actor_id"] == admin.user_id
        assert "MatKhauTest123" not in ban[0]["detail"]
    finally:
        ids = [admin.user_id] + ([uid] if uid else [])
        with SessionLocal() as db:
            db.query(SystemLog).filter(SystemLog.actor_id.in_(ids)).delete(synchronize_session=False)
            db.query(User).filter(User.user_id.in_(ids)).delete(synchronize_session=False)
            db.commit()

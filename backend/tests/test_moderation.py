"""Kiểm tra API kiểm duyệt đóng góp và phân quyền (mục 5.2.2)."""
import uuid

from app.core.db import SessionLocal
from app.core.security import create_access_token, hash_password
from app.main import app
from app.models.contribution import Contribution
from app.models.system_log import SystemLog
from app.models.user import User
from fastapi.testclient import TestClient

client = TestClient(app)


def _tao_user(role: str) -> User:
    email = f"test_{uuid.uuid4().hex[:10]}@example.com"
    with SessionLocal() as db:
        user = User(email=email, password_hash=hash_password("MatKhauTest123"), role=role, status="ACTIVE")
        db.add(user)
        db.commit()
        db.refresh(user)
        return user


def _tao_dong_gop(user_id: int) -> int:
    with SessionLocal() as db:
        c = Contribution(user_id=user_id, type="NEW_SAMPLE", content="Nội dung thử",
                         suggested_label="TOXIC", status="PENDING")
        db.add(c)
        db.commit()
        db.refresh(c)
        return c.contribution_id


def _xoa(user_ids, contribution_ids):
    with SessionLocal() as db:
        db.query(SystemLog).filter(SystemLog.actor_id.in_(user_ids)).delete(synchronize_session=False)
        db.query(Contribution).filter(Contribution.contribution_id.in_(contribution_ids)).delete(
            synchronize_session=False)
        db.query(User).filter(User.user_id.in_(user_ids)).delete(synchronize_session=False)
        db.commit()


def test_user_thuong_khong_duoc_kiem_duyet():
    nguoi = _tao_user("USER")
    try:
        h = {"Authorization": f"Bearer {create_access_token(nguoi.user_id, 'USER')}"}
        assert client.get("/api/moderation/contributions", headers=h).status_code == 403
    finally:
        _xoa([nguoi.user_id], [])


def test_kiem_duyet_chap_nhan_va_tu_choi():
    mod = _tao_user("MODERATOR")
    nguoi = _tao_user("USER")
    user_ids = [mod.user_id, nguoi.user_id]
    cids = []
    try:
        h = {"Authorization": f"Bearer {create_access_token(mod.user_id, 'MODERATOR')}"}
        cid1 = _tao_dong_gop(nguoi.user_id)
        cids.append(cid1)
        cid2 = _tao_dong_gop(nguoi.user_id)
        cids.append(cid2)

        r = client.get("/api/moderation/contributions?status=PENDING&size=100", headers=h)
        assert r.status_code == 200
        assert any(i["contribution_id"] == cid1 for i in r.json()["items"])

        r = client.get(f"/api/moderation/contributions/{cid1}", headers=h)
        assert r.status_code == 200
        assert r.json()["content"] == "Nội dung thử"

        r = client.post(f"/api/moderation/contributions/{cid1}/decision", headers=h,
                        json={"decision": "ACCEPT"})
        assert r.status_code == 200
        assert r.json()["status"] == "ACCEPTED"

        r = client.post(f"/api/moderation/contributions/{cid1}/decision", headers=h,
                        json={"decision": "ACCEPT"})
        assert r.status_code == 409

        r = client.post(f"/api/moderation/contributions/{cid2}/decision", headers=h,
                        json={"decision": "REJECT"})
        assert r.status_code == 400

        r = client.post(f"/api/moderation/contributions/{cid2}/decision", headers=h,
                        json={"decision": "REJECT", "reject_reason": "Không đủ bằng chứng"})
        assert r.status_code == 200
        assert r.json()["status"] == "REJECTED"
    finally:
        _xoa(user_ids, cids)

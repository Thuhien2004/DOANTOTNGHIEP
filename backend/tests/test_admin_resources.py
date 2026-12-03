"""Kiểm tra quản trị nguồn đối chiếu, tập dữ liệu và triển khai mô hình (mục 5.2.2)."""
import uuid

from app.core.db import SessionLocal
from app.core.security import create_access_token, hash_password
from app.main import app
from app.models.admin_tables import DatasetVersion, ModelDeployment, ModelVersion, Source
from app.models.system_log import SystemLog
from app.models.user import User
from fastapi.testclient import TestClient

client = TestClient(app)


def _tao_admin() -> User:
    email = f"test_{uuid.uuid4().hex[:10]}@example.com"
    with SessionLocal() as db:
        user = User(email=email, password_hash=hash_password("MatKhauTest123"), role="ADMIN", status="ACTIVE")
        db.add(user)
        db.commit()
        db.refresh(user)
        return user


def _header(user: User) -> dict:
    return {"Authorization": f"Bearer {create_access_token(user.user_id, user.role)}"}


def _xoa_admin(user_id: int):
    with SessionLocal() as db:
        db.query(SystemLog).filter(SystemLog.actor_id == user_id).delete(synchronize_session=False)
        db.query(User).filter(User.user_id == user_id).delete(synchronize_session=False)
        db.commit()


def test_quan_ly_nguon_doi_chieu():
    admin = _tao_admin()
    h = _header(admin)
    ten = f"Nguồn thử {uuid.uuid4().hex[:6]}"
    try:
        r = client.post("/api/admin/sources", headers=h,
                        json={"name": ten, "endpoint": "https://example.com/api"})
        assert r.status_code == 201
        nguon_id = r.json()["source_id"]
        assert r.json()["endpoint"] == "https://example.com/api"

        r = client.put(f"/api/admin/sources/{nguon_id}", headers=h, json={"status": "DISABLED"})
        assert r.status_code == 200
        assert r.json()["status"] == "DISABLED"

        r = client.get("/api/admin/sources", headers=h)
        assert r.status_code == 200
        assert any(s["source_id"] == nguon_id for s in r.json()["items"])
    finally:
        with SessionLocal() as db:
            db.query(Source).filter(Source.name == ten).delete(synchronize_session=False)
            db.commit()
        _xoa_admin(admin.user_id)


def test_trien_khai_mo_hinh_va_xem_du_lieu():
    admin = _tao_admin()
    h = _header(admin)
    ma = uuid.uuid4().hex[:10]
    with SessionLocal() as db:
        ds = DatasetVersion(version_code=ma, sample_count=1, storage_path="test", created_by=admin.user_id)
        db.add(ds)
        db.commit()
        db.refresh(ds)
        ds_id = ds.dataset_version_id
        mv = ModelVersion(
            version_code=ma, dataset_version_id=ds_id, model_path="test",
            evaluation='{"macro_f1": 0.9, "recall_risk": 0.95, "ece": 0.03}',
            passed=True, status="CANDIDATE",
        )
        db.add(mv)
        db.commit()
        db.refresh(mv)
        mv_id = mv.model_version_id
    try:
        r = client.get("/api/admin/model/versions", headers=h)
        assert r.status_code == 200
        ban_ghi = next(v for v in r.json()["items"] if v["model_version_id"] == mv_id)
        assert ban_ghi["version_name"] == ma
        assert ban_ghi["macro_f1"] == 0.9

        r = client.post("/api/admin/model/deploy", headers=h, json={"model_version_id": mv_id})
        assert r.status_code == 204

        r = client.get("/api/admin/model/versions", headers=h)
        ban_ghi = next(v for v in r.json()["items"] if v["model_version_id"] == mv_id)
        assert ban_ghi["status"] == "ACTIVE"

        r = client.get("/api/admin/dataset", headers=h)
        assert r.status_code == 200
        assert "unused_approved" in r.json()
    finally:
        with SessionLocal() as db:
            db.query(ModelDeployment).filter(ModelDeployment.model_version_id == mv_id).delete(
                synchronize_session=False)
            db.query(ModelVersion).filter(ModelVersion.model_version_id == mv_id).delete(
                synchronize_session=False)
            db.query(DatasetVersion).filter(DatasetVersion.dataset_version_id == ds_id).delete(
                synchronize_session=False)
            db.commit()
        _xoa_admin(admin.user_id)


def test_y_kien_phu_chi_admin_va_ghi_nhat_ky(monkeypatch):
    from app.ai_client import client as ai

    monkeypatch.setattr(ai, "y_kien_phu", lambda bat=None: {"enabled": bool(bat), "key_configured": True} if bat is not None else {"enabled": False, "key_configured": True})
    assert client.get("/api/admin/y-kien-phu").status_code == 401
    admin = _tao_admin()
    try:
        h = _header(admin)
        assert client.get("/api/admin/y-kien-phu", headers=h).json() == {"enabled": False, "key_configured": True}
        r = client.put("/api/admin/y-kien-phu", json={"enabled": True}, headers=h)
        assert r.status_code == 200 and r.json()["enabled"] is True
        with SessionLocal() as db:
            assert db.query(SystemLog).filter(SystemLog.actor_id == admin.user_id, SystemLog.action == "SECONDARY_OPINION_CONFIG").count() == 1
    finally:
        _xoa_admin(admin.user_id)

"""Kiểm tra mã 409 khi triển khai phiên bản chưa đạt và cách đếm dữ liệu huấn luyện chưa dùng (mục 5.2.2)."""
import uuid

from app.core.db import SessionLocal
from app.core.security import create_access_token, hash_password
from app.main import app
from app.models.admin_tables import DatasetVersion, ModelVersion
from app.models.contribution import Contribution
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


def test_trien_khai_ban_chua_dat_tra_409_va_khong_doi_trang_thai():
    admin = _tao_admin()
    h = _header(admin)
    ma = uuid.uuid4().hex[:10]
    with SessionLocal() as db:
        ds = DatasetVersion(version_code=ma, sample_count=1, storage_path="test", created_by=admin.user_id)
        db.add(ds)
        db.commit()
        db.refresh(ds)
        ds_id = ds.dataset_version_id
        mv = ModelVersion(version_code=ma, dataset_version_id=ds_id, model_path="test",
                          evaluation='{"macro_f1": 0.1}', passed=False, status="CANDIDATE")
        db.add(mv)
        db.commit()
        db.refresh(mv)
        mv_id = mv.model_version_id
    try:
        r = client.post("/api/admin/model/deploy", headers=h, json={"model_version_id": mv_id})
        assert r.status_code == 409
        with SessionLocal() as db:
            assert db.get(ModelVersion, mv_id).status == "CANDIDATE"
    finally:
        with SessionLocal() as db:
            db.query(ModelVersion).filter(ModelVersion.model_version_id == mv_id).delete(
                synchronize_session=False)
            db.query(DatasetVersion).filter(DatasetVersion.dataset_version_id == ds_id).delete(
                synchronize_session=False)
            db.commit()
        _xoa_admin(admin.user_id)


def _them_dong_gop(user_id: int, loai: str):
    with SessionLocal() as db:
        db.add(Contribution(user_id=user_id, type=loai, content="Nội dung thử nghiệm",
                            suggested_label="TOXIC", status="ACCEPTED", reviewer_id=user_id))
        db.commit()


def test_dem_du_lieu_khong_tinh_de_xuat_luat():
    admin = _tao_admin()
    h = _header(admin)
    try:
        truoc = client.get("/api/admin/dataset", headers=h).json()["unused_approved"]
        _them_dong_gop(admin.user_id, "RULE_PROPOSAL")
        assert client.get("/api/admin/dataset", headers=h).json()["unused_approved"] == truoc
        _them_dong_gop(admin.user_id, "NEW_SAMPLE")
        assert client.get("/api/admin/dataset", headers=h).json()["unused_approved"] == truoc + 1
    finally:
        with SessionLocal() as db:
            db.query(Contribution).filter(Contribution.user_id == admin.user_id).delete(
                synchronize_session=False)
            db.commit()
        _xoa_admin(admin.user_id)

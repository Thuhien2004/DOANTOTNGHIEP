"""Triển khai và hoàn tác phải bảo Dịch vụ AI nạp đúng mô hình TRƯỚC khi đổi trạng thái trong CSDL (học liên tục có kiểm duyệt, mục 5.4.4)."""
import uuid

import pytest
from app.ai_client import client as ai
from app.core.db import SessionLocal
from app.core.security import create_access_token, hash_password
from app.main import app
from app.models.admin_tables import DatasetVersion, ModelDeployment, ModelVersion
from app.models.system_log import SystemLog
from app.models.user import User
from app.services import admin_resource_service as svc
from fastapi import HTTPException
from fastapi.testclient import TestClient

client = TestClient(app)


@pytest.fixture
def moi_truong():
    """Một admin, một tập dữ liệu và hai phiên bản đạt (đường dẫn dạng models/<tên>); trả lại trạng thái cũ của CSDL kiểm thử khi xong."""
    ma = uuid.uuid4().hex[:8]
    with SessionLocal() as db:
        admin = User(email=f"tk_{ma}@example.com", password_hash=hash_password("MatKhauTest123"), role="ADMIN", status="ACTIVE")
        db.add(admin)
        db.commit()
        db.refresh(admin)
        ds = DatasetVersion(version_code=f"DS-{ma}", sample_count=1, storage_path="t", created_by=admin.user_id)
        db.add(ds)
        db.commit()
        db.refresh(ds)
        cu = [(m.model_version_id, m.status) for m in db.query(ModelVersion).filter(ModelVersion.status == "ACTIVE").all()]
        ids = []
        for k in ("a", "b"):
            mv = ModelVersion(version_code=f"V-{ma}-{k}", dataset_version_id=ds.dataset_version_id, model_path=f"models/hlt_{ma}_{k}",
                              evaluation="{}", passed=True, status="CANDIDATE")
            db.add(mv)
            db.flush()
            ids.append(mv.model_version_id)
        db.commit()
        uid, ds_id = admin.user_id, ds.dataset_version_id
    yield {"h": {"Authorization": f"Bearer {create_access_token(uid, 'ADMIN')}"}, "ids": ids, "ma": ma}
    with SessionLocal() as db:
        db.query(ModelDeployment).filter(ModelDeployment.model_version_id.in_(ids)).delete(synchronize_session=False)
        db.query(ModelVersion).filter(ModelVersion.model_version_id.in_(ids)).delete(synchronize_session=False)
        db.query(DatasetVersion).filter(DatasetVersion.dataset_version_id == ds_id).delete(synchronize_session=False)
        for i, st in cu:
            db.query(ModelVersion).filter(ModelVersion.model_version_id == i).update({"status": st})
        db.query(SystemLog).filter(SystemLog.actor_id == uid).delete(synchronize_session=False)
        db.query(User).filter(User.user_id == uid).delete(synchronize_session=False)
        db.commit()


def _trang_thai(mv_id: int) -> str:
    with SessionLocal() as db:
        return db.get(ModelVersion, mv_id).status


def test_trien_khai_nap_dung_thu_muc_roi_moi_doi_trang_thai(moi_truong, monkeypatch):
    goi = []
    monkeypatch.setattr(ai, "nap_mo_hinh", lambda ten: goi.append(ten) or {"loaded": True})
    a, _ = moi_truong["ids"]
    r = client.post("/api/admin/model/deploy", headers=moi_truong["h"], json={"model_version_id": a})
    assert r.status_code in (200, 204), r.text
    assert goi == [f"hlt_{moi_truong['ma']}_a"] and _trang_thai(a) == "ACTIVE"


def test_dich_vu_ai_loi_thi_khong_doi_trang_thai_va_khong_ghi_trien_khai(moi_truong, monkeypatch):
    def loi(ten):
        raise HTTPException(503, "Dịch vụ phân tích đang tạm thời không khả dụng.")
    monkeypatch.setattr(ai, "nap_mo_hinh", loi)
    a, _ = moi_truong["ids"]
    r = client.post("/api/admin/model/deploy", headers=moi_truong["h"], json={"model_version_id": a})
    assert r.status_code == 503 and _trang_thai(a) == "CANDIDATE"
    with SessionLocal() as db:
        assert db.query(ModelDeployment).filter(ModelDeployment.model_version_id == a).count() == 0


def test_hoan_tac_nap_lai_ban_truoc(moi_truong, monkeypatch):
    goi = []
    monkeypatch.setattr(ai, "nap_mo_hinh", lambda ten: goi.append(ten) or {"loaded": True})
    a, b = moi_truong["ids"]
    h = moi_truong["h"]
    assert client.post("/api/admin/model/deploy", headers=h, json={"model_version_id": a}).status_code in (200, 204)
    assert client.post("/api/admin/model/deploy", headers=h, json={"model_version_id": b}).status_code in (200, 204)
    r = client.post("/api/admin/model/rollback", headers=h)
    assert r.status_code in (200, 204), r.text
    ma = moi_truong["ma"]
    assert goi == [f"hlt_{ma}_a", f"hlt_{ma}_b", f"hlt_{ma}_a"]
    assert _trang_thai(a) == "ACTIVE" and _trang_thai(b) == "ARCHIVED"


def test_duong_dan_dang_cu_khong_nap_duoc_theo_ten_thi_bo_qua(monkeypatch):
    goi = []
    monkeypatch.setattr(ai, "nap_mo_hinh", lambda ten: goi.append(ten))
    svc.nap_vao_dich_vu_ai("models/deploy_fake; models/deploy_toxic")
    svc.nap_vao_dich_vu_ai("test")
    svc.nap_vao_dich_vu_ai("../models/x")
    assert goi == []
    svc.nap_vao_dich_vu_ai("models/deploy_fake_v2")
    assert goi == ["deploy_fake_v2"]

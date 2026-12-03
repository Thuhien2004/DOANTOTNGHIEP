"""Kiểm tra API người dùng: lịch sử, kết quả, đóng góp (mục 5.2.2)."""
import uuid

from app.core.db import SessionLocal
from app.core.security import create_access_token, hash_password
from app.main import app
from app.models.check_history import CheckHistory
from app.models.contribution import Contribution
from app.models.user import User
from fastapi.testclient import TestClient
from sqlalchemy import text

client = TestClient(app)


def _tao_user() -> User:
    email = f"test_{uuid.uuid4().hex[:10]}@example.com"
    with SessionLocal() as db:
        user = User(email=email, password_hash=hash_password("MatKhauTest123"), role="USER", status="ACTIVE")
        db.add(user)
        db.commit()
        db.refresh(user)
        return user


def _tao_luot_kiem_tra(user_id: int) -> dict:
    ma = uuid.uuid4().hex[:10]
    with SessionLocal() as db:
        ds_id = db.execute(text(
            "INSERT INTO dataset_versions (version_code, sample_count, storage_path, created_by) "
            "OUTPUT INSERTED.dataset_version_id VALUES (:vc, 1, 'test', :uid)"
        ), {"vc": ma, "uid": user_id}).scalar()
        mv_id = db.execute(text(
            "INSERT INTO model_versions (version_code, dataset_version_id, model_path, evaluation, passed, status) "
            "OUTPUT INSERTED.model_version_id VALUES (:vc, :ds, 'test', '{}', 1, 'CANDIDATE')"
        ), {"vc": ma, "ds": ds_id}).scalar()
        luot = CheckHistory(user_id=user_id, input_text="Văn bản thử", risk_level="HIGH",
                            content_type="FAKE_NEWS", result_status="COMPLETE",
                            details='{"ghi_chu": "thử"}', model_version_id=mv_id)
        db.add(luot)
        db.commit()
        db.refresh(luot)
        return {"history_id": luot.history_id, "ds_id": ds_id, "mv_id": mv_id}


def _don_dep(user_ids, ds_ids=(), mv_ids=()):
    with SessionLocal() as db:
        db.query(Contribution).filter(Contribution.user_id.in_(user_ids)).delete(synchronize_session=False)
        db.query(CheckHistory).filter(CheckHistory.user_id.in_(user_ids)).delete(synchronize_session=False)
        for mv in mv_ids:
            db.execute(text("DELETE FROM model_versions WHERE model_version_id = :id"), {"id": mv})
        for ds in ds_ids:
            db.execute(text("DELETE FROM dataset_versions WHERE dataset_version_id = :id"), {"id": ds})
        db.query(User).filter(User.user_id.in_(user_ids)).delete(synchronize_session=False)
        db.commit()


def _header(user: User) -> dict:
    return {"Authorization": f"Bearer {create_access_token(user.user_id, user.role)}"}


def test_api_nguoi_dung_can_dang_nhap():
    assert client.get("/api/history").status_code == 401


def test_lich_su_va_ket_qua_chi_cua_chinh_minh():
    nguoi = _tao_user()
    khach = _tao_user()
    du_lieu = _tao_luot_kiem_tra(nguoi.user_id)
    try:
        r = client.get("/api/history", headers=_header(nguoi))
        assert r.status_code == 200
        assert any(i["history_id"] == du_lieu["history_id"] for i in r.json()["items"])
        assert "excerpt" in r.json()["items"][0]

        r = client.get(f"/api/result/{du_lieu['history_id']}", headers=_header(nguoi))
        assert r.status_code == 200
        assert r.json()["text"] == "Văn bản thử"
        assert r.json()["details"] == {"ghi_chu": "thử"}
        assert r.json()["spans"] == [] and "advice" in r.json()

        r = client.get(f"/api/result/{du_lieu['history_id']}", headers=_header(khach))
        assert r.status_code == 404
    finally:
        _don_dep([nguoi.user_id, khach.user_id], ds_ids=[du_lieu["ds_id"]], mv_ids=[du_lieu["mv_id"]])


def test_gui_bao_cao_sai_va_gop_mau_moi():
    nguoi = _tao_user()
    du_lieu = _tao_luot_kiem_tra(nguoi.user_id)
    try:
        r = client.post("/api/contributions", headers=_header(nguoi), json={
            "type": "WRONG_RESULT", "history_id": du_lieu["history_id"],
            "suggested_label": "NONE", "reason": "Kết quả sai",
        })
        assert r.status_code == 201
        assert r.json()["status"] == "PENDING"

        r = client.post("/api/contributions", headers=_header(nguoi), json={
            "type": "NEW_SAMPLE", "content": "Mẫu mới để huấn luyện",
            "suggested_label": "TOXIC",
        })
        assert r.status_code == 201

        r = client.get("/api/contributions/mine", headers=_header(nguoi))
        assert r.status_code == 200
        assert r.json()["total"] == 2
    finally:
        _don_dep([nguoi.user_id], ds_ids=[du_lieu["ds_id"]], mv_ids=[du_lieu["mv_id"]])

"""Kiểm tra ẩn danh hóa và xóa dữ liệu quá hạn (mục 5.2.4)."""
import uuid
from datetime import datetime, timedelta

from app.core.db import SessionLocal
from app.core.security import create_access_token, hash_password
from app.main import app
from app.models.check_history import CheckHistory
from app.models.contribution import Contribution
from app.models.system_log import SystemLog
from app.models.user import User
from app.services.retention_service import EMAIL_AN_DANH, NOI_DUNG_AN_DANH
from fastapi.testclient import TestClient
from sqlalchemy import text

client = TestClient(app)


def _tao_user(role: str) -> User:
    email = f"test_{uuid.uuid4().hex[:10]}@example.com"
    with SessionLocal() as db:
        user = User(email=email, password_hash=hash_password("MatKhauTest123"), role=role, status="ACTIVE")
        db.add(user)
        db.commit()
        db.refresh(user)
        return user


def test_chinh_sach_luu_tru_an_danh_va_xoa_nhat_ky():
    admin = _tao_user("ADMIN")
    nguoi = _tao_user("USER")
    cu = datetime.now() - timedelta(days=400)
    ma = uuid.uuid4().hex[:10]

    with SessionLocal() as db:
        ds_id = db.execute(text(
            "INSERT INTO dataset_versions (version_code, sample_count, storage_path, created_by) "
            "OUTPUT INSERTED.dataset_version_id VALUES (:vc, 1, 'test', :uid)"
        ), {"vc": ma, "uid": nguoi.user_id}).scalar()
        mv_id = db.execute(text(
            "INSERT INTO model_versions (version_code, dataset_version_id, model_path, evaluation, passed, status) "
            "OUTPUT INSERTED.model_version_id VALUES (:vc, :ds, 'test', '{}', 1, 'CANDIDATE')"
        ), {"vc": ma, "ds": ds_id}).scalar()
        lich = CheckHistory(user_id=nguoi.user_id, input_text="Văn bản cũ", risk_level="HIGH",
                            content_type="FAKE_NEWS", result_status="COMPLETE",
                            details='{"x": 1}', model_version_id=mv_id, created_at=cu)
        dong_gop = Contribution(user_id=nguoi.user_id, type="NEW_SAMPLE", content="Mẫu cũ",
                                suggested_label="TOXIC", reason="lý do cũ", status="REJECTED",
                                reviewer_id=admin.user_id, reject_reason="lý do từ chối cũ",
                                created_at=cu)
        nhat_ky = SystemLog(actor_id=None, action="TEST_CU", target="test", detail=None, created_at=cu)
        db.add_all([lich, dong_gop, nhat_ky])
        db.commit()
        lich_id, dg_id, nk_id = lich.history_id, dong_gop.contribution_id, nhat_ky.log_id

    headers = {"Authorization": f"Bearer {create_access_token(admin.user_id, 'ADMIN')}"}
    try:
        r = client.post("/api/admin/retention/run", headers=headers)
        assert r.status_code == 200
        assert r.json()["anonymized_history"] >= 1
        assert r.json()["deleted_logs"] >= 1

        with SessionLocal() as db:
            anon_id = db.query(User.user_id).filter(User.email == EMAIL_AN_DANH).scalar()
            lich = db.get(CheckHistory, lich_id)
            assert lich.input_text == NOI_DUNG_AN_DANH
            assert lich.details == "{}"
            assert lich.user_id == anon_id
            assert lich.risk_level == "HIGH"

            dg = db.get(Contribution, dg_id)
            assert dg.content == NOI_DUNG_AN_DANH
            assert dg.reason is None
            assert dg.reject_reason is None
            assert dg.user_id == anon_id
            assert dg.status == "REJECTED"

            assert db.get(SystemLog, nk_id) is None
    finally:
        with SessionLocal() as db:
            db.query(Contribution).filter(Contribution.contribution_id == dg_id).delete(synchronize_session=False)
            db.query(CheckHistory).filter(CheckHistory.history_id == lich_id).delete(synchronize_session=False)
            db.execute(text("DELETE FROM model_versions WHERE model_version_id = :id"), {"id": mv_id})
            db.execute(text("DELETE FROM dataset_versions WHERE dataset_version_id = :id"), {"id": ds_id})
            db.query(SystemLog).filter(SystemLog.actor_id.in_([admin.user_id, nguoi.user_id])).delete(
                synchronize_session=False)
            db.query(User).filter(User.user_id.in_([admin.user_id, nguoi.user_id])).delete(
                synchronize_session=False)
            db.commit()

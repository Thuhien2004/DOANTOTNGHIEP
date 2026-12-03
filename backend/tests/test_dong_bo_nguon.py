"""Kiểm tra đồng bộ bật/tắt nguồn đối chiếu cục bộ sang Dịch vụ AI (mục 5.4.4)."""
import uuid

from app.ai_client import client as ai_client
from app.core.db import SessionLocal
from app.core.security import create_access_token, hash_password
from app.main import app
from app.models.admin_tables import Source
from app.models.system_log import SystemLog
from app.models.user import User
from app.services import analyze_service, dong_bo_nguon
from fastapi.testclient import TestClient

client = TestClient(app)


def test_quyet_dinh_bat_tat():
    assert dong_bo_nguon.quyet_dinh([]) is True
    assert dong_bo_nguon.quyet_dinh(["ENABLED"]) is True
    assert dong_bo_nguon.quyet_dinh(["DISABLED"]) is False
    assert dong_bo_nguon.quyet_dinh(["DISABLED", "ENABLED"]) is True


def test_doi_trang_thai_nguon_cuc_bo_day_cau_hinh_sang_ai(monkeypatch):
    da_goi = []
    monkeypatch.setattr(ai_client, "cau_hinh_nguon", lambda bat: da_goi.append(bat) or {"enabled": bat})
    with SessionLocal() as db:
        admin = User(email=f"test_{uuid.uuid4().hex[:10]}@example.com",
                     password_hash=hash_password("MatKhauTest123"), role="ADMIN", status="ACTIVE")
        db.add(admin)
        nguon = Source(name=f"Cục bộ thử {uuid.uuid4().hex[:6]}", endpoint_url=dong_bo_nguon.NGUON_CUC_BO,
                       status="ENABLED")
        db.add(nguon)
        db.commit()
        db.refresh(admin)
        db.refresh(nguon)
        admin_id, nguon_id = admin.user_id, nguon.source_id
    h = {"Authorization": f"Bearer {create_access_token(admin_id, 'ADMIN')}"}
    try:
        r = client.put(f"/api/admin/sources/{nguon_id}", headers=h,
                       json={"name": "Cục bộ thử", "endpoint": "local://vifactcheck", "status": "DISABLED"})
        assert r.status_code == 200
        assert da_goi[-1] is False
        r = client.put(f"/api/admin/sources/{nguon_id}", headers=h, json={"status": "ENABLED"})
        assert r.status_code == 200
        assert da_goi[-1] is True
        r = client.put(f"/api/admin/sources/{nguon_id}", headers=h, json={"endpoint": "local://khac"})
        assert r.status_code == 422
    finally:
        with SessionLocal() as db:
            db.query(Source).filter(Source.source_id == nguon_id).delete(synchronize_session=False)
            db.query(SystemLog).filter(SystemLog.actor_id == admin_id).delete(synchronize_session=False)
            db.query(User).filter(User.user_id == admin_id).delete(synchronize_session=False)
            db.commit()


def test_tu_dong_day_cau_hinh_nguon_khi_ai_chua_cau_hinh(monkeypatch):
    def phan_hoi(trang_thai_nguon):
        return {"risk_level": "LOW", "content_type": "NONE", "result_status": "INCOMPLETE",
                "details": {"branches": {"rules": "ok", "evidence": trang_thai_nguon}}}

    ket_qua = [phan_hoi("chua_cau_hinh"), phan_hoi("ok")]
    so_lan = []
    monkeypatch.setattr(ai_client, "phan_tich", lambda van_ban: so_lan.append(1) or ket_qua[len(so_lan) - 1])
    monkeypatch.setattr(dong_bo_nguon, "dong_bo", lambda db: True)
    with SessionLocal() as db:
        analyze_service.kiem_tra(db, "Văn bản thử", None)
    assert len(so_lan) == 2

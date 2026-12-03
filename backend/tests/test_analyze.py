"""Kiểm tra endpoint kiểm tra văn bản, giới hạn yêu cầu và khi Dịch vụ AI tắt (mục 5.2.2, 5.4)."""
import uuid
from types import SimpleNamespace

import pytest
from app.ai_client import client as ai_client
from app.core.db import SessionLocal
from app.core.gioi_han import dat_lai
from app.core.security import create_access_token, hash_password
from app.main import app
from app.models.check_history import CheckHistory
from app.models.user import User
from fastapi.testclient import TestClient

client = TestClient(app)
PHAN_TICH_GOC = ai_client.phan_tich
PHAN_HOI_AI = {
    "risk_level": "HIGH",
    "content_type": "FAKE_NEWS",
    "result_status": "INCOMPLETE",
    "details": {"p_fake": 0.9},
}


@pytest.fixture(autouse=True)
def gia_ai(monkeypatch):
    dat_lai()
    monkeypatch.setattr(ai_client, "phan_tich", lambda van_ban: dict(PHAN_HOI_AI))
    yield
    dat_lai()


def test_khach_kiem_tra_khong_luu():
    r = client.post("/api/analyze/text", json={"text": "Văn bản thử"})
    assert r.status_code == 200
    d = r.json()
    assert d["text"] == "Văn bản thử"
    assert d["risk_level"] == "HIGH"
    assert d["history_id"] is None
    assert "chưa đối chiếu" in d["incomplete_reason"]


def test_dang_nhap_luu_lich_su_hoac_canh_bao():
    email = f"test_{uuid.uuid4().hex[:10]}@example.com"
    with SessionLocal() as db:
        user = User(email=email, password_hash=hash_password("MatKhauTest123"), role="USER", status="ACTIVE")
        db.add(user)
        db.commit()
        db.refresh(user)
        uid = user.user_id
    token = create_access_token(uid, "USER")
    hid = None
    try:
        r = client.post("/api/analyze/text", json={"text": "Văn bản thử"},
                        headers={"Authorization": f"Bearer {token}"})
        assert r.status_code == 200
        d = r.json()
        if d["history_id"] is None:
            assert d["warning"]
        else:
            hid = d["history_id"]
            with SessionLocal() as db:
                assert db.get(CheckHistory, hid).user_id == uid
    finally:
        with SessionLocal() as db:
            if hid is not None:
                db.query(CheckHistory).filter(CheckHistory.history_id == hid).delete(synchronize_session=False)
            db.query(User).filter(User.user_id == uid).delete(synchronize_session=False)
            db.commit()


def test_gioi_han_10_yeu_cau_moi_phut():
    for _ in range(10):
        assert client.post("/api/analyze/text", json={"text": "Văn bản thử"}).status_code == 200
    assert client.post("/api/analyze/text", json={"text": "Văn bản thử"}).status_code == 429


def test_ai_tat_thi_tra_503(monkeypatch):
    monkeypatch.setattr(ai_client, "phan_tich", PHAN_TICH_GOC)
    monkeypatch.setattr(ai_client, "get_settings", lambda: SimpleNamespace(ai_service_url="http://127.0.0.1:9"))
    r = client.post("/api/analyze/text", json={"text": "Văn bản thử"})
    assert r.status_code == 503

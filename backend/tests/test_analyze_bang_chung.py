"""Kiểm tra backend ghép bằng chứng và lý do thiếu từ Dịch vụ AI (mục 5.4.2)."""
import pytest
from app.ai_client import client as ai_client
from app.core.gioi_han import dat_lai
from app.main import app
from fastapi.testclient import TestClient

client = TestClient(app)


@pytest.fixture(autouse=True)
def lam_moi():
    dat_lai()
    yield
    dat_lai()


def _ai(trang_thai, thieu):
    return {"risk_level": "LOW", "content_type": "NONE", "result_status": trang_thai,
            "details": {"ly_do_thieu": thieu, "branches": {"rules": "ok"}},
            "evidence": [{"source": "http://nguon", "snippet": "đoạn thử"}]}


def test_ly_do_chua_day_du_theo_phan_thieu_tu_ai(monkeypatch):
    monkeypatch.setattr(ai_client, "phan_tich", lambda van_ban: _ai("INCOMPLETE", ["đối chiếu bằng chứng"]))
    d = client.post("/api/analyze/text", json={"text": "Đây là văn bản thử nghiệm."}).json()
    assert d["incomplete_reason"] == "chưa đánh giá được đối chiếu bằng chứng"
    assert any("đối chiếu bằng chứng" in a for a in d["advice"])
    assert d["evidence"] == [{"source": "http://nguon", "snippet": "đoạn thử"}]


def test_ket_qua_day_du_khong_co_ly_do_va_khong_co_luu_y_chua_day_du(monkeypatch):
    monkeypatch.setattr(ai_client, "phan_tich", lambda van_ban: _ai("COMPLETE", []))
    d = client.post("/api/analyze/text", json={"text": "Đây là văn bản thử nghiệm."}).json()
    assert d["incomplete_reason"] is None
    assert not any("chưa đánh giá được" in a for a in d["advice"])

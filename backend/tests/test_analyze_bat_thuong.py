"""Kiểm tra văn bản không hợp lệ và phản hồi Dịch vụ AI hỏng (mục 5.4.3)."""
import pytest
from app.ai_client import client as ai_client
from app.core.gioi_han import dat_lai
from app.main import app
from fastapi.testclient import TestClient

client = TestClient(app)


class _PhanHoi:
    def __init__(self, noi_dung: bytes):
        self._noi_dung = noi_dung

    def read(self):
        return self._noi_dung

    def __enter__(self):
        return self

    def __exit__(self, *loi):
        return False


@pytest.fixture(autouse=True)
def lam_moi():
    dat_lai()
    yield
    dat_lai()


def _gui(van_ban):
    return client.post("/api/analyze/text", json={"text": van_ban})


def test_van_ban_chi_co_khoang_trang_bi_tu_choi():
    r = _gui("   ")
    assert r.status_code == 422
    assert "nhập văn bản" in r.json()["detail"]


def test_van_ban_qua_dai_bi_tu_choi():
    r = _gui("ạ" * 20001)
    assert r.status_code == 422
    assert "dài quá" in r.json()["detail"]


def test_van_ban_khong_phai_tieng_viet_bi_tu_choi():
    r = _gui("This is an English sentence.")
    assert r.status_code == 422
    assert "tiếng Việt" in r.json()["detail"]


def test_van_ban_tieng_viet_hop_le_di_qua(monkeypatch):
    monkeypatch.setattr(ai_client, "phan_tich", lambda van_ban: {
        "risk_level": "LOW", "content_type": "NONE", "result_status": "INCOMPLETE", "details": {}})
    assert _gui("Đây là văn bản thử nghiệm.").status_code == 200


def test_ai_tra_du_lieu_khong_phai_json_thi_502(monkeypatch):
    monkeypatch.setattr(ai_client.urllib.request, "urlopen", lambda *a, **k: _PhanHoi(b"khong phai json"))
    assert _gui("Đây là văn bản thử nghiệm.").status_code == 502


def test_ai_tra_du_lieu_thieu_khoa_thi_502(monkeypatch):
    monkeypatch.setattr(ai_client.urllib.request, "urlopen", lambda *a, **k: _PhanHoi(b'{"x": 1}'))
    assert _gui("Đây là văn bản thử nghiệm.").status_code == 502

"""Kiểm tra bật/tắt nguồn đối chiếu cục bộ do Backend cấu hình (mục 5.4.4)."""
import numpy as np
from app import main
from app.engine import phan_tich as pt
from app.engine.bang_chung import PHU_HOP
from app.engine.kho import KhoMoHinh
from app.engine.luat import KhoLuat
from fastapi.testclient import TestClient


class _Tot:
    def xac_suat(self, van_ban):
        return np.array([0.99, 0.005, 0.005])


class _BangChungGia:
    da_nap = True

    def doi_chieu(self, van_ban):
        return {"nguon": "gia", "tau": 0.36, "trang_thai": PHU_HOP, "bang_chung": [
            {"don_vi": van_ban, "nhan": PHU_HOP, "ket_luan_nli": "x", "url": "http://nguon", "doan": "đoạn",
             "diem": 0.9, "xac_suat": None}]}


def _kho():
    k = KhoMoHinh()
    k.tin_gia = k.doi_hai = k.doc_hai = _Tot()
    k.platt_tin_gia = k.platt_doc_hai = (1.0, 0.0)
    k.tau1, k.tau2 = 0.06, 0.68
    k.ten_mo_hinh = "gia"
    return k


def _luat():
    k = KhoLuat()
    k.nap([])
    return k


def test_nguon_tat_thi_chua_doi_chieu_va_ket_qua_chua_day_du():
    kq = pt.phan_tich(_kho(), "Nhận định thử.", _luat(), _BangChungGia(), False)
    assert kq["result_status"] == "INCOMPLETE"
    assert kq["evidence"] == []
    assert kq["details"]["branches"]["evidence"] == "tat"
    assert "đối chiếu bằng chứng" in kq["details"]["ly_do_thieu"]


def test_nguon_chua_cau_hinh_duoc_bao_cho_backend():
    kq = pt.phan_tich(_kho(), "Nhận định thử.", _luat(), _BangChungGia(), None)
    assert kq["result_status"] == "INCOMPLETE"
    assert kq["details"]["branches"]["evidence"] == "chua_cau_hinh"


def test_endpoint_cau_hinh_nguon():
    client = TestClient(main.app)
    try:
        r = client.post("/ai/evidence/config", json={"enabled": False})
        assert r.status_code == 200
        assert r.json() == {"enabled": False}
        assert client.get("/health").json()["evidence_enabled"] is False
        assert client.post("/ai/evidence/config", json={"enabled": True}).json() == {"enabled": True}
        assert client.get("/health").json()["evidence_enabled"] is True
    finally:
        main.cau_hinh_nguon["bat"] = None

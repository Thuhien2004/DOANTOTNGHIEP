"""Kiểm tra xử lý nhánh phát hiện bị lỗi (mục 5.4.3). Dùng mô hình giả, không cần GPU."""
import numpy as np
from app.engine import phan_tich as pt
from app.engine.kho import KhoMoHinh


class _Tot:
    def __init__(self, xs):
        self._xs = np.array(xs)

    def xac_suat(self, van_ban):
        return self._xs


class _Loi:
    def xac_suat(self, van_ban):
        raise RuntimeError("lỗi giả lập")


def _kho(tin_gia, doc_hai):
    k = KhoMoHinh()
    k.tin_gia, k.doc_hai = tin_gia, doc_hai
    k.platt_tin_gia = k.platt_doc_hai = (1.0, 0.0)
    k.tau1, k.tau2 = 0.06, 0.68
    k.ten_mo_hinh = "gia"
    return k


def test_mot_nhanh_loi_van_tra_ket_qua_chua_day_du(monkeypatch):
    monkeypatch.setattr(pt, "giai_thich_nhanh", lambda *a, **k: {"spans": []})
    ket = pt.phan_tich(_kho(_Loi(), _Tot([0.1, 0.8, 0.1])), "văn bản")
    assert ket["result_status"] == "INCOMPLETE"
    assert ket["risk_level"] == "HIGH"
    assert ket["content_type"] == "TOXIC"
    assert ket["details"]["branches"]["fake_news"] == "loi"
    assert ket["details"]["p_fake"] is None


def test_hai_nhanh_loi_thi_chua_the_danh_gia():
    ket = pt.phan_tich(_kho(_Loi(), _Loi()), "văn bản")
    assert ket["result_status"] == "UNASSESSED"
    assert ket["risk_level"] is None
    assert ket["content_type"] == "NONE"
    assert ket["details"]["ly_do"] == "tat_ca_nhanh_loi"


def test_nhanh_loi_khong_duoc_xem_la_day_du():
    ket = pt.phan_tich(_kho(_Loi(), _Tot([0.99, 0.005, 0.005])), "văn bản")
    assert ket["result_status"] == "INCOMPLETE"
    assert ket["details"]["branches"]["fake_news"] == "loi"

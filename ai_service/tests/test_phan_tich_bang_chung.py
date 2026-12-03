"""Kiểm tra tác dụng của đối chiếu bằng chứng lên mức rủi ro và trạng thái kết quả (mục 3.6, 5.4.2)."""
import numpy as np
from app.engine import phan_tich as pt
from app.engine.bang_chung import CHUA_DOI_CHIEU, KHONG_THAY, MAU_THUAN, PHU_HOP
from app.engine.kho import KhoMoHinh
from app.engine.luat import KhoLuat


class _Tot:
    def __init__(self, xs):
        self._xs = np.array(xs)

    def xac_suat(self, van_ban):
        return self._xs


def _kho_thap():
    k = KhoMoHinh()
    k.tin_gia = k.doc_hai = _Tot([0.99, 0.005, 0.005])
    k.platt_tin_gia = k.platt_doc_hai = (1.0, 0.0)
    k.tau1, k.tau2 = 0.06, 0.68
    k.ten_mo_hinh = "gia"
    return k


def _luat_da_nap():
    k = KhoLuat()
    k.nap([])
    return k


class _BangChungGia:
    da_nap = True

    def __init__(self, trang_thai):
        self.trang_thai = trang_thai

    def doi_chieu(self, van_ban):
        bc = []
        if self.trang_thai in (MAU_THUAN, PHU_HOP):
            bc = [{"don_vi": van_ban, "nhan": self.trang_thai, "ket_luan_nli": "x", "url": "http://nguon",
                   "doan": "đoạn " * 100, "diem": 0.9, "xac_suat": None}]
        return {"nguon": "gia", "tau": 0.36, "trang_thai": self.trang_thai, "bang_chung": bc}


def _chay(trang_thai_bc, kho_bc=None):
    return pt.phan_tich(_kho_thap(), "Nhận định thử.", _luat_da_nap(), kho_bc or _BangChungGia(trang_thai_bc))


def test_mau_thuan_nang_mot_muc_va_ket_qua_day_du():
    kq = _chay(MAU_THUAN)
    assert kq["risk_level"] == "MEDIUM"
    assert kq["content_type"] == "FAKE_NEWS"
    assert kq["result_status"] == "COMPLETE"
    assert len(kq["evidence"]) == 1
    assert len(kq["evidence"][0]["snippet"]) <= 300
    assert "mâu thuẫn" in kq["explanation"]


def test_phu_hop_khong_doi_muc():
    kq = _chay(PHU_HOP)
    assert kq["risk_level"] == "LOW"
    assert kq["result_status"] == "COMPLETE"


def test_khong_tim_thay_bang_chung_khong_lam_ket_qua_thieu():
    kq = _chay(KHONG_THAY)
    assert kq["risk_level"] == "LOW"
    assert kq["result_status"] == "COMPLETE"
    assert kq["evidence"] == []
    assert "Không tìm thấy bằng chứng" in kq["explanation"]


def test_chua_nap_bo_doi_chieu_thi_chua_day_du():
    kq = pt.phan_tich(_kho_thap(), "Nhận định thử.", _luat_da_nap(), None)
    assert kq["result_status"] == "INCOMPLETE"
    assert "đối chiếu bằng chứng" in kq["details"]["ly_do_thieu"]
    assert kq["details"]["branches"]["evidence"] == "chua_nap"


def test_chua_doi_chieu_duoc_thi_chua_day_du():
    kq = _chay(CHUA_DOI_CHIEU)
    assert kq["result_status"] == "INCOMPLETE"
    assert kq["details"]["branches"]["evidence"] == "loi"

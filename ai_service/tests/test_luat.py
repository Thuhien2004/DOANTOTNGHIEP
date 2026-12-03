"""Kiểm tra khớp luật mẫu và tác dụng nâng mức (mục 5.4.2). Dùng mô hình giả, không cần GPU."""
import numpy as np
from app.engine import phan_tich as pt
from app.engine.kho import KhoMoHinh
from app.engine.luat import KhoLuat


def _luat(ma, kieu, noi_dung, loai="FAKE_NEWS", muc="HIGH"):
    return {"code": ma, "violation_type": loai, "match_type": kieu, "min_risk": muc, "content": noi_dung}


def _kho_luat(*danh_sach):
    k = KhoLuat()
    k.nap(list(danh_sach))
    return k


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


def test_phrase_khop_tron_tu_va_tra_ve_vi_tri():
    van = "Uống nước này chữa khỏi ung thư sau 3 ngày"
    ket = _kho_luat(_luat("L1", "PHRASE", "chữa khỏi ung thư")).khop(van)
    assert len(ket) == 1
    s = ket[0]["spans"][0]
    assert van[s["start"]:s["end"]] == "chữa khỏi ung thư"


def test_phrase_khong_khop_giua_tu():
    assert _kho_luat(_luat("L1", "PHRASE", "ăn thịt")).khop("ăn thịthà") == []


def test_khong_phan_biet_hoa_thuong():
    assert len(_kho_luat(_luat("L1", "PHRASE", "chữa khỏi ung thư")).khop("CHỮA KHỎI UNG THƯ")) == 1


def test_pattern_cho_trong_toi_da_5_tu():
    k = _kho_luat(_luat("L1", "PATTERN", "uống ... chữa khỏi"))
    assert len(k.khop("uống một hai ba bốn năm chữa khỏi")) == 1
    assert k.khop("uống một hai ba bốn năm sáu chữa khỏi") == []


def test_luat_khong_hop_le_bi_bo_qua():
    k = KhoLuat()
    kq = k.nap([
        _luat("L1", "PATTERN", "..."),
        _luat("L2", "PATTERN", "a ... b ... c ... d ... e"),
        _luat("L3", "PHRASE", "hợp lệ"),
    ])
    assert kq == {"loaded": 1, "skipped": ["L1", "L2"]}


def test_nap_thay_the_toan_bo_danh_sach():
    k = KhoLuat()
    assert not k.da_nap
    k.nap([_luat("L1", "PHRASE", "alpha")])
    k.nap([_luat("L2", "PHRASE", "beta")])
    assert k.khop("alpha") == []
    assert [l["ma"] for l in k.khop("beta")] == ["L2"]


def test_phan_tich_luat_nang_muc_va_tra_luat_khop():
    van = "Uống nước này chữa khỏi ung thư sau 3 ngày"
    kq = pt.phan_tich(_kho_thap(), van, _kho_luat(_luat("L1", "PHRASE", "chữa khỏi ung thư")))
    assert kq["risk_level"] == "HIGH"
    assert kq["content_type"] == "FAKE_NEWS"
    assert kq["matched_rules"] == [{"code": "L1", "content": "chữa khỏi ung thư"}]
    s = kq["spans"][0]
    assert van[s["start"]:s["end"]] == "chữa khỏi ung thư"
    assert "luật mẫu" in kq["explanation"]
    assert kq["details"]["branches"]["rules"] == "ok"


def test_phan_tich_khi_chua_nap_luat():
    kq = pt.phan_tich(_kho_thap(), "văn bản thử", KhoLuat())
    assert kq["risk_level"] == "LOW"
    assert kq["matched_rules"] == []
    assert kq["details"]["branches"]["rules"] == "chua_nap"

"""Kiểm tra LIME chọn đoạn làm tăng điểm (mục 4.8, 5.4.3). Dùng hàm giả, không cần mô hình."""
import numpy as np
from app.engine import giai_thich_van_ban


def test_lime_chon_am_tiet_lam_tang_diem(monkeypatch):
    def gia_xac_suat(clf, texts):
        return np.array([[0.0, 0.9 if "xấu" in t else 0.05, 0.05] for t in texts])

    monkeypatch.setattr(giai_thich_van_ban, "_xac_suat_lo", gia_xac_suat)
    van = "hôm nay trời đẹp xấu quá"
    ket = giai_thich_van_ban.giai_thich_nhanh(None, van, True, (1.0, 0.0))
    doan = [van[s["start"]:s["end"]] for s in ket["spans"]]
    assert "xấu" in doan

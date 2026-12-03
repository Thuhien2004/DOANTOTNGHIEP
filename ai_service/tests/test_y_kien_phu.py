"""Kiểm thử nhánh ý kiến phụ từ mô hình ngoài (mặc định tắt; chỉ nâng Thấp lên Trung bình; lỗi không làm hỏng phân tích)."""
from pathlib import Path

from app.engine import gemini
from app.engine import phan_tich as pt
from app.engine.bang_chung import KHONG_THAY, PHU_HOP
from app.engine.gemini import YKienPhu

from tests.test_phan_tich_bang_chung import _BangChungGia, _kho_thap, _luat_da_nap

VAN_BAN = "Nhà trường thông báo sẽ tăng học phí gấp ba từ học kỳ tới và không cho sinh viên phản đối."


class _GiaY:
    def __init__(self, ket_qua):
        self.ket_qua, self.so_lan = ket_qua, 0

    def hoi(self, van_ban):
        self.so_lan += 1
        return self.ket_qua


def _chay(y, trang_thai=KHONG_THAY):
    return pt.phan_tich(_kho_thap(), VAN_BAN, _luat_da_nap(), _BangChungGia(trang_thai), True, y)


def test_khong_co_nhanh_phu_thi_giu_nguyen():
    kq = _chay(None)
    assert kq["risk_level"] == "LOW" and kq["details"]["y_kien_ngoai"] is None


def test_cao_nang_thap_len_trung_binh_va_ly_do_vao_giai_thich():
    y = _GiaY({"risk": "HIGH", "reason": "Khẳng định ảnh hưởng quyền lợi nhưng không dẫn nguồn."})
    kq = _chay(y)
    assert kq["risk_level"] == "MEDIUM" and kq["content_type"] == "FAKE_NEWS"
    assert "không dẫn nguồn" in kq["explanation"] and y.so_lan == 1
    assert "Gemini" not in (kq["explanation"] or "")  # không gắn nhãn tên mô hình


def test_trung_binh_hoac_thap_khong_nang_muc():
    for r in ("LOW", "MEDIUM"):
        assert _chay(_GiaY({"risk": r, "reason": "x"}))["risk_level"] == "LOW"


def test_bai_da_duoc_nguon_chinh_thong_xac_nhan_thi_khong_hoi():
    y = _GiaY({"risk": "HIGH", "reason": "x"})
    kq = _chay(y, PHU_HOP)
    assert kq["risk_level"] == "LOW" and y.so_lan == 0


def test_khong_ha_muc():
    # đã Trung bình/Cao thì không hỏi và không đổi
    y = _GiaY({"risk": "LOW", "reason": "x"})
    kq = pt.phan_tich(_kho_thap(), VAN_BAN, _luat_da_nap(), _BangChungGia(KHONG_THAY), True, y)
    assert kq["risk_level"] == "LOW"


def test_tat_mac_dinh_va_khong_khoa_thi_khong_bat_duoc(tmp_path: Path):
    tep = tmp_path / "cfg.json"
    assert not YKienPhu("khoa", tep=tep).bat
    y = YKienPhu("", tep=tep)
    y.dat(True)
    assert not y.bat  # không có khóa thì bật cũng không hoạt động
    assert YKienPhu("khoa", tep=tep).bat  # trạng thái được lưu và đọc lại


def test_khong_hoi_khi_tat_hoac_van_ban_ngan(tmp_path: Path, monkeypatch):
    goi = []
    monkeypatch.setattr(gemini, "hoi", lambda *a, **k: goi.append(1) or {"risk": "HIGH"})
    y = YKienPhu("khoa", tep=tmp_path / "c.json")
    assert y.hoi(VAN_BAN) is None  # tắt
    y.dat(True)
    assert y.hoi("quá ngắn") is None and goi == []


def test_loi_khong_lam_hong_va_khong_luu_dem(tmp_path: Path, monkeypatch):
    chuoi = [RuntimeError("hết hạn mức"), {"risk": "HIGH", "reason": "x"}]

    def gia(*a, **k):
        v = chuoi.pop(0)
        if isinstance(v, Exception):
            raise v
        return v
    monkeypatch.setattr(gemini, "hoi", gia)
    y = YKienPhu("khoa", tep=tmp_path / "c.json")
    y.dat(True)
    assert y.hoi(VAN_BAN) is None  # lỗi: trả None
    assert y.hoi(VAN_BAN)["risk"] == "HIGH"  # lỗi không bị lưu đệm nên lần sau thử lại được
    assert y.hoi(VAN_BAN)["risk"] == "HIGH" and not chuoi  # lần ba lấy từ bộ đệm, không gọi thêm

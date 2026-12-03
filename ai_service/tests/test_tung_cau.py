"""Phân tích từng câu cho văn bản nhiều câu (tin nửa thật nửa giả): tách câu, gộp điểm cách A2, trạng thái từng câu, tích hợp vào pipeline."""
import numpy as np
from app.engine import phan_tich as pt
from app.engine import tung_cau as tc
from app.engine.bang_chung import CHUA_DOI_CHIEU, KHONG_THAY, MAU_THUAN, PHU_HOP, doi_chieu_cac_don_vi
from app.engine.kho import KhoMoHinh
from app.engine.luat import KhoLuat

TAU1, TAU2 = 0.06, 0.68
THAT_1 = "Nhà trường thông báo gia hạn nộp học phí học kỳ một năm học này."
GIA = "Nhà trường sẽ miễn toàn bộ học phí BỊA cho mọi sinh viên ngay lập tức."
THAT_2 = "Sinh viên được nghỉ học ngày lễ theo quy định chung của nhà nước."
HON_HOP = f"{THAT_1} {GIA} {THAT_2}"


# ---------- tách câu ----------
def test_cac_cau_co_vi_tri_khop_van_ban_goc():
    van_ban = f"  {THAT_1}   {GIA}\n{THAT_2}  "
    cau = tc.cac_cau_co_vi_tri(van_ban)
    assert [c["text"] for c in cau] == [THAT_1, GIA, THAT_2]
    assert all(van_ban[c["start"]:c["end"]] == c["text"] for c in cau)


def test_bo_cau_qua_ngan_va_gioi_han_so_cau():
    assert [c["text"] for c in tc.cac_cau_co_vi_tri(f"Ừ. Được thôi. {THAT_1}")] == [THAT_1]
    nhieu = " ".join(f"Đây là câu khẳng định số {i} của văn bản dài." for i in range(40))
    assert len(tc.cac_cau_co_vi_tri(nhieu)) == tc.SO_CAU_TOI_DA
    assert tc.cac_cau_co_vi_tri("") == []


# ---------- gộp điểm cách A2 ----------
def test_gop_diem_chi_nang_khi_ca_doan_da_dat_tau1():
    assert tc.gop_diem_tin_gia(0.1, [0.02, 0.9, 0.03], TAU1) == 0.9  # cả đoạn đã có tín hiệu: câu cao nhất nâng lên
    assert tc.gop_diem_tin_gia(0.02, [0.02, 0.9, 0.03], TAU1) == 0.02  # đoạn sạch: một câu nhiễu không tự nâng
    assert tc.gop_diem_tin_gia(0.5, [0.02, 0.1], TAU1) == 0.5  # không bao giờ hạ điểm cả đoạn
    assert tc.gop_diem_tin_gia(None, [0.9], TAU1) is None
    assert tc.gop_diem_tin_gia(0.2, [None, None], TAU1) == 0.2


# ---------- trạng thái từng câu ----------
def test_trang_thai_cau():
    assert tc.trang_thai_cau("HIGH", None) == ("SUSPECT", "HIGH")
    assert tc.trang_thai_cau("HIGH", PHU_HOP) == ("SUSPECT", "HIGH")  # văn phong tin giả rõ rệt: vẫn nghi vấn dù có nguồn phù hợp
    assert tc.trang_thai_cau("MEDIUM", KHONG_THAY) == ("SUSPECT", "MEDIUM")
    assert tc.trang_thai_cau("MEDIUM", PHU_HOP) == ("SUPPORTED", "MEDIUM")
    assert tc.trang_thai_cau("LOW", PHU_HOP) == ("SUPPORTED", "LOW")
    assert tc.trang_thai_cau("LOW", KHONG_THAY) == ("UNVERIFIED", "LOW")
    assert tc.trang_thai_cau("LOW", None) == ("UNVERIFIED", "LOW")
    assert tc.trang_thai_cau("LOW", MAU_THUAN) == ("CONTRADICTED", "MEDIUM")  # mâu thuẫn nâng một mức
    assert tc.trang_thai_cau("HIGH", MAU_THUAN) == ("CONTRADICTED", "HIGH")


# ---------- đối chiếu theo đơn vị cho trước ----------
class _Nguon:
    ten = "gia"

    def tim(self, don_vi):
        return [{"diem": 0.9, "doan": f"đoạn nguồn {u}", "url": f"http://n/{i}"} if "khớp" in u else {"diem": 0.01, "doan": "x", "url": "http://x"}
                for i, u in enumerate(don_vi)]


class _Nli:
    def du_doan(self, cap):
        return np.array([[0.9, 0.05, 0.05]] * len(cap), dtype=np.float32)  # Supported


def test_doi_chieu_cac_don_vi_ra_ket_qua_theo_tung_don_vi():
    kq = doi_chieu_cac_don_vi(["câu khớp nguồn chính thức của nhà trường", "câu lạ hoắc"], _Nguon(), _Nli(), 0.36)
    assert [b["nhan"] for b in kq["bang_chung"]] == [PHU_HOP, KHONG_THAY]
    assert kq["trang_thai"] == PHU_HOP and kq["bang_chung"][0]["url"] == "http://n/0" and kq["bang_chung"][1]["url"] is None


# ---------- tích hợp vào pipeline ----------
class _TheoCau:
    """Mô hình tin giả giả lập: câu có "BỊA" điểm cao; văn bản dài có "BỊA" (cả đoạn) chỉ điểm trung bình (bị pha loãng);
    câu có "NHIỄU" điểm khá cao nhưng cả đoạn chứa nó vẫn sạch."""

    def xac_suat(self, van_ban):
        dai = len(van_ban.split()) > 20
        if "BỊA" in van_ban:
            return np.array([0.9, 0.1]) if dai else np.array([0.0, 1.0])
        if "NHIỄU" in van_ban and not dai:
            return np.array([0.3, 0.7])
        return np.array([0.99, 0.01])


def _kho():
    k = KhoMoHinh()
    k.tin_gia = _TheoCau()

    class _Doc:
        def xac_suat(self, van_ban):
            return np.array([0.99, 0.005, 0.005])
    k.doc_hai = _Doc()
    k.platt_tin_gia = k.platt_doc_hai = (1.0, 0.0)
    k.tau1, k.tau2 = TAU1, TAU2
    k.ten_mo_hinh = "gia"
    return k


def _luat():
    k = KhoLuat()
    k.nap([])
    return k


class _BangChung:
    da_nap = True

    def doi_chieu(self, van_ban):
        return {"nguon": "g", "tau": 0.36, "trang_thai": PHU_HOP, "bang_chung": [
            {"don_vi": van_ban, "nhan": PHU_HOP, "ket_luan_nli": "x", "url": "https://tnut.edu.vn/a", "doan": "đoạn", "diem": 0.9, "xac_suat": None}]}

    def doi_chieu_cac_cau(self, cau):
        return {"nguon": "g", "tau": 0.36, "trang_thai": PHU_HOP, "bang_chung": [
            {"don_vi": c, "nhan": PHU_HOP if "gia hạn" in c else KHONG_THAY, "ket_luan_nli": "x",
             "url": "https://tnut.edu.vn/a" if "gia hạn" in c else None, "doan": "đoạn thật", "diem": 0.9, "xac_suat": None} for c in cau]}

    def ten_nguon(self, url):
        return "Trường ĐH Kỹ thuật Công nghiệp Thái Nguyên"


def test_tin_nua_that_nua_gia_len_muc_cao_va_chi_ro_tung_cau():
    kq = pt.phan_tich(_kho(), HON_HOP, _luat(), _BangChung())
    assert kq["risk_level"] == "HIGH" and kq["content_type"] == "FAKE_NEWS"  # cả đoạn chỉ ra Trung bình, câu bịa nâng lên Cao
    assert kq["details"]["p_fake_doan"] < TAU2 <= kq["details"]["p_fake"] and kq["details"]["p_fake_cau_cao_nhat"] > 0.99
    c = kq["claims"]
    assert [x["status"] for x in c] == ["SUPPORTED", "SUSPECT", "UNVERIFIED"]
    assert [x["level"] for x in c] == ["LOW", "HIGH", "LOW"]
    assert c[0]["evidence"]["source"] == "https://tnut.edu.vn/a" and c[0]["evidence"]["source_name"].startswith("Trường")
    assert c[1]["evidence"]["label"] == KHONG_THAY and c[1]["evidence"]["source"] is None
    assert all(HON_HOP[x["start"]:x["end"]] == x["text"] for x in c)
    assert "1 câu nghi vấn" in kq["explanation"] and "1 câu khớp nguồn" in kq["explanation"]
    assert "phù hợp" not in kq["explanation"]  # không nói "phù hợp" chung cho cả đoạn có câu bịa


def test_mot_cau_nhieu_khong_nang_doan_sach():
    van_ban = f"{THAT_1} Câu này có NHIỄU nhưng vẫn là một câu bình thường thôi. {THAT_2} Cảm ơn mọi người đã đọc."
    kq = pt.phan_tich(_kho(), van_ban, _luat(), _BangChung())
    assert kq["risk_level"] == "LOW" and kq["details"]["p_fake"] == kq["details"]["p_fake_doan"]  # cách A2: đoạn sạch giữ nguyên
    assert len(kq["claims"]) == 4


def test_mot_cau_thi_khong_co_phan_tich_tung_cau():
    kq = pt.phan_tich(_kho(), GIA, _luat(), _BangChung())
    assert kq["claims"] == [] and kq["details"]["p_fake_cau_cao_nhat"] is None


def test_khong_co_bang_chung_thi_cau_chua_doi_chieu_va_pipeline_van_chay():
    kq = pt.phan_tich(_kho(), HON_HOP, _luat(), None)
    assert kq["risk_level"] == "HIGH" and [c["status"] for c in kq["claims"]] == ["UNVERIFIED", "SUSPECT", "UNVERIFIED"]
    assert {c["evidence"]["label"] for c in kq["claims"]} == {CHUA_DOI_CHIEU}


def test_loi_khi_phan_tich_tung_cau_giu_ket_qua_theo_ca_doan(monkeypatch):
    def hong(*a, **k):
        raise RuntimeError("lỗi giả")
    monkeypatch.setattr(pt, "phan_tich_tung_cau", hong)
    kq = pt.phan_tich(_kho(), HON_HOP, _luat(), _BangChung())
    assert kq["risk_level"] == "MEDIUM" and kq["claims"] == []  # đúng như trước khi có tính năng này


def test_dung_lai_bang_chung_da_co_cua_van_ban_dai_khong_doi_chieu_lai():
    class _KhongGoi:
        da_nap = True

        def doi_chieu_cac_cau(self, cau):
            raise AssertionError("bằng chứng từng câu đã có sẵn, không được đối chiếu lại")
    san = [{"don_vi": THAT_1, "nhan": PHU_HOP, "url": "https://tnut.edu.vn/a", "doan": "đoạn"},
           {"don_vi": GIA, "nhan": KHONG_THAY, "url": None, "doan": None},
           {"don_vi": THAT_2, "nhan": KHONG_THAY, "url": None, "doan": None}]
    kq = tc.phan_tich_tung_cau(_kho(), _KhongGoi(), HON_HOP, True, san)
    assert [c["status"] for c in kq["claims"]] == ["SUPPORTED", "SUSPECT", "UNVERIFIED"]
    assert kq["claims"][0]["evidence"]["source"] == "https://tnut.edu.vn/a"


def test_chi_doi_chieu_nhung_cau_chua_co_bang_chung():
    da_goi = []

    class _Chi:
        da_nap = True

        def doi_chieu_cac_cau(self, cau):
            da_goi.append(list(cau))
            return {"trang_thai": KHONG_THAY, "bang_chung": [{"don_vi": c, "nhan": KHONG_THAY, "url": None, "doan": None} for c in cau]}
    san = [{"don_vi": THAT_1, "nhan": PHU_HOP, "url": "https://tnut.edu.vn/a", "doan": "đoạn"}]
    tc.phan_tich_tung_cau(_kho(), _Chi(), HON_HOP, True, san)
    assert da_goi == [[GIA, THAT_2]]  # câu đã có bằng chứng thì không gửi đi nữa

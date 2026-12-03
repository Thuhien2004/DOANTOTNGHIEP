"""Kiểm tra logic đối chiếu bằng chứng (mục 5.4.2). Phần logic dùng nguồn và NLI giả, không cần GPU;
một test dựng chỉ mục thật sẽ bị bỏ qua nếu chưa có dữ liệu ViFactCheck trong data/raw/vifactcheck_data."""
import numpy as np
import pytest
from app.config import get_settings
from app.engine import bang_chung as bc

DON_VI = "Trường tổ chức hội nghị khoa học quốc tế vào tháng mười năm nay"
DOAN_NGUON = "Trường tổ chức hội nghị khoa học quốc tế tại Thái Nguyên với nhiều đại biểu"


class _NguonGia:
    ten = "gia"

    def __init__(self, diem, loi=None):
        self.diem, self.loi = diem, loi

    def tim(self, truy_van):
        if self.loi:
            raise self.loi
        return [{"url": "http://x", "doan": DOAN_NGUON, "diem": self.diem} for _ in truy_van]


class _NliGia:
    def __init__(self, xs):
        self.xs = np.array(xs, dtype=np.float32)
        self.da_goi = 0

    def du_doan(self, cap):
        self.da_goi += 1
        return np.tile(self.xs, (len(cap), 1))


def test_gop_uu_tien_mau_thuan():
    assert bc.gop([bc.KHONG_THAY, bc.PHU_HOP, bc.MAU_THUAN]) == bc.MAU_THUAN
    assert bc.gop([bc.PHU_HOP, bc.KHONG_THAY]) == bc.PHU_HOP
    assert bc.gop([bc.KHONG_THAY]) == bc.KHONG_THAY


def test_doi_chieu_mau_thuan():
    kq = bc.doi_chieu(DON_VI, _NguonGia(0.9), _NliGia([0.1, 0.8, 0.1]), 0.36)
    assert kq["trang_thai"] == bc.MAU_THUAN
    assert kq["bang_chung"][0]["ket_luan_nli"] == "Refuted"


def test_diem_thap_thi_khong_tim_thay_va_khong_chay_nli():
    nli = _NliGia([0.1, 0.8, 0.1])
    kq = bc.doi_chieu(DON_VI, _NguonGia(0.2), nli, 0.36)
    assert kq["trang_thai"] == bc.KHONG_THAY
    assert nli.da_goi == 0


def test_nguon_loi_thi_chua_doi_chieu_duoc():
    kq = bc.doi_chieu(DON_VI, _NguonGia(0.9, loi=RuntimeError("tắt")), _NliGia([1, 0, 0]), 0.36)
    assert kq["trang_thai"] == bc.CHUA_DOI_CHIEU
    assert kq["bang_chung"] == []


def test_van_ban_rong_thi_chua_doi_chieu_duoc():
    assert bc.doi_chieu("   ", _NguonGia(0.9), _NliGia([1, 0, 0]), 0.36)["trang_thai"] == bc.CHUA_DOI_CHIEU


def test_van_ban_dai_duoc_tach_cau():
    assert len(bc.tach_don_vi("Câu một có vài từ. " * 30)) == 30
    assert len(bc.tach_don_vi("Câu ngắn thôi.")) == 1


def test_chi_muc_bm25_that_truy_hoi_dung_chu_de():
    s = get_settings()
    thu_muc = s.thu_muc_du_lieu_vfc()
    if not all((thu_muc / f"{t}.csv").exists() for t in ("train", "dev", "test")):
        pytest.skip("Chưa có dữ liệu ViFactCheck trong data/raw/vifactcheck_data")
    chi_muc = bc.ChiMucBM25(thu_muc, s.thu_muc_ket_qua())
    assert chi_muc.so_doan == 19032
    kq = chi_muc.tim(["Cục Điện ảnh tổ chức lễ kỷ niệm 70 năm điện ảnh cách mạng Việt Nam"])[0]
    assert 0.0 < kq["diem"] <= 1.0
    assert "điện ảnh" in kq["doan"].lower()


def test_cau_qua_ngan_khong_duoc_doi_chieu_du_diem_cao():
    # lời chửi 3 từ: BM25 chuẩn hóa dễ vượt ngưỡng, nhưng không phải khẳng định để đối chiếu và không được gọi NLI
    nli = _NliGia([0.1, 0.8, 0.1])
    kq = bc.doi_chieu("địt mẹ mày", _NguonGia(0.95), nli, 0.36)
    assert kq["trang_thai"] == bc.KHONG_THAY and nli.da_goi == 0 and kq["bang_chung"][0]["url"] is None


def test_chi_trung_tu_thong_dung_khong_duoc_doi_chieu():
    class _Nguon:
        ten = "gia"

        def tim(self, truy_van):
            return [{"url": "http://x", "doan": "Cấm người chơi rap xưng hô mày tao là quá cứng nhắc", "diem": 0.9} for _ in truy_van]
    nli = _NliGia([0.1, 0.8, 0.1])
    kq = bc.doi_chieu("Mày làm tao bực quá đi mất thôi nhé", _Nguon(), nli, 0.36)
    assert kq["trang_thai"] == bc.KHONG_THAY and nli.da_goi == 0


def test_co_the_doi_chieu():
    assert bc.co_the_doi_chieu(DON_VI, DOAN_NGUON)
    assert not bc.co_the_doi_chieu("địt mẹ mày", "địt mẹ mày")
    assert not bc.co_the_doi_chieu(DON_VI, "Bài viết hoàn toàn khác về thời tiết hôm nay")


@pytest.mark.parametrize("don_vi", [DOAN_NGUON, DOAN_NGUON.upper() + " .", "  " + DOAN_NGUON + "!"])
def test_cau_chep_nguyen_van_khong_bi_gan_mau_thuan(don_vi):
    kq = bc.doi_chieu(don_vi, _NguonGia(0.9), _NliGia([0.1, 0.8, 0.1]), 0.36)
    assert kq["trang_thai"] == bc.PHU_HOP
    assert kq["bang_chung"][0]["trich_nguyen_van"] is True
    assert kq["bang_chung"][0]["ket_luan_nli"] == "Refuted"  # vẫn giữ kết luận gốc của mô hình để truy vết


@pytest.mark.parametrize("don_vi, doan", [
    ("Học phí học kỳ một là 500 nghìn đồng.", "Học phí học kỳ một là 600 nghìn đồng."),  # đổi số
    ("Trường cho toàn bộ sinh viên nghỉ học.", "Tin đồn trường cho toàn bộ sinh viên nghỉ học là sai."),  # chỉ là chuỗi con
    ("Trường cho sinh viên nghỉ học tuần sau.", "Trường không cho sinh viên nghỉ học tuần sau."),  # thêm phủ định
    ("Câu này có thật trong bài. Câu bịa thêm vào đây.", "Câu này có thật trong bài. Câu khác của bài."),  # chỉ một phần
])
def test_cau_bi_sua_van_giu_mau_thuan(don_vi, doan):
    assert not bc.la_trich_nguyen_van(don_vi, doan)


def test_nguyen_van_mot_cau_trong_doan_nhieu_cau():
    doan = "Phiên tòa mở sáng nay. Đến tháng 4/2026, Thìn hoạt động trở lại. Cơ quan điều tra đang làm rõ."
    assert bc.la_trich_nguyen_van("Đến tháng 4/2026, Thìn hoạt động trở lại.", doan)

"""Kiểm thử chia bài dài thành đoạn, gộp kết quả và khôi phục dấu tiếng Việt."""
import pytest
from app.ai_client import client as ai_client
from app.core.gioi_han import dat_lai
from app.main import app
from app.services import kiem_tra_van_ban, phan_doan, phuc_hoi_dau
from fastapi.testclient import TestClient

client = TestClient(app)


# ---- chia đoạn ----
def test_chia_doan_phu_kin_va_khong_vuot_gioi_han():
    van_ban = ("Câu thứ nhất của bài. " * 50 + "\n") * 20
    khoang = phan_doan.chia_doan(van_ban, 1000)
    assert khoang[0][0] == 0 and khoang[-1][1] == len(van_ban)
    assert all(b - a <= 1000 for a, b in khoang)
    assert all(khoang[i][1] == khoang[i + 1][0] for i in range(len(khoang) - 1))
    assert "".join(van_ban[a:b] for a, b in khoang) == van_ban


def test_chia_doan_uu_tien_cat_cuoi_cau():
    khoang = phan_doan.chia_doan("Một câu khá dài ở đây. " * 100, 500)
    assert all(("Một câu khá dài ở đây. " * 100)[a:b].rstrip().endswith(".") for a, b in khoang[:-1])


def test_chia_doan_ngan_khong_chia():
    assert phan_doan.chia_doan("ngắn", 1000) == [(0, 4)]


def _kq(muc, loai="NONE", trang_thai="COMPLETE", spans=(), luat=(), bc=()):
    return {"risk_level": muc, "content_type": loai, "result_status": trang_thai, "details": {"ly_do_thieu": []},
            "spans": list(spans), "matched_rules": list(luat), "evidence": list(bc), "explanation": "gt"}


def test_gop_lay_muc_cao_nhat_va_dich_vi_tri_span():
    kq = [_kq("LOW"), _kq("HIGH", "FAKE_NEWS", spans=[{"start": 5, "end": 9}], luat=[{"code": "L1", "content": "x"}]),
          _kq("MEDIUM", "TOXIC", "INCOMPLETE", spans=[{"start": 1, "end": 2}], luat=[{"code": "L1", "content": "x"}])]
    r = phan_doan.gop(kq, [(0, 100), (100, 200), (200, 300)])
    assert r["risk_level"] == "HIGH"
    assert r["content_type"] == "BOTH"  # đoạn 2 tin giả + đoạn 3 độc hại
    assert r["result_status"] == "INCOMPLETE"
    assert r["spans"] == [{"start": 105, "end": 109}, {"start": 201, "end": 202}]
    assert len(r["matched_rules"]) == 1  # loại trùng
    assert r["details"]["so_doan"] == 3 and len(r["details"]["cac_doan"]) == 3


def test_gop_tat_ca_chua_danh_gia():
    kq = [_kq(None, "NONE", "UNASSESSED"), _kq(None, "NONE", "UNASSESSED")]
    r = phan_doan.gop(kq, [(0, 10), (10, 20)])
    assert r["risk_level"] is None and r["result_status"] == "UNASSESSED"


# ---- khôi phục dấu ----
def test_bo_dau():
    assert phuc_hoi_dau.bo_dau("Thủ tướng Đặng Văn") == "Thu tuong Dang Van"


def test_khoi_phuc_dau_cau_thong_dung():
    ra, ti_le = phuc_hoi_dau.khoi_phuc("Thu tuong Chinh phu chuc mung cac don vi san xuat truyen hinh")
    assert ra == "Thủ tướng Chính phủ chúc mừng các đơn vị sản xuất truyền hình"
    assert ti_le > 0.9


def test_khoi_phuc_giu_do_dai_dau_cau_va_chu_hoa():
    goc = "Bo Y te thong bao: ngay mai co mua lon!\nHa Noi tiep tuc nong."
    ra, _ = phuc_hoi_dau.khoi_phuc(goc)
    assert len(ra) == len(goc)
    assert ra.startswith("Bộ Y tế thông báo") and ra[ra.index("\n")] == "\n" and "Hà Nội" in ra


def test_tu_la_giu_nguyen():
    ra, ti_le = phuc_hoi_dau.khoi_phuc("zxqv wvut")
    assert ra == "zxqv wvut" and ti_le == 0


def test_teen_code():
    assert phuc_hoi_dau.mo_rong_teen_code("ko biet vs ai") == "không biet với ai"
    assert phuc_hoi_dau.mo_rong_teen_code("Dc roi") == "Được roi"
    assert phuc_hoi_dau.mo_rong_teen_code("vnexpress") == "vnexpress"  # chỉ thay khi là từ riêng


def test_chuan_hoa_van_ban_co_dau_giu_nguyen():
    vb = "Đây là một văn bản tiếng Việt có dấu."
    assert kiem_tra_van_ban.chuan_hoa_dau_vao(vb) == (vb, False)


def test_chuan_hoa_van_ban_khong_dau():
    ra, doi = kiem_tra_van_ban.chuan_hoa_dau_vao("Thu tuong Chinh phu chuc mung cac don vi san xuat truyen hinh")
    assert doi and ra.startswith("Thủ tướng")


def test_tieng_anh_van_bi_tu_choi():
    with pytest.raises(Exception) as e:
        kiem_tra_van_ban.chuan_hoa_dau_vao("This is an English sentence about the weather today.")
    assert e.value.status_code == 422


# ---- qua API ----
@pytest.fixture
def gia_ai(monkeypatch):
    dat_lai()
    goi = []

    def phan_tich(van_ban):
        goi.append(van_ban)
        return {"risk_level": "HIGH" if "nguy" in van_ban else "LOW", "content_type": "FAKE_NEWS" if "nguy" in van_ban else "NONE",
                "result_status": "COMPLETE", "details": {}, "spans": [{"start": 0, "end": 3}]}

    monkeypatch.setattr(ai_client, "phan_tich", phan_tich)
    yield goi
    dat_lai()


def test_api_bai_dai_chia_doan(gia_ai):
    van_ban = ("Đoạn bình thường của bài báo. " * 140 + "\n") * 2 + "Nội dung nguy hiểm ở cuối bài. " * 20
    assert len(van_ban) > 4000
    r = client.post("/api/analyze/text", json={"text": van_ban})
    assert r.status_code == 200
    d = r.json()
    assert len(gia_ai) >= 2 and all(len(x) <= 4000 for x in gia_ai)
    assert d["risk_level"] == "HIGH"
    assert d["text"] == van_ban  # văn bản gốc không bị đổi
    assert max(s["start"] for s in d["spans"]) > 4000  # span của đoạn sau đã được dịch vị trí


def test_api_khong_dau_duoc_khoi_phuc(gia_ai):
    r = client.post("/api/analyze/text", json={"text": "Thu tuong Chinh phu chuc mung cac don vi san xuat truyen hinh"})
    assert r.status_code == 200
    d = r.json()
    assert d["text"].startswith("Thủ tướng") and d["original_text"].startswith("Thu tuong")
    assert gia_ai[0].startswith("Thủ tướng")


def test_api_co_dau_khong_co_original_text(gia_ai):
    d = client.post("/api/analyze/text", json={"text": "Văn bản tiếng Việt có dấu."}).json()
    assert d["original_text"] is None

"""Dòng thông báo về nguồn chính thức của trường: khi nào hiện, và có mặt ở cả ba đường trả kết quả."""
import pytest
from app.ai_client import client as ai_client
from app.core.db import SessionLocal
from app.core.gioi_han import dat_lai
from app.main import app
from app.models.check_history import CheckHistory
from app.services import chia_se_service, user_service
from app.services import thong_bao_truong as tb
from fastapi.testclient import TestClient

from tests import ho_tro

client = TestClient(app)
BAI_TRUONG = {"source": "https://tnut.edu.vn/thong-bao-gia-han-hoc-phi-dz25365.html",
              "snippet": "[Trường ĐH Kỹ thuật Công nghiệp Thái Nguyên (tnut.edu.vn)] Thông báo gia hạn nộp học phí"}
BAI_BAO = {"source": "https://vnexpress.net/bai-bao", "snippet": "[VnExpress] ..."}


@pytest.mark.parametrize("van_ban", [
    "Nhà trường thông báo miễn toàn bộ học phí học kỳ 1 cho tất cả sinh viên.",
    "Trường cho sinh viên nghỉ học ngày 24/11/2026 nhân Ngày Văn hóa Việt Nam.",
    "TNUT thông báo điểm chuẩn tuyển sinh năm 2027 đã có.",
    "Phòng đào tạo vừa báo sinh viên thi lại vào tuần sau.",
    "Nghe nói Đại học Kỹ thuật Công nghiệp cho nghỉ cả tuần.",
])
def test_nhan_ra_tin_ve_truong(van_ban):
    assert tb.lien_quan_truong(van_ban)


@pytest.mark.parametrize("van_ban", [
    "Hôm nay tôi nấu cơm với cá kho và canh chua cho cả nhà ăn tối.",
    "Thị trường chứng khoán giảm mạnh, nhiều sinh viên mới ra trường khó xin việc.",
    "Trong trường hợp thiên tai, sinh viên cần chú ý an toàn.",
    "Nhà trường thông báo họp phụ huynh.",  # có nhắc nhà trường nhưng không có chủ đề của sinh viên
    "Môi trường làm việc tốt giúp tăng năng suất.",
])
def test_khong_nhan_nham_tin_khong_lien_quan(van_ban):
    assert not tb.lien_quan_truong(van_ban)


def test_found_khi_bang_chung_co_bai_cua_truong():
    n = tb.tao("Gia hạn học phí học kỳ 1", [BAI_BAO, BAI_TRUONG], "COMPLETE")
    assert n["status"] == "FOUND" and n["sources"] == [BAI_TRUONG["source"]] and n["site"] == "https://tnut.edu.vn"
    assert tb.tao("không nhắc trường", [BAI_TRUONG], "INCOMPLETE")["status"] == "FOUND"  # có bài của trường thì luôn báo


def test_khong_coi_ten_mien_gia_la_bai_cua_truong():
    gia = [{"source": "https://tnut.edu.vn.xau.com/a"}, {"source": "https://khong-phai-tnut.edu.vn/a"}, {"source": "javascript:alert(1)"},
           {"source": "http://[::1"}, {"snippet": "thiếu source"}]
    assert tb.tao("Tin thường", gia, "COMPLETE") is None
    assert tb.tao("x", [{"source": "https://www.tnut.edu.vn/a"}, {"source": "https://admission.tnut.edu.vn/thong-bao/x"}], "COMPLETE")["status"] == "FOUND"


def test_not_found_chi_khi_la_tin_ve_truong_va_da_doi_chieu_xong():
    van_ban = "Nhà trường thông báo miễn toàn bộ học phí học kỳ 1 cho tất cả sinh viên."
    n = tb.tao(van_ban, [BAI_BAO], "COMPLETE")
    assert n["status"] == "NOT_FOUND" and "tnut.edu.vn" in n["message"] and "không có nghĩa tin là sai" in n["message"] and n["sources"] == []
    assert tb.tao(van_ban, [], "INCOMPLETE") is None  # chưa đối chiếu xong: không kết luận "chưa tìm thấy"
    assert tb.tao(van_ban, [], "UNASSESSED") is None
    assert tb.tao("Hôm nay trời đẹp", [], "COMPLETE") is None


def _ai(van_ban_bang_chung, trang_thai="COMPLETE"):
    return {"risk_level": "LOW", "content_type": "NONE", "result_status": trang_thai, "details": {}, "evidence": van_ban_bang_chung}


@pytest.fixture(autouse=True)
def lam_moi():
    dat_lai()
    yield
    dat_lai()


def test_endpoint_kiem_tra_tra_ve_dong_thong_bao(monkeypatch):
    van_ban = "Nhà trường thông báo miễn toàn bộ học phí học kỳ 1 cho tất cả sinh viên."
    monkeypatch.setattr(ai_client, "phan_tich", lambda t: _ai([]))
    d = client.post("/api/analyze/text", json={"text": van_ban}).json()
    assert d["school_notice"]["status"] == "NOT_FOUND"
    monkeypatch.setattr(ai_client, "phan_tich", lambda t: _ai([BAI_TRUONG]))
    assert client.post("/api/analyze/text", json={"text": van_ban}).json()["school_notice"]["status"] == "FOUND"
    assert client.post("/api/analyze/text", json={"text": "Hôm nay trời đẹp."}).json()["school_notice"]["status"] == "FOUND"  # bằng chứng có bài trường
    monkeypatch.setattr(ai_client, "phan_tich", lambda t: _ai([]))
    assert client.post("/api/analyze/text", json={"text": "Hôm nay trời đẹp."}).json()["school_notice"] is None


def test_ket_qua_da_luu_va_trang_chia_se_cung_co_dong_thong_bao(mo_hinh_thu):
    u = ho_tro.tao_user()
    mv = mo_hinh_thu["mv"]
    van_ban = "Nhà trường thông báo miễn toàn bộ học phí học kỳ 1 cho tất cả sinh viên."
    hid = ho_tro.tao_luot(u.user_id, mv, van_ban=van_ban, muc="LOW", p=0.02, loai="NONE")
    try:
        with SessionLocal() as db:
            assert user_service.ket_qua(db, u.user_id, hid).school_notice["status"] == "NOT_FOUND"
            c = chia_se_service.tao(db, u.user_id, hid, True)
            kq = chia_se_service.xem_cong_khai(db, c.token)
            assert kq["school_notice"]["status"] == "NOT_FOUND" and kq["text"] is None  # vẫn ẩn văn bản gốc
            luot = db.get(CheckHistory, hid)
            luot.details = '{"evidence": [{"source": "https://tnut.edu.vn/a-dz1.html", "snippet": "x"}]}'
            db.commit()
            assert user_service.ket_qua(db, u.user_id, hid).school_notice["status"] == "FOUND"
    finally:
        with SessionLocal() as db:
            from app.models.nang_cao import SharedResult
            db.query(SharedResult).filter(SharedResult.history_id == hid).delete()
            db.query(CheckHistory).filter(CheckHistory.history_id == hid).delete()
            db.commit()

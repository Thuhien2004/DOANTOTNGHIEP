"""Kiểm thử bot Telegram bằng máy chủ và Telegram giả (không cần mạng)."""
import sys
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
import telegram_bot as bot  # noqa: E402

KQ = {"risk_level": "HIGH", "content_type": "FAKE_NEWS", "result_status": "COMPLETE", "explanation": "Giải thích.",
      "evidence": [{"source": "https://vi.example/a", "snippet": "x"}, {"source": "https://vi.example/b", "snippet": "y"},
                   {"source": "https://vi.example/c", "snippet": "z"}], "advice": ["Hãy kiểm chứng.", "Đừng chia sẻ.", "Thừa"]}


class MayChuGia:
    def __init__(self, kq=KQ, loi=None):
        self.kq, self.loi, self.da_phan_tich, self.da_lay = kq, loi, [], []

    def phan_tich(self, van_ban):
        self.da_phan_tich.append(van_ban)
        if self.loi:
            raise self.loi
        return self.kq

    def lay_bai(self, url):
        self.da_lay.append(url)
        return {"text": "Nội dung bài viết lấy từ đường dẫn " * 3, "title": "Tiêu đề bài",
                "reputation": {"domain": "x.vn", "rating": "WARNED", "note": "ghi chú"}}


def tin(text, loai="private", **them):
    return {"message_id": 7, "chat": {"id": 1, "type": loai}, "text": text, **them}


# ---------- định dạng ----------
def test_dinh_dang_day_du():
    s = bot.dinh_dang(KQ, "Tiêu đề", {"domain": "x.vn", "rating": "TRUSTED", "note": None})
    assert "🔴 Mức rủi ro: Cao" in s and "Tin giả" in s and "📰 Tiêu đề" in s and "nguồn đáng tin cậy" in s
    assert s.count("• https://") == 2 and s.count("💡") == 2  # giới hạn 2 bằng chứng và 2 khuyến nghị
    assert "Thừa" not in s


def test_dinh_dang_canh_bao_chua_day_du_va_chua_danh_gia():
    a = bot.dinh_dang({**KQ, "result_status": "INCOMPLETE", "incomplete_reason": "thiếu bằng chứng"})
    assert "chưa đầy đủ: thiếu bằng chứng" in a and "Không nên hiểu" in a
    b = bot.dinh_dang({"risk_level": None, "content_type": "NONE", "result_status": "UNASSESSED"})
    assert "Chưa thể đánh giá" in b and "Mức rủi ro" not in b


def test_dinh_dang_ghi_chu_khoi_phuc_dau_va_tin_lap():
    s = bot.dinh_dang({**KQ, "original_text": "x", "similar_checks": {"count": 3}})
    assert "khôi phục dấu" in s and "giống 3 lượt" in s


def test_cat_theo_gioi_han_telegram():
    s = bot.dinh_dang({**KQ, "explanation": "a" * 10000})
    assert len(s) <= bot.GIOI_HAN_TELEGRAM and s.endswith("…")


# ---------- xử lý tin nhắn ----------
def test_start_va_help():
    assert "Xin chào" in bot.xu_ly_tin_nhan(tin("/start"), MayChuGia())
    assert "Xin chào" in bot.xu_ly_tin_nhan(tin("/help"), MayChuGia())


def test_tin_rieng_kiem_tra_van_ban():
    api = MayChuGia()
    r = bot.xu_ly_tin_nhan(tin("Nghe nói ngày mai sẽ có đợt tăng giá điện rất lớn"), api)
    assert "Mức rủi ro: Cao" in r and api.da_phan_tich == ["Nghe nói ngày mai sẽ có đợt tăng giá điện rất lớn"]


def test_noi_dung_qua_ngan_khong_goi_api():
    api = MayChuGia()
    assert "quá ngắn" in bot.xu_ly_tin_nhan(tin("alo"), api) and api.da_phan_tich == []


def test_tin_chi_la_duong_dan_thi_lay_bai_truoc():
    api = MayChuGia()
    r = bot.xu_ly_tin_nhan(tin("https://x.vn/bai-viet-1.html"), api)
    assert api.da_lay == ["https://x.vn/bai-viet-1.html"] and api.da_phan_tich[0].startswith("Nội dung bài viết")
    assert "📰 Tiêu đề bài" in r and "cần cảnh báo" in r


def test_cau_dai_co_chua_duong_dan_khong_lay_bai():
    api = MayChuGia()
    bot.xu_ly_tin_nhan(tin("Mọi người xem thử tin này có đúng không nhé https://x.vn/a rồi cho mình biết ý kiến"), api)
    assert api.da_lay == [] and len(api.da_phan_tich) == 1


def test_nhom_chi_tra_loi_lenh_kiemtra():
    api = MayChuGia()
    assert bot.xu_ly_tin_nhan(tin("Tin nhắn thường trong nhóm, không cần trả lời", "supergroup"), api) is None
    r = bot.xu_ly_tin_nhan(tin("/kiemtra@tingia_bot Nghe nói có đợt tăng giá điện lớn vào tháng sau", "group"), api)
    assert "Mức rủi ro" in r and api.da_phan_tich == ["Nghe nói có đợt tăng giá điện lớn vào tháng sau"]


def test_nhom_tra_loi_tin_nhan_bang_kiemtra():
    api = MayChuGia()
    t = tin("/kiemtra", "group", reply_to_message={"text": "Nội dung của tin nhắn được trả lời, đủ dài để kiểm tra"})
    assert "Mức rủi ro" in bot.xu_ly_tin_nhan(t, api)
    assert api.da_phan_tich == ["Nội dung của tin nhắn được trả lời, đủ dài để kiểm tra"]


def test_nhom_lenh_trong_khong_co_noi_dung():
    assert "Hãy gõ /kiemtra" in bot.xu_ly_tin_nhan(tin("/kiemtra", "group"), MayChuGia())


@pytest.mark.parametrize("ma,mong_doi", [(429, "quá nhiều"), (503, "không khả dụng"), (0, "không khả dụng"),
                                         (401, "chưa được cấp quyền"), (422, "Tin nhắn có vấn đề")])
def test_loi_api_thanh_thong_bao_than_thien(ma, mong_doi):
    api = MayChuGia(loi=bot.LoiApi(ma, "Tin nhắn có vấn đề"))
    assert mong_doi in bot.xu_ly_tin_nhan(tin("Một nội dung đủ dài để được gửi đi kiểm tra"), api)


def test_tin_khong_co_van_ban_trong_chat_rieng():
    assert "Xin chào" in bot.xu_ly_tin_nhan({"chat": {"id": 1, "type": "private"}, "photo": []}, MayChuGia())


# ---------- vòng lặp ----------
class TelegramGia:
    def __init__(self, cap_nhat):
        self.cap_nhat, self.da_gui, self.offset = cap_nhat, [], None

    def lay_cap_nhat(self, offset):
        self.offset = offset
        return self.cap_nhat

    def gui(self, chat_id, noi_dung, tra_loi=None):
        self.da_gui.append((chat_id, noi_dung, tra_loi))


def test_vong_lap_tra_loi_va_tang_offset():
    tg = TelegramGia([
        {"update_id": 10, "message": {"message_id": 1, "chat": {"id": 5, "type": "private"}, "text": "Nội dung đủ dài để kiểm tra nhé các bạn"}},
        {"update_id": 11, "message": {"message_id": 2, "chat": {"id": 6, "type": "group"}, "text": "tin thường"}},
        {"update_id": 12, "edited_message": {}},
        {"update_id": 13, "message": {"message_id": 3, "chat": {"id": 7, "type": "group"}, "text": "/kiemtra Một nội dung đủ dài để kiểm tra"}},
    ])
    bot.vong_lap(tg, MayChuGia(), mot_lan=True)
    assert [g[0] for g in tg.da_gui] == [5, 7]
    assert tg.da_gui[0][2] is None and tg.da_gui[1][2] == 3  # chat riêng không cần trích dẫn, nhóm thì trả lời đúng tin nhắn


def test_mot_tin_loi_khong_lam_sap_vong_lap():
    class Hong(MayChuGia):
        def phan_tich(self, van_ban):
            raise RuntimeError("lỗi bất ngờ")

    tg = TelegramGia([
        {"update_id": 1, "message": {"message_id": 1, "chat": {"id": 5, "type": "private"}, "text": "Nội dung đủ dài để kiểm tra nhé các bạn"}},
        {"update_id": 2, "message": {"message_id": 2, "chat": {"id": 5, "type": "private"}, "text": "/start"}},
    ])
    bot.vong_lap(tg, Hong(), mot_lan=True)
    assert len(tg.da_gui) == 1 and "Xin chào" in tg.da_gui[0][1]  # tin sau vẫn được xử lý


def test_loi_mang_khi_lay_cap_nhat_khong_lam_sap():
    class Mat:
        def lay_cap_nhat(self, offset):
            raise OSError("mất mạng")

    bot.vong_lap(Mat(), MayChuGia(), mot_lan=True)  # không ném ngoại lệ

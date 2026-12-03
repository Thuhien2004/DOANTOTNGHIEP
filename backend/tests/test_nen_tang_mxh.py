"""Kiểm thử lấy văn bản từ link YouTube, TikTok, X, Threads, Instagram, Zalo (dùng hàm tải giả, không gọi mạng)."""

import pytest
from app.services import lay_bai_viet, nen_tang_mxh
from fastapi import HTTPException


def _trang(og_mo_ta, og_tieu_de="Tiêu đề"):
    return (f'<html><head><title>x</title><meta property="og:title" content="{og_tieu_de}">'
            f'<meta property="og:description" content="{og_mo_ta}"></head><body></body></html>')


@pytest.mark.parametrize("url,ma", [
    ("https://www.youtube.com/watch?v=abc", "YOUTUBE"), ("https://youtu.be/abc", "YOUTUBE"), ("https://m.youtube.com/shorts/abc", "YOUTUBE"),
    ("https://www.tiktok.com/@a/video/1", "TIKTOK"), ("https://vm.tiktok.com/ZS1/", "TIKTOK"),
    ("https://x.com/a/status/1", "X"), ("https://twitter.com/a/status/1", "X"),
    ("https://www.threads.net/@a/post/1", "THREADS"), ("https://www.instagram.com/p/abc/", "INSTAGRAM"),
    ("https://zalo.me/s/abc", "ZALO"), ("https://vnexpress.net/bai.html", None),
    ("https://youtube.com.gia-mao.vn/watch", None), ("https://nottiktok.com/a", None),
])
def test_nhan_dien_nen_tang(url, ma):
    assert nen_tang_mxh.nhan_dien(url) == ma


def test_youtube_lay_tieu_de_va_mo_ta():
    trang = '<script>var a={"shortDescription":"Dòng một\\nDòng \\"hai\\"","x":1}</script>'
    kq = nen_tang_mxh.lay("https://youtu.be/abc", "YOUTUBE", lambda u: trang, lambda u: {"title": "Tiêu đề video"}, 4000)
    assert kq["title"] == "Tiêu đề video" and kq["video"] is True and kq["platform"] == "YOUTUBE"
    assert kq["text"] == 'Tiêu đề video\n\nDòng một\nDòng "hai"' and kq["partial"] is False


def test_youtube_van_co_tieu_de_khi_khong_tai_duoc_mo_ta():
    def tai_html(u):
        raise HTTPException(502, "lỗi")
    kq = nen_tang_mxh.lay("https://youtu.be/abc", "YOUTUBE", tai_html, lambda u: {"title": "Chỉ có tiêu đề"}, 4000)
    assert kq["text"] == "Chỉ có tiêu đề"


def test_youtube_video_rieng_tu_bao_loi_ro():
    def tai_json(u):
        raise HTTPException(502, "401")
    with pytest.raises(HTTPException) as e:
        nen_tang_mxh.lay("https://youtu.be/abc", "YOUTUBE", lambda u: "", tai_json, 4000)
    assert e.value.status_code == 422 and "riêng tư" in e.value.detail


def test_tiktok_lay_chu_thich():
    kq = nen_tang_mxh.lay("https://www.tiktok.com/@a/video/1", "TIKTOK", lambda u: "",
                          lambda u: {"title": "Uống nước chanh muối chữa khỏi ung thư #suckhoe"}, 4000)
    assert kq["text"].startswith("Uống nước chanh muối") and kq["video"] is True


def test_tiktok_khong_co_chu_thich():
    with pytest.raises(HTTPException) as e:
        nen_tang_mxh.lay("https://www.tiktok.com/@a/video/1", "TIKTOK", lambda u: "", lambda u: {"title": ""}, 4000)
    assert e.value.status_code == 422 and "chú thích" in e.value.detail


def test_x_lay_noi_dung_tu_oembed():
    ma_html = ('<blockquote class="twitter-tweet"><p lang="vi" dir="ltr">Tin nóng: &quot;Cấm xe máy&quot;<br>từ mai '
               '<a href="https://t.co/x">t.co/x</a></p>&mdash; An (@an) <a href="u">Ngày</a></blockquote>')
    kq = nen_tang_mxh.lay("https://x.com/an/status/1", "X", lambda u: "", lambda u: {"html": ma_html, "author_name": "An"}, 4000)
    assert kq["text"] == 'Tin nóng: "Cấm xe máy"\ntừ mai t.co/x' and kq["title"] == "Bài đăng của An" and kq["video"] is False


def test_threads_lay_noi_dung_bai():
    kq = nen_tang_mxh.lay("https://www.threads.net/@a/post/1", "THREADS", lambda u: _trang("Nghe nói ngày mai nghỉ học toàn thành phố, ai xác nhận giúp"), lambda u: {}, 4000)
    assert kq["text"].startswith("Nghe nói ngày mai") and kq["partial"] is True


def test_threads_trang_ho_so_bi_tu_choi():
    with pytest.raises(HTTPException) as e:
        nen_tang_mxh.lay("https://www.threads.net/@a", "THREADS", lambda u: _trang("5,8 triệu người theo dõi • 178 thread • bio"), lambda u: {}, 4000)
    assert e.value.status_code == 422


def test_instagram_tach_caption():
    mo_ta = '1,234 likes, 56 comments - an on March 1, 2025: &quot;Gần 100 cán bộ bị HIV sau khi mua dâm, chia sẻ ngay!&quot;.'
    kq = nen_tang_mxh.lay("https://www.instagram.com/p/abc/", "INSTAGRAM", lambda u: _trang(mo_ta), lambda u: {}, 4000)
    assert kq["text"] == "Gần 100 cán bộ bị HIV sau khi mua dâm, chia sẻ ngay!"


def test_zalo_lay_mo_ta():
    kq = nen_tang_mxh.lay("https://zalo.me/s/abc", "ZALO", lambda u: _trang("Thông báo của trường: sinh viên nộp học phí trước ngày 15"), lambda u: {}, 4000)
    assert "học phí" in kq["text"] and kq["platform"] == "ZALO"


def test_cat_theo_gioi_han():
    kq = nen_tang_mxh.lay("https://www.tiktok.com/@a/video/1", "TIKTOK", lambda u: "", lambda u: {"title": "chữ " * 300}, 100)
    assert kq["truncated"] is True and len(kq["text"]) <= 100


def test_lay_bai_viet_chuyen_sang_nen_tang(monkeypatch):
    goi = {}
    def gia(url, ma, gioi_han):
        goi["ma"] = ma
        return {"url": url, "title": "t", "text": "x" * 20, "truncated": False, "partial": False, "platform": ma, "video": False, "note": "n"}
    monkeypatch.setattr(lay_bai_viet, "_lay_mang_xa_hoi", gia)
    assert lay_bai_viet.lay_bai_viet("https://x.com/a/status/1", 4000)["platform"] == "X" and goi["ma"] == "X"


def test_json_hong_duoc_bao_loi_ro(monkeypatch):
    monkeypatch.setattr(lay_bai_viet, "_tai", lambda u, j=False: (b"khong phai json", "application/json"))
    with pytest.raises(HTTPException) as e:
        lay_bai_viet.lay_bai_viet("https://www.tiktok.com/@a/video/1", 4000)
    assert e.value.status_code == 422

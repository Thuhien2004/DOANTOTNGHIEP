"""Lấy văn bản từ đường dẫn của các nền tảng mạng xã hội và video (YouTube, TikTok, X, Threads, Instagram, Zalo).

Nguyên tắc:
- Chỉ lấy phần chữ mà nền tảng CÔNG KHAI cho bất kỳ ai xem: tiêu đề và mô tả của video (YouTube, TikTok), nội dung bài đăng
  công khai (X, Threads, Instagram, Zalo). Ưu tiên giao thức oEmbed do chính nền tảng cung cấp; không đăng nhập,
  không vượt qua rào chắn, không tải video và không nhận dạng lời thoại trong video.
- Bài riêng tư, bài cần đăng nhập, tin nhắn Zalo cá nhân hoặc nhóm kín không lấy được; trả về thông báo rõ ràng.
- Hàm nhận hai hàm tải (HTML và JSON) từ lay_bai_viet để dùng chung bộ chặn SSRF và giới hạn dung lượng, đồng thời dễ kiểm thử."""
import html
import json
import re
import urllib.parse
from collections.abc import Callable

from fastapi import HTTPException, status

TEN_NEN_TANG = {
    "YOUTUBE": "YouTube", "TIKTOK": "TikTok", "X": "X", "THREADS": "Threads", "INSTAGRAM": "Instagram", "ZALO": "Zalo",
}
MIEN = {
    "YOUTUBE": ("youtube.com", "youtu.be", "youtube-nocookie.com"),
    "TIKTOK": ("tiktok.com",),
    "X": ("x.com", "twitter.com"),
    "THREADS": ("threads.net", "threads.com"),
    "INSTAGRAM": ("instagram.com",),
    "ZALO": ("zalo.me", "zaloapp.com", "zingmp3.vn"),
}
NEN_TANG_VIDEO = {"YOUTUBE", "TIKTOK"}
DO_DAI_MO_TA_TOI_DA = 3000
DO_DAI_TOI_THIEU = 10


def nhan_dien(url: str) -> str | None:
    """Trả mã nền tảng nếu tên miền của đường dẫn thuộc nền tảng được hỗ trợ."""
    host = (urllib.parse.urlsplit(url).hostname or "").lower()
    for ma, ds in MIEN.items():
        if any(host == d or host.endswith("." + d) for d in ds):
            return ma
    return None


def _loi(ma: int, thong_diep: str) -> HTTPException:
    return HTTPException(ma, thong_diep)


def _khong_lay_duoc(ten: str) -> HTTPException:
    return _loi(status.HTTP_422_UNPROCESSABLE_CONTENT,
                f"Không lấy được nội dung từ {ten}. Bài có thể ở chế độ riêng tư, đã bị xóa hoặc cần đăng nhập để xem. "
                "Vui lòng dán nội dung trực tiếp.")


def _sach(s: str) -> str:
    return re.sub(r"[ \t]+", " ", re.sub(r"\r", "", s or "")).strip()


def _oembed(tai_json: Callable[[str], dict], goc: str, url: str, ten: str, them: str = "") -> dict:
    try:
        du_lieu = tai_json(f"{goc}?url={urllib.parse.quote(url, safe='')}{them}")
    except HTTPException as e:
        if e.status_code == status.HTTP_422_UNPROCESSABLE_CONTENT:  # lỗi về địa chỉ nội bộ hay dung lượng: giữ nguyên
            raise
        raise _khong_lay_duoc(ten)
    if not isinstance(du_lieu, dict):
        raise _khong_lay_duoc(ten)
    return du_lieu


def _mo_ta_youtube(trang: str) -> str:
    m = re.search(r'"shortDescription":"((?:[^"\\]|\\.)*)"', trang)
    if m:
        try:
            return json.loads(f'"{m.group(1)}"')
        except ValueError:
            pass
    m = re.search(r'<meta property="og:description" content="([^"]*)"', trang)
    return html.unescape(m.group(1)) if m else ""


def lay_youtube(url: str, tai_html: Callable[[str], str], tai_json: Callable[[str], dict]) -> dict:
    d = _oembed(tai_json, "https://www.youtube.com/oembed", url, "YouTube", "&format=json")
    tieu_de = _sach(d.get("title", ""))
    if not tieu_de:
        raise _khong_lay_duoc("YouTube")
    try:
        mo_ta = _sach(_mo_ta_youtube(tai_html(url)))[:DO_DAI_MO_TA_TOI_DA]
    except HTTPException:
        mo_ta = ""  # có tiêu đề là đủ để phân tích; mô tả chỉ là phần thêm
    van_ban = f"{tieu_de}\n\n{mo_ta}" if mo_ta else tieu_de
    return {"title": tieu_de, "text": van_ban, "partial": False,
            "note": "Đã lấy tiêu đề và mô tả của video YouTube. Hệ thống không phân tích hình ảnh hay lời nói trong video."}


def lay_tiktok(url: str, tai_html: Callable[[str], str], tai_json: Callable[[str], dict]) -> dict:
    d = _oembed(tai_json, "https://www.tiktok.com/oembed", url, "TikTok")
    chu_thich = _sach(d.get("title", ""))
    if len(chu_thich) < DO_DAI_TOI_THIEU:
        raise _loi(status.HTTP_422_UNPROCESSABLE_CONTENT,
                   "Video TikTok này không có chú thích đủ dài để phân tích. Hệ thống chỉ đọc chữ chú thích, "
                   "không nghe lời nói trong video. Vui lòng dán nội dung cần kiểm tra.")
    return {"title": chu_thich[:120], "text": chu_thich, "partial": False,
            "note": "Đã lấy chú thích (tiêu đề) của video TikTok. Hệ thống không phân tích hình ảnh hay lời nói trong video."}


def _chu_tu_oembed_x(ma_html: str) -> str:
    m = re.search(r"<blockquote[^>]*>\s*<p[^>]*>(.*?)</p>", ma_html or "", re.S)
    if not m:
        return ""
    s = re.sub(r"<br\s*/?>", "\n", m.group(1))
    s = re.sub(r"<[^>]+>", "", s)
    return _sach(html.unescape(s))


def lay_x(url: str, tai_html: Callable[[str], str], tai_json: Callable[[str], dict]) -> dict:
    d = _oembed(tai_json, "https://publish.twitter.com/oembed", url, "X", "&omit_script=1")
    van_ban = _chu_tu_oembed_x(d.get("html", ""))
    if len(van_ban) < DO_DAI_TOI_THIEU:
        raise _khong_lay_duoc("X")
    return {"title": f"Bài đăng của {d.get('author_name', '').strip()}".strip(), "text": van_ban, "partial": False,
            "note": "Đã lấy nội dung bài đăng trên X."}


def _caption_instagram(mo_ta: str) -> str:
    """og:description của Instagram có dạng: '12 likes, 3 comments - tên on ngày: "nội dung".'"""
    m = re.search(r':\s*[“"](.*)[”"]\.?\s*$', mo_ta, re.S)
    return m.group(1).strip() if m else mo_ta


def _bai_tu_meta(url: str, tai_html: Callable[[str], str], ten: str, xu_ly: Callable[[str], str] | None = None) -> dict:
    from app.services.lay_bai_viet import _phan_tich  # nạp muộn để tránh vòng nhập
    t = _phan_tich(tai_html(url))
    ung_vien = [t.mo_ta[k] for k in ("og:description", "twitter:description", "description") if k in t.mo_ta]
    van_ban = _sach(max(ung_vien, key=len, default=""))
    if xu_ly:
        van_ban = _sach(xu_ly(van_ban))
    tieu_de = _sach(t.og_title or t.tieu_de)
    # Trang hồ sơ, trang đăng nhập hay trang chủ chỉ có khẩu hiệu hoặc số người theo dõi: không phải nội dung bài
    if len(van_ban) < DO_DAI_TOI_THIEU or re.search(r"^[\d.,]+\s*\S{0,6}\s*(Followers|người theo dõi)", van_ban, re.I):
        raise _khong_lay_duoc(ten)
    return {"title": tieu_de, "text": van_ban, "partial": True,
            "note": f"Chỉ lấy được phần nội dung công khai của bài trên {ten} (có thể chưa đầy đủ). Hãy đối chiếu với bài gốc và bổ sung nếu cần."}


def lay_threads(url, tai_html, tai_json):
    return _bai_tu_meta(url, tai_html, "Threads")


def lay_instagram(url, tai_html, tai_json):
    return _bai_tu_meta(url, tai_html, "Instagram", _caption_instagram)


def lay_zalo(url, tai_html, tai_json):
    return _bai_tu_meta(url, tai_html, "Zalo")


BO_LAY = {"YOUTUBE": lay_youtube, "TIKTOK": lay_tiktok, "X": lay_x, "THREADS": lay_threads,
          "INSTAGRAM": lay_instagram, "ZALO": lay_zalo}


def lay(url: str, ma: str, tai_html: Callable[[str], str], tai_json: Callable[[str], dict], gioi_han_ky_tu: int) -> dict:
    kq = BO_LAY[ma](url, tai_html, tai_json)
    van_ban = kq["text"]
    bi_cat = len(van_ban) > gioi_han_ky_tu
    if bi_cat:
        van_ban = van_ban[:gioi_han_ky_tu].rsplit(" ", 1)[0]
    return {"url": url, "title": kq["title"], "text": van_ban, "truncated": bi_cat, "partial": kq["partial"],
            "platform": ma, "video": ma in NEN_TANG_VIDEO, "note": kq["note"]}

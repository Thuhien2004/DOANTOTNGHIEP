"""Lấy nội dung bài viết từ đường dẫn do người dùng nhập (chỉ dùng thư viện chuẩn).

Vì Backend tự tải trang theo địa chỉ do người dùng cung cấp nên phải chặn SSRF:
chỉ http/https, cổng 80/443, địa chỉ phải phân giải ra IP công cộng, kiểm tra lại ở mỗi lần chuyển hướng.
"""
import ipaddress
import json
import re
import socket
import time
import urllib.error
import urllib.parse
import urllib.request
from html.parser import HTMLParser

from fastapi import HTTPException, status

from app.services import nen_tang_mxh

TIMEOUT_GIAY = 10
TONG_THOI_GIAN_GIAY = 20
TOI_DA_BYTE = 2_000_000
TOI_DA_CHUYEN_HUONG = 3
CONG_CHO_PHEP = {80, 443}
THE_BO_QUA = {"script", "style", "noscript", "template", "svg", "iframe", "form",
              "nav", "header", "footer", "aside", "button", "select", "figcaption"}
THE_KHOI = {"p", "div", "br", "li", "h1", "h2", "h3", "h4", "h5", "h6", "blockquote", "section", "tr"}
DO_DAI_DOAN_TOI_THIEU = 40  # bỏ các dòng ngắn như menu, nút chia sẻ
DO_DAI_DOAN_THAN_BAI = 100  # đầu/cuối bài: bỏ các đoạn ngắn hơn mức này cho tới khi gặp đoạn thân bài
DO_DAI_DU_PHONG_TOI_THIEU = 50  # mô tả meta ngắn hơn mức này thường là khẩu hiệu của trang, không phải nội dung bài
# Các câu mẫu không thuộc nội dung bài (quảng cáo, khảo sát, bản quyền, chia sẻ) trên các trang báo
RAC = re.compile(
    r"(Facebook Twitter|Chọn Báo .* làm nguồn|Xem hướng dẫn|LƯU Ý NHỎ|Cơ quan chủ quản|Số giấy phép|"
    r"Hotline|©|All rights reserved|bản quyền|Hỗ trợ kỹ thuật|Đăng ký .* Sao|đồng ý với điều khoản|"
    r"chính sách bảo mật|VnE-GO|Email sẽ được bảo mật|Ý kiến của bạn|lắng nghe để cải thiện|Theo dõi .* trên|Đọc tin nhanh|Tải ứng dụng|Bình luận|Chia sẻ bài viết)",
    re.I,
)


def _loi(ma: int, thong_diep: str) -> HTTPException:
    return HTTPException(ma, thong_diep)


def _la_cong_cong(ip) -> bool:
    if ip.version == 6 and ip in ipaddress.ip_network("64:ff9b::/96"):  # NAT64: lấy IPv4 nhúng bên trong
        ip = ipaddress.ip_address(int(ip) & 0xFFFFFFFF)
    return ip.is_global


def _kiem_tra_dia_chi(url: str) -> None:
    p = urllib.parse.urlsplit(url)
    if p.scheme not in ("http", "https") or not p.hostname:
        raise _loi(status.HTTP_422_UNPROCESSABLE_CONTENT, "Đường dẫn không hợp lệ. Chỉ hỗ trợ http và https.")
    try:
        cong = p.port or (443 if p.scheme == "https" else 80)
    except ValueError:
        raise _loi(status.HTTP_422_UNPROCESSABLE_CONTENT, "Đường dẫn không hợp lệ.")
    if cong not in CONG_CHO_PHEP:
        raise _loi(status.HTTP_422_UNPROCESSABLE_CONTENT, "Đường dẫn dùng cổng không được hỗ trợ.")
    try:
        ds = {i[4][0] for i in socket.getaddrinfo(p.hostname, cong, proto=socket.IPPROTO_TCP)}
    except socket.gaierror:
        raise _loi(status.HTTP_422_UNPROCESSABLE_CONTENT, "Không tìm thấy trang theo đường dẫn này.")
    for d in ds:
        if not _la_cong_cong(ipaddress.ip_address(d.split("%")[0])):
            raise _loi(status.HTTP_422_UNPROCESSABLE_CONTENT, "Không được phép truy cập địa chỉ nội bộ.")


class _KhongTheoChuyenHuong(urllib.request.HTTPRedirectHandler):
    def redirect_request(self, *a, **k):  # tự xử lý chuyển hướng để kiểm tra lại từng địa chỉ
        return None


def _doc_co_han(ph) -> bytes:
    """Đọc phản hồi với giới hạn dung lượng và tổng thời gian (timeout của socket chỉ tính từng lần đọc)."""
    han = time.monotonic() + TONG_THOI_GIAN_GIAY
    khuc: list[bytes] = []
    tong = 0
    while chunk := ph.read(65536):
        tong += len(chunk)
        if tong > TOI_DA_BYTE:
            raise _loi(status.HTTP_422_UNPROCESSABLE_CONTENT, "Trang quá lớn để xử lý.")
        if time.monotonic() > han:
            raise _loi(status.HTTP_502_BAD_GATEWAY, "Trang phản hồi quá chậm. Vui lòng thử lại sau.")
        khuc.append(chunk)
    return b"".join(khuc)


def _tai(url: str, json_che_do: bool = False) -> tuple[bytes, str]:
    mo = urllib.request.build_opener(_KhongTheoChuyenHuong)
    for _ in range(TOI_DA_CHUYEN_HUONG + 1):
        _kiem_tra_dia_chi(url)
        yc = urllib.request.Request(url, headers={
            "User-Agent": "Mozilla/5.0 (compatible; KiemTraTinGia/1.0)",
            "Accept": "application/json" if json_che_do else "text/html,application/xhtml+xml",
            "Accept-Language": "vi,en;q=0.5",
        })
        try:
            with mo.open(yc, timeout=TIMEOUT_GIAY) as ph:
                loai = ph.headers.get("Content-Type", "")
                hop_le = "json" in loai.lower() if json_che_do else ("html" in loai.lower() or "text/plain" in loai.lower())
                if not hop_le:
                    raise _loi(status.HTTP_422_UNPROCESSABLE_CONTENT, "Đường dẫn không phải là trang bài viết.")
                return _doc_co_han(ph), loai
        except urllib.error.HTTPError as e:
            if e.code in (301, 302, 303, 307, 308) and e.headers.get("Location"):
                url = urllib.parse.urljoin(url, e.headers["Location"])
                continue
            raise _loi(status.HTTP_502_BAD_GATEWAY, f"Trang trả về lỗi ({e.code}). Không lấy được bài viết.")
        except (TimeoutError, urllib.error.URLError, ConnectionError, OSError):
            raise _loi(status.HTTP_502_BAD_GATEWAY, "Không tải được trang. Vui lòng kiểm tra đường dẫn hoặc thử lại.")
    raise _loi(status.HTTP_502_BAD_GATEWAY, "Trang chuyển hướng quá nhiều lần.")


class _TrichXuat(HTMLParser):
    def __init__(self):
        super().__init__(convert_charrefs=True)
        self.tieu_de = ""
        self.og_title = ""
        self._trong_title = False
        self._bo_qua = 0
        self._trong_article = 0
        self.doan: list[str] = []          # toàn trang
        self.doan_article: list[str] = []  # trong <article>
        self._hien_tai: list[str] = []
        self.mo_ta: dict[str, str] = {}    # og:description, twitter:description, description
        self.ld_json: list[str] = []       # khối JSON-LD (articleBody)
        self._trong_ld = False

    def _dong_doan(self):
        s = re.sub(r"\s+", " ", "".join(self._hien_tai)).strip()
        self._hien_tai = []
        if s:
            self.doan.append(s)
            if self._trong_article:
                self.doan_article.append(s)

    def handle_starttag(self, tag, attrs):
        if tag == "meta":
            a = dict(attrs)
            if a.get("property") == "og:title" and a.get("content"):
                self.og_title = a["content"].strip()
            khoa = a.get("property") or a.get("name")
            if khoa in ("og:description", "twitter:description", "description") and a.get("content"):
                self.mo_ta[khoa] = a["content"].strip()
        elif tag == "title":
            self._trong_title = True
        elif tag == "script" and dict(attrs).get("type") == "application/ld+json":
            self._trong_ld = True
            self.ld_json.append("")
        elif tag in THE_BO_QUA:
            self._bo_qua += 1
        elif tag == "article":
            self._trong_article += 1
        if tag in THE_KHOI and not self._bo_qua:
            self._dong_doan()

    def handle_endtag(self, tag):
        if tag == "title":
            self._trong_title = False
        elif self._trong_ld and tag == "script":
            self._trong_ld = False
        elif tag in THE_BO_QUA and self._bo_qua:
            self._bo_qua -= 1
        elif tag == "article" and self._trong_article:
            self._dong_doan()
            self._trong_article -= 1
        if tag in THE_KHOI and not self._bo_qua:
            self._dong_doan()

    def handle_data(self, data):
        if self._trong_ld:
            self.ld_json[-1] += data
        elif self._trong_title:
            self.tieu_de += data
        elif not self._bo_qua:
            self._hien_tai.append(data)


def _giai_ma(du_lieu: bytes, loai: str) -> str:
    m = re.search(r"charset=([\w-]+)", loai, re.I) or re.search(rb"<meta[^>]+charset=[\"']?([\w-]+)", du_lieu[:4096], re.I)
    ma = (m.group(1).decode() if m and isinstance(m.group(1), bytes) else m.group(1)) if m else "utf-8"
    try:
        return du_lieu.decode(ma, errors="replace")
    except LookupError:
        return du_lieu.decode("utf-8", errors="replace")


def _phan_tich(html: str) -> _TrichXuat:
    t = _TrichXuat()
    t.feed(html)
    t.close()
    t._dong_doan()
    return t


def _tim_article_body(obj) -> list[str]:
    if isinstance(obj, dict):
        kq = [obj["articleBody"]] if isinstance(obj.get("articleBody"), str) else []
        return kq + [s for v in obj.values() for s in _tim_article_body(v)]
    if isinstance(obj, list):
        return [s for v in obj for s in _tim_article_body(v)]
    return []


def _noi_dung_du_phong(t: _TrichXuat) -> str:
    """Trang mạng xã hội hoặc trang tải bằng JavaScript thường chỉ để nội dung trong JSON-LD / thẻ meta."""
    ung_vien = []
    for khoi in t.ld_json:
        try:
            ung_vien += _tim_article_body(json.loads(khoi))
        except ValueError:
            pass
    ung_vien += [t.mo_ta[k] for k in ("og:description", "twitter:description", "description") if k in t.mo_ta]
    ung_vien = [re.sub(r"\s+", " ", s).strip() for s in ung_vien]
    ung_vien = [s for s in ung_vien if len(s) >= DO_DAI_DU_PHONG_TOI_THIEU]
    return max(ung_vien, key=len, default="")  # chọn bản dài nhất vì meta description thường bị cắt bằng "..."


def trich_noi_dung(html: str) -> tuple[str, str]:
    return _noi_dung_tu(_phan_tich(html))


def _noi_dung_tu(t: _TrichXuat) -> tuple[str, str]:
    nguon = t.doan_article if sum(len(x) for x in t.doan_article) >= 200 else t.doan
    tieu_de = re.sub(r"\s+", " ", t.og_title or t.tieu_de).strip()
    doan = [x for x in nguon if len(x) >= DO_DAI_DOAN_TOI_THIEU and not RAC.search(x) and x != tieu_de]
    than = [i for i, x in enumerate(doan) if len(x) >= DO_DAI_DOAN_THAN_BAI]
    doan = doan[than[0]:than[-1] + 1] if than else []  # cắt đầu/cuối ngắn: menu, tiêu đề bài liên quan
    return tieu_de, "\n\n".join(doan)


LINK_NGAN_TIKTOK = ("vm.tiktok.com", "vt.tiktok.com")


def _giai_link_ngan(url: str) -> str:
    """Link rút gọn của TikTok (vm.tiktok.com/...) chuyển hướng tới link đầy đủ; đi theo từng bước và kiểm tra lại địa chỉ."""
    mo = urllib.request.build_opener(_KhongTheoChuyenHuong)
    for _ in range(TOI_DA_CHUYEN_HUONG):
        if (urllib.parse.urlsplit(url).hostname or "").lower() not in LINK_NGAN_TIKTOK:
            break
        _kiem_tra_dia_chi(url)
        try:
            with mo.open(urllib.request.Request(url, headers={"User-Agent": "Mozilla/5.0 (compatible; KiemTraTinGia/1.0)"}),
                         timeout=TIMEOUT_GIAY):
                break
        except urllib.error.HTTPError as e:
            if e.code in (301, 302, 303, 307, 308) and e.headers.get("Location"):
                url = urllib.parse.urljoin(url, e.headers["Location"])
                continue
            break
        except (TimeoutError, urllib.error.URLError, ConnectionError, OSError):
            break
    return url


def _lay_mang_xa_hoi(url: str, ma: str, gioi_han_ky_tu: int) -> dict:
    if ma == "TIKTOK":
        url = _giai_link_ngan(url)
    return nen_tang_mxh.lay(
        url, ma,
        lambda u: _giai_ma(*_tai(u)),
        lambda u: json.loads(_giai_ma(*_tai(u, True))),
        gioi_han_ky_tu,
    )


def lay_bai_viet(url: str, gioi_han_ky_tu: int) -> dict:
    url = url.strip()
    ma = nen_tang_mxh.nhan_dien(url)
    if ma:
        try:
            return _lay_mang_xa_hoi(url, ma, gioi_han_ky_tu)
        except ValueError:  # JSON hỏng
            raise _loi(status.HTTP_422_UNPROCESSABLE_CONTENT, "Không đọc được phản hồi của nền tảng. Vui lòng dán nội dung trực tiếp.")
    du_lieu, loai = _tai(url)
    t = _phan_tich(_giai_ma(du_lieu, loai))
    tieu_de, noi_dung = _noi_dung_tu(t)
    mot_phan = False
    if len(noi_dung) < 100:
        du_phong = _noi_dung_du_phong(t)
        if not du_phong:
            raise _loi(status.HTTP_422_UNPROCESSABLE_CONTENT,
                       "Không trích xuất được nội dung bài viết (trang có thể cần đăng nhập hoặc tải bằng JavaScript). "
                       "Vui lòng dán nội dung trực tiếp.")
        noi_dung, mot_phan = du_phong, True
        tieu_de = re.sub(r"\s+", " ", t.og_title or t.tieu_de).strip()
    # Bản dự phòng không kèm tiêu đề vào văn bản: với bài mạng xã hội, tiêu đề chỉ là tên trang/người đăng
    van_ban = f"{tieu_de}\n\n{noi_dung}" if tieu_de and not mot_phan else noi_dung
    bi_cat = len(van_ban) > gioi_han_ky_tu
    if bi_cat:
        van_ban = van_ban[:gioi_han_ky_tu].rsplit(" ", 1)[0]
    return {"url": url, "title": tieu_de, "text": van_ban, "truncated": bi_cat, "partial": mot_phan}

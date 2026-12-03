"""Kiểm thử tính năng lấy bài viết từ link (POST /api/analyze/url)."""
import threading
from http.server import BaseHTTPRequestHandler, HTTPServer

import pytest
from app.core.gioi_han import dat_lai
from app.main import app
from app.services import lay_bai_viet
from fastapi.testclient import TestClient

client = TestClient(app)
DOAN = "Đây là một đoạn nội dung bài viết tiếng Việt đủ dài để được giữ lại. "
BAI = (
    "<html><head><title>Tiêu đề thẻ title</title>"
    '<meta property="og:title" content="Tiêu đề bài viết"></head><body>'
    "<nav>Menu điều hướng rất dài rất dài rất dài rất dài rất dài rất dài</nav>"
    f"<article><p>{DOAN * 4}</p><p>{DOAN * 2}</p><script>var x='bo qua';</script></article>"
    "<footer>Bản quyền thuộc về tòa soạn, chân trang cũng khá dài dài dài dài</footer></body></html>"
)


NOI_DUNG_MXH = "Gần 100 cán bộ bị HIV sau khi mua dâm với một nữ sinh 16 tuổi tại một thành phố. Chúc mừng nghen!"
MXH = (  # bài mạng xã hội: thân trang không có chữ, nội dung nằm trong thẻ meta (bản meta description bị cắt bằng "...")
    '<html><head><title>Facebook</title><meta property="og:title" content="Nguyen Quoc">'
    f'<meta property="og:description" content="{NOI_DUNG_MXH}">'
    f'<meta name="description" content="{NOI_DUNG_MXH[:40]}..."></head><body><div id="root"></div></body></html>'
)
LD = (
    '<html><head><title>Bài dùng JavaScript</title><script type="application/ld+json">'
    '{"@graph": [{"@type": "NewsArticle", "articleBody": "' + DOAN * 3 + '"}]}'
    "</script></head><body><div id='app'></div></body></html>"
)


class _May(BaseHTTPRequestHandler):
    def do_GET(self):
        if self.path == "/bai":
            self._gui(200, BAI.encode("utf-8"), "text/html; charset=utf-8")
        elif self.path == "/chuyen":
            self.send_response(302); self.send_header("Location", "/bai"); self.end_headers()
        elif self.path == "/vong":
            self.send_response(302); self.send_header("Location", "/vong"); self.end_headers()
        elif self.path == "/anh":
            self._gui(200, b"\x89PNG", "image/png")
        elif self.path == "/rong":
            self._gui(200, b"<html><body><p>ngan</p></body></html>", "text/html")
        elif self.path == "/mxh":
            self._gui(200, MXH.encode("utf-8"), "text/html; charset=utf-8")
        elif self.path == "/ld":
            self._gui(200, LD.encode("utf-8"), "text/html; charset=utf-8")
        elif self.path == "/khau-hieu":
            self._gui(200, b'<html><head><meta name="description" content="Dang nhap de tiep tuc"></head><body></body></html>', "text/html")
        elif self.path == "/dai":
            self._gui(200, f"<article><p>{DOAN * 400}</p></article>".encode(), "text/html; charset=utf-8")
        else:
            self._gui(404, b"khong co", "text/html")

    def _gui(self, ma, du_lieu, loai):
        self.send_response(ma); self.send_header("Content-Type", loai)
        self.send_header("Content-Length", str(len(du_lieu))); self.end_headers(); self.wfile.write(du_lieu)

    def log_message(self, *a):
        pass


@pytest.fixture(scope="module")
def may_chu():
    s = HTTPServer(("127.0.0.1", 0), _May)
    threading.Thread(target=s.serve_forever, daemon=True).start()
    yield f"http://127.0.0.1:{s.server_address[1]}"
    s.shutdown()


@pytest.fixture
def cho_phep_loopback(monkeypatch):
    """Máy chủ giả chạy ở 127.0.0.1 nên chỉ nới việc kiểm tra IP/cổng cho các test cần tải thật."""
    monkeypatch.setattr(lay_bai_viet, "_kiem_tra_dia_chi", lambda url: None)


@pytest.fixture(autouse=True)
def lam_moi():
    dat_lai()
    yield
    dat_lai()


def test_lay_duoc_bai_viet(may_chu, cho_phep_loopback):
    r = client.post("/api/analyze/url", json={"url": may_chu + "/bai"})
    assert r.status_code == 200
    d = r.json()
    assert d["title"] == "Tiêu đề bài viết"
    assert d["text"].startswith("Tiêu đề bài viết")
    assert DOAN.strip() in d["text"]
    assert "Menu điều hướng" not in d["text"] and "Bản quyền" not in d["text"] and "bo qua" not in d["text"]
    assert d["truncated"] is False


def test_theo_chuyen_huong(may_chu, cho_phep_loopback):
    assert client.post("/api/analyze/url", json={"url": may_chu + "/chuyen"}).status_code == 200


def test_chuyen_huong_vo_han(may_chu, cho_phep_loopback):
    r = client.post("/api/analyze/url", json={"url": may_chu + "/vong"})
    assert r.status_code == 502


def test_khong_phai_html(may_chu, cho_phep_loopback):
    assert client.post("/api/analyze/url", json={"url": may_chu + "/anh"}).status_code == 422


def test_trang_khong_co_noi_dung(may_chu, cho_phep_loopback):
    r = client.post("/api/analyze/url", json={"url": may_chu + "/rong"})
    assert r.status_code == 422 and "dán nội dung" in r.json()["detail"]


def test_bai_mang_xa_hoi_lay_tu_meta(may_chu, cho_phep_loopback):
    d = client.post("/api/analyze/url", json={"url": may_chu + "/mxh"}).json()
    assert d["text"] == NOI_DUNG_MXH  # chọn og:description đầy đủ, không phải bản bị cắt; không kèm tên người đăng
    assert d["title"] == "Nguyen Quoc" and d["partial"] is True


def test_bai_trong_json_ld(may_chu, cho_phep_loopback):
    d = client.post("/api/analyze/url", json={"url": may_chu + "/ld"}).json()
    assert DOAN.strip() in d["text"] and d["partial"] is True


def test_bai_thuong_khong_danh_dau_mot_phan(may_chu, cho_phep_loopback):
    assert client.post("/api/analyze/url", json={"url": may_chu + "/bai"}).json()["partial"] is False


def test_meta_qua_ngan_la_khau_hieu_thi_bao_loi(may_chu, cho_phep_loopback):
    assert client.post("/api/analyze/url", json={"url": may_chu + "/khau-hieu"}).status_code == 422


def test_loi_404_tu_trang(may_chu, cho_phep_loopback):
    assert client.post("/api/analyze/url", json={"url": may_chu + "/khong-co"}).status_code == 502


def test_cat_theo_gioi_han(may_chu, cho_phep_loopback):
    d = client.post("/api/analyze/url", json={"url": may_chu + "/dai"}).json()
    assert d["truncated"] is True and len(d["text"]) <= 20000


@pytest.mark.parametrize("url", [
    "http://127.0.0.1/", "http://localhost/", "http://[::1]/", "http://10.0.0.1/",
    "http://192.168.1.1/", "http://169.254.169.254/latest/meta-data/", "http://0.0.0.0/",
])
def test_chan_dia_chi_noi_bo(url):
    r = client.post("/api/analyze/url", json={"url": url})
    assert r.status_code == 422 and "nội bộ" in r.json()["detail"]


@pytest.mark.parametrize("url", ["file:///etc/passwd", "ftp://example.com/", "javascript:alert(1)", "abc", "http://"])
def test_chan_giao_thuc_la(url):
    assert client.post("/api/analyze/url", json={"url": url}).status_code == 422


def test_chan_cong_la():
    r = client.post("/api/analyze/url", json={"url": "http://example.com:22/"})
    assert r.status_code == 422 and "cổng" in r.json()["detail"]


def test_chuyen_huong_ve_noi_bo_bi_chan(monkeypatch):
    """Địa chỉ ngoài hợp lệ nhưng chuyển hướng về IP nội bộ phải bị chặn ở bước chuyển hướng."""
    import urllib.error
    from email.message import Message

    goi = []
    def gia_mo(self, yc, timeout=None):
        goi.append(yc.full_url)
        h = Message(); h["Location"] = "http://169.254.169.254/"
        raise urllib.error.HTTPError(yc.full_url, 302, "Found", h, None)
    monkeypatch.setattr("urllib.request.OpenerDirector.open", gia_mo)
    real = lay_bai_viet._kiem_tra_dia_chi
    monkeypatch.setattr(lay_bai_viet, "_kiem_tra_dia_chi",
                        lambda u: None if "example.com" in u else real(u))
    r = client.post("/api/analyze/url", json={"url": "http://example.com/"})
    assert r.status_code == 422 and "nội bộ" in r.json()["detail"]
    assert goi == ["http://example.com/"]


def test_thieu_hoac_rong():
    assert client.post("/api/analyze/url", json={}).status_code == 422
    assert client.post("/api/analyze/url", json={"url": ""}).status_code == 422


def test_gioi_han_yeu_cau():
    for _ in range(10):
        client.post("/api/analyze/url", json={"url": "abc"})
    assert client.post("/api/analyze/url", json={"url": "abc"}).status_code == 429


def test_giai_ma_charset_khac():
    html = "<html><head><meta charset='iso-8859-1'></head><body>café crème</body></html>"
    assert "café crème" in lay_bai_viet._giai_ma(html.encode("latin-1"), "text/html")  # charset trong thẻ meta
    assert "café" in lay_bai_viet._giai_ma("café".encode("latin-1"), "text/html; charset=ISO-8859-1")  # charset trong header
    assert "Việt" in lay_bai_viet._giai_ma("Việt".encode(), "text/html")  # mặc định utf-8


def test_loc_rac_dau_cuoi_bai():
    """Mô phỏng các mẫu rác thực tế trên báo: chân trang đặt trước bài, quảng cáo nguồn ưu tiên, tiêu đề bài liên quan."""
    than = "Nội dung thân bài tiếng Việt đủ dài để được giữ lại sau khi lọc rác. " * 2
    html = (
        "<html><head><meta property='og:title' content='Tiêu đề X'></head><body>"
        "<p>Cơ quan chủ quản: Bộ Dân tộc và Tôn giáo, địa chỉ tại Hà Nội</p>"
        "<p>© 1997 Báo VietNamNet. All rights reserved. Hỗ trợ kỹ thuật</p>"
        "<p>Tiêu đề X</p>"
        "<p>Chọn Báo Thanh Niên làm nguồn ưu tiên trên Google tìm kiếm. Xem hướng dẫn.</p>"
        f"<p>{than}</p><p>Mục nhỏ ngắn nhưng nằm giữa bài viết nên giữ lại</p><p>{than}</p>"
        "<p>Tiêu đề một bài liên quan nằm ở cuối trang, khá ngắn gọn thôi</p></body></html>"
    )
    tieu_de, nd = lay_bai_viet.trich_noi_dung(html)
    assert tieu_de == "Tiêu đề X"
    assert nd.count("Nội dung thân bài") == 4 and "Mục nhỏ ngắn" in nd
    for rac in ("Cơ quan chủ quản", "©", "Chọn Báo", "bài liên quan"):
        assert rac not in nd


def test_bai_chi_co_rac_thi_bao_loi():
    html = ("<html><body><p>Email sẽ được bảo mật, chúng tôi chỉ sử dụng để liên lạc khi cần tìm hiểu thêm thông tin</p>"
            "<p>Facebook Twitter Email Whatsapp Kakao talk Pinterest Linkedln</p></body></html>")
    assert lay_bai_viet.trich_noi_dung(html)[1] == ""

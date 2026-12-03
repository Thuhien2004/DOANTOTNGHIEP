"""Bộ thu thập nguồn ngoài: phân tích RSS, lọc liên kết bài, robots.txt, giãn cách và ghi kho (không gọi mạng thật)."""
import importlib.util
import json
from pathlib import Path

import pytest

_tep = Path(__file__).resolve().parents[1] / "scripts" / "thu_thap_nguon_ngoai.py"
_spec = importlib.util.spec_from_file_location("thu_thap_nguon_ngoai", _tep)
tt = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(tt)

RSS = """<?xml version="1.0"?><rss version="2.0"><channel><title>x</title>
<item><title><![CDATA[&Aacute;nh đ&egrave;n cổ]]></title><link>https://a.vn/b1.htm</link>
<description><![CDATA[<p>Mô tả   <b>ngắn</b> &amp; gọn</p>]]></description></item>
<item><title>Không có liên kết</title><link></link></item>
<item><title>Bài hai</title><link> https://a.vn/b2.htm </link></item></channel></rss>"""


def test_phan_tich_rss_giai_ma_thuc_the_va_bo_muc_khong_lien_ket():
    bai = tt.phan_tich_rss(RSS)
    assert [b["url"] for b in bai] == ["https://a.vn/b1.htm", "https://a.vn/b2.htm"]
    assert bai[0]["title"] == "Ánh đèn cổ" and bai[0]["mo_ta"] == "Mô tả ngắn & gọn"


def test_lien_ket_bai_khong_trung():
    html = '<a href="https://t.vn/a-1.html">x</a><a href="https://t.vn/a-1.html">x</a><a href="https://t.vn/tin">x</a><a href="https://t.vn/b.html">y</a>'
    assert tt.lien_ket_bai(html, r'href="(https://t\.vn/[a-z0-9\-]+\.html)"') == ["https://t.vn/a-1.html", "https://t.vn/b.html"]


def test_duoc_phep_theo_robots():
    robots = "User-agent: *\nDisallow: /admincp\n"
    assert tt.duoc_phep(robots, "https://t.vn/bai.html")
    assert not tt.duoc_phep(robots, "https://t.vn/admincp/x")
    assert tt.duoc_phep("", "https://t.vn/bat-ky")


def _may(robots, noi_dung=b"", cach_nhau=0):
    may = tt.MayTai(cach_nhau)
    may._tho = lambda url: (robots, "text/plain") if url.endswith("/robots.txt") else (noi_dung, "text/html; charset=utf-8")
    return may


def test_may_tai_chi_tai_ten_mien_cho_phep_va_theo_robots():
    may = _may(b"User-agent: *\nDisallow: /cam\n", "Nội dung".encode())
    assert may.tai("https://t.vn/ok", "t.vn") == "Nội dung"
    with pytest.raises(PermissionError):
        may.tai("https://t.vn/cam/x", "t.vn")
    with pytest.raises(PermissionError):
        may.tai("https://khac.vn/ok", "t.vn")  # ngoài tên miền khai báo
    with pytest.raises(PermissionError):
        may.tai("ftp://t.vn/ok", "t.vn")


def test_may_tai_tu_choi_khi_khong_doc_duoc_robots():
    may = tt.MayTai(0)

    def loi(url):
        raise OSError("mạng lỗi")

    may._tho = loi
    assert not may.cho_phep("https://t.vn/ok", "t.vn")


def test_may_tai_coi_trang_html_la_khong_co_robots():
    assert _may(b"<html>404 dep</html>").cho_phep("https://t.vn/ok", "t.vn")


def test_giu_gan_nhat_theo_tung_nguon(tmp_path):
    kho = tmp_path / "corpus.jsonl"
    # nguồn "bao" ghi xen kẽ với "truong"; mỗi nguồn có hạn mức riêng: bao giữ 2, truong giữ 3
    dong = [{"url": f"u{i}", "source_id": "truong" if i % 3 == 0 else "bao", "loai": "CHINH_THONG"} for i in range(9)]
    kho.write_text("\n".join([*(json.dumps(d) for d in dong), "{hỏng"]) + "\n", encoding="utf-8")
    assert tt.giu_gan_nhat(kho, {"bao": 2, "truong": 3}) == 4 + 0 + 1  # bao: u1,u2,u4,u5,u7,u8 -> xóa 4; truong: u0,u3,u6 giữ đủ; dòng hỏng
    con_lai = [json.loads(d)["url"] for d in kho.read_text(encoding="utf-8").splitlines()]
    assert con_lai == ["u0", "u3", "u6", "u7", "u8"] and not kho.with_suffix(".tmp").exists()
    assert tt.giu_gan_nhat(kho, {"bao": 2, "truong": 3}) == 0  # đã đủ: không ghi lại
    assert tt.giu_gan_nhat(kho, {}, mac_dinh=1) == 5 - 2  # nguồn không khai báo dùng mức mặc định
    assert tt.giu_gan_nhat(tmp_path / "khong-co.jsonl", {}) == 0


TRANG_TRUONG = """<html><head><title>x</title></head><body><nav>Menu bỏ qua</nav>
<ol class="breadcrumb"><li class="breadcrumb-item"><a href="/">Trang chủ</a></li>
<li class="breadcrumb-item" aria-current="page"><a href="/blog/hoc-phi-12180600">Học phí</a></li></ol>
<h1 class="fw-bold tits">Th&#244;ng b&#225;o gia hạn nộp học phí học kỳ 1 năm học 2026-2027</h1>
<div class="text-justify" id="Art_Pdesc">{noi_dung}</div><div class="row"><p>Chia sẻ Facebook</p></div>
<footer>Chân trang bỏ qua</footer></body></html>"""
BANG = ("<p>LỊCH CÔNG TÁC</p><table><tr><td><p>Thời gian</p></td><td><p>Nội dung</p></td></tr>"
        "<tr><td><p>Thứ 3</p><p>24/11/2026</p></td><td>Nghỉ ngày Văn hóa Việt Nam năm 2026</td></tr></table>")


def test_trich_trang_truong_lay_tieu_de_danh_muc_va_noi_dung():
    r = tt.trich_trang_truong(TRANG_TRUONG.format(noi_dung=BANG))
    assert r["tieu_de"] == "Thông báo gia hạn nộp học phí học kỳ 1 năm học 2026-2027" and r["danh_muc"] == "Học phí"
    assert "Menu" not in r["van_ban"] and "Chân trang" not in r["van_ban"] and "Chia sẻ" not in r["van_ban"]
    assert r["van_ban"].splitlines() == ["LỊCH CÔNG TÁC", "Thời gian | Nội dung", "Thứ 3 24/11/2026 | Nghỉ ngày Văn hóa Việt Nam năm 2026"]
    assert r["co_pdf"] is False  # mỗi hàng bảng thành một dòng, không bị xé theo từng ô


def test_trich_trang_truong_bai_chi_nhung_pdf_thi_lay_tieu_de():
    html = TRANG_TRUONG.format(noi_dung='<p><iframe src="https://drive.google.com/file/d/ABC/preview"></iframe></p>')
    r = tt.trich_trang_truong(html)
    assert r["van_ban"] == "" and r["co_pdf"] is True
    nguon = {"id": "tnut", "ten": "Trường", "loai": "CHINH_THONG", "host": "tnut.edu.vn", "trich": "truong"}
    tieu_de, van_ban, them = tt.trich_bai(nguon, html, "", "")
    assert van_ban.startswith(tieu_de) and "mục Học phí" in van_ban and "tệp đính kèm" in van_ban
    assert them == {"danh_muc": "Học phí", "chi_tieu_de": True}
    assert tt.trich_bai(nguon, TRANG_TRUONG.format(noi_dung="<p>ngắn</p>"), "", "") is None  # không phải PDF, chữ quá ngắn
    ngan = TRANG_TRUONG.replace("Th&#244;ng b&#225;o gia hạn nộp học phí học kỳ 1 năm học 2026-2027", "Học phí").format(
        noi_dung='<iframe src="https://drive.google.com/file/d/A/preview"></iframe>')
    assert tt.trich_bai(nguon, ngan, "", "") is None  # tiêu đề quá ngắn (chỉ là tên mục) thì không dùng


def test_trich_trang_truong_pdf_tai_len_bang_object_va_dong_du_phong():
    noi = '<object data="/uploads/a.pdf" type="application/pdf"><p>Trình duyệt không hỗ trợ xem file pdf. a.pdf (TẢI FILE) .</p></object>'
    r = tt.trich_trang_truong(TRANG_TRUONG.format(noi_dung=noi))
    assert r["van_ban"] == "" and r["co_pdf"] is True  # dòng dự phòng không bị coi là nội dung
    nguon = {"id": "tnut", "ten": "Trường", "loai": "CHINH_THONG", "host": "tnut.edu.vn", "trich": "truong"}
    assert tt.trich_bai(nguon, TRANG_TRUONG.format(noi_dung=noi), "", "")[2]["chi_tieu_de"] is True


def test_trich_trang_truong_pdf_o_khoi_ben_canh_noi_dung_rong():
    # kiểu trang "Công khai": #Art_Pdesc rỗng, tệp PDF nằm ở khối kế bên
    html = (TRANG_TRUONG.format(noi_dung="  ")
            + '<div class="mgt10"><object data="/uploads/art/files/202212/2552/a.pdf" type="application/pdf"></object></div>')
    assert tt.trich_trang_truong(html)["co_pdf"] is True
    assert tt.trich_trang_truong(TRANG_TRUONG.format(noi_dung="<p>Nội dung chữ bình thường đủ dài.</p>"))["co_pdf"] is False


def test_lien_ket_bai_doi_duong_dan_tuong_doi_thanh_tuyet_doi():
    html = '<a href="/a-dz1.html">x</a><a href="https://www.tnut.edu.vn/b-dz2.html">y</a><a href="/a-dz1.html">x</a><a href="/c.css">z</a>'
    mau = r'href="((?:https://(?:www\.)?tnut\.edu\.vn)?/[^"#?]*-dz\d+\.html)"'
    assert tt.lien_ket_bai(html, mau, "https://tnut.edu.vn") == ["https://tnut.edu.vn/a-dz1.html", "https://www.tnut.edu.vn/b-dz2.html"]


def test_may_tai_chap_nhan_www_cua_cung_ten_mien():
    may = _may(b"", b"ok")
    assert may.cho_phep("https://www.t.vn/x", "t.vn") and not may.cho_phep("https://t.vn.xau.com/x", "t.vn")


def test_nguon_cua_truong_duoc_danh_dau_uu_tien_trong_ban_ghi():
    truong = next(n for n in tt.NGUON if n["id"] == "tnut")
    bao = next(n for n in tt.NGUON if n["id"] == "vnexpress")
    assert tt._ban_ghi(truong, "u", "t", "v")["uu_tien"] is True
    assert "uu_tien" not in tt._ban_ghi(bao, "u", "t", "v")
    assert {n["id"] for n in tt.NGUON if n.get("uu_tien")} == {"tnut", "tnut_tuyensinh"}


def test_cau_hinh_nguon_truong_co_du_cac_trang_va_gioi_han_rieng():
    truong = next(n for n in tt.NGUON if n["id"] == "tnut")
    assert truong["loai"] == "CHINH_THONG" and truong["host"] == "tnut.edu.vn"
    assert any(u.endswith("/blog") for u in truong["trang"]) and any("hoc-phi" in u for u in truong["trang"])
    assert truong["giu"] > max(n["giu"] for n in tt.NGUON if n["id"] not in ("tnut", "tnut_tuyensinh"))  # thông báo của trường giữ lâu hơn tin báo
    assert len({n["id"] for n in tt.NGUON}) == len(tt.NGUON)


def test_thu_thap_ghi_kho_khong_trung_va_dung_mo_ta_khi_trang_rong(tmp_path, monkeypatch):
    dai = "Đây là một đoạn nội dung bài viết tiếng Việt đủ dài để được giữ lại làm bằng chứng. " * 3
    trang = {"https://t.vn/b1.htm": f"<article><p>{dai}</p></article>", "https://t.vn/b2.htm": "<html><body></body></html>"}
    nguon = {"id": "t", "ten": "Nguồn thử", "loai": "CHINH_THONG", "host": "t.vn", "rss": ["https://t.vn/rss"]}
    monkeypatch.setattr(tt, "NGUON", [nguon])
    feed = ("<rss><channel>"
            "<item><title>Bài 1</title><link>https://t.vn/b1.htm</link></item>"
            f"<item><title>Bài 2</title><link>https://t.vn/b2.htm</link><description>{'Mô tả dài của bài hai. ' * 8}</description></item>"
            "<item><title>Bài 3</title><link>https://t.vn/b3.htm</link></item></channel></rss>")

    def gia_tai(self, url, host):
        if url.endswith("/rss"):
            return feed
        if url == "https://t.vn/b3.htm":
            raise OSError("lỗi mạng")
        return trang[url]

    monkeypatch.setattr(tt.MayTai, "tai", gia_tai)
    kho = tmp_path / "con" / "corpus.jsonl"
    assert tt.thu_thap(kho, None, 10, False, 0) == 2  # b3 lỗi thì bỏ qua, các bài khác vẫn được ghi
    dong = [json.loads(d) for d in kho.read_text(encoding="utf-8").splitlines()]
    assert [d["url"] for d in dong] == ["https://t.vn/b1.htm", "https://t.vn/b2.htm"]
    assert dong[1]["text"].startswith("Mô tả dài của bài hai") and dong[0]["loai"] == "CHINH_THONG"
    assert tt.thu_thap(kho, None, 10, False, 0) == 0  # chạy lại không thêm bài trùng
    assert tt.thu_thap(tmp_path / "xem" / "c.jsonl", None, 10, True, 0) == 0 and not (tmp_path / "xem").exists()


def test_trang_khong_dung_duoc_chi_tai_mot_lan_roi_thu_lai_sau_30_ngay(tmp_path, monkeypatch):
    nguon = {"id": "t", "ten": "T", "loai": "CHINH_THONG", "host": "t.vn", "rss": ["https://t.vn/rss"]}
    monkeypatch.setattr(tt, "NGUON", [nguon])
    feed = "<rss><channel><item><title>B</title><link>https://t.vn/rong</link></item></channel></rss>"
    lan_tai = []

    def gia_tai(self, url, host):
        lan_tai.append(url)
        return feed if url.endswith("/rss") else "<html><body></body></html>"

    monkeypatch.setattr(tt.MayTai, "tai", gia_tai)
    kho = tmp_path / "c.jsonl"
    assert tt.thu_thap(kho, None, None, False, 0) == 0 and lan_tai.count("https://t.vn/rong") == 1
    assert "https://t.vn/rong" in json.loads((tmp_path / "bo_qua.json").read_text(encoding="utf-8"))
    tt.thu_thap(kho, None, None, False, 0)
    assert lan_tai.count("https://t.vn/rong") == 1  # lần sau không tải lại
    cu = {"https://t.vn/rong": "2020-01-01T00:00:00"}
    (tmp_path / "bo_qua.json").write_text(json.dumps(cu), encoding="utf-8")
    assert tt.doc_bo_qua(tmp_path / "bo_qua.json") == {}  # quá 30 ngày thì thử lại
    assert tt.doc_bo_qua(tmp_path / "khong-co.json") == {}


def test_thu_thap_xoa_bai_cu_chi_khi_duoc_yeu_cau(tmp_path, monkeypatch):
    nguon = {"id": "t", "ten": "T", "loai": "CHINH_THONG", "host": "t.vn", "rss": ["https://t.vn/rss"], "giu": 2}
    monkeypatch.setattr(tt, "NGUON", [nguon])
    feed = "<rss><channel>" + "".join(f"<item><title>B{i}</title><link>https://t.vn/b{i}</link></item>" for i in range(4)) + "</channel></rss>"
    dai = "Đây là một đoạn nội dung bài viết tiếng Việt đủ dài để được giữ lại làm bằng chứng. " * 3
    monkeypatch.setattr(tt.MayTai, "tai", lambda self, url, host: feed if url.endswith("/rss") else f"<article><p>{dai}</p></article>")
    kho = tmp_path / "c.jsonl"
    assert tt.thu_thap(kho, None, None, False, 0) == 4 and len(kho.read_text(encoding="utf-8").splitlines()) == 4
    tt.thu_thap(tmp_path / "d.jsonl", None, None, False, 0, xoa_bai_cu=True)
    assert [json.loads(x)["url"] for x in (tmp_path / "d.jsonl").read_text(encoding="utf-8").splitlines()] == ["https://t.vn/b2", "https://t.vn/b3"]

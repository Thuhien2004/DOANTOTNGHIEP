"""Lấy văn bản từ tệp Word, PDF (có chữ và bản quét) do người dùng tải lên."""
import base64
import io
import sys
import zipfile

import pytest
from app.core.gioi_han import dat_lai
from app.main import app
from app.services import ocr_service, tep_van_ban
from fastapi import HTTPException
from fastapi.testclient import TestClient

client = TestClient(app)


@pytest.fixture(autouse=True)
def lam_moi():
    dat_lai()
    yield
    dat_lai()


def _b64(du_lieu: bytes) -> str:
    return base64.b64encode(du_lieu).decode()


def _gui(du_lieu: bytes):
    return client.post("/api/analyze/file", json={"file_base64": _b64(du_lieu)})


def _docx(cac_dong=(), bang=None) -> bytes:
    from docx import Document
    d = Document()
    for dong in cac_dong:
        d.add_paragraph(dong)
    if bang:
        t = d.add_table(rows=len(bang), cols=len(bang[0]))
        for i, hang in enumerate(bang):
            for j, o in enumerate(hang):
                t.cell(i, j).text = o
    b = io.BytesIO()
    d.save(b)
    return b.getvalue()


def _pdf_co_chu(van_ban: str) -> bytes:
    """PDF một trang có lớp chữ (phông Helvetica, chỉ ASCII)."""
    luong = f"BT /F1 12 Tf 50 700 Td ({van_ban}) Tj ET".encode()
    doi_tuong = [b"<< /Type /Catalog /Pages 2 0 R >>", b"<< /Type /Pages /Kids [3 0 R] /Count 1 >>",
                 b"<< /Type /Page /Parent 2 0 R /MediaBox [0 0 612 792] /Contents 4 0 R /Resources << /Font << /F1 5 0 R >> >> >>",
                 b"<< /Length %d >>\nstream\n" % len(luong) + luong + b"\nendstream",
                 b"<< /Type /Font /Subtype /Type1 /BaseFont /Helvetica >>"]
    out, vi_tri = bytearray(b"%PDF-1.4\n"), []
    for i, nd in enumerate(doi_tuong, 1):
        vi_tri.append(len(out))
        out += b"%d 0 obj\n" % i + nd + b"\nendobj\n"
    xref = len(out)
    out += b"xref\n0 %d\n0000000000 65535 f \n" % (len(doi_tuong) + 1)
    for v in vi_tri:
        out += b"%010d 00000 n \n" % v
    out += b"trailer\n<< /Size %d /Root 1 0 R >>\nstartxref\n%d\n%%%%EOF" % (len(doi_tuong) + 1, xref)
    return bytes(out)


def _pdf_anh(so_trang: int) -> bytes:
    """PDF chỉ chứa ảnh (không có lớp chữ), giống bản quét."""
    from PIL import Image, ImageDraw
    trang = []
    for i in range(so_trang):
        h = Image.new("RGB", (600, 800), "white")
        ImageDraw.Draw(h).text((50, 50), f"Trang {i + 1}", fill="black")
        trang.append(h)
    b = io.BytesIO()
    trang[0].save(b, "PDF", save_all=True, append_images=trang[1:])
    return b.getvalue()


# ---------- nhận biết loại tệp ----------
def test_phat_hien_loai_theo_noi_dung():
    assert tep_van_ban.phat_hien_loai(b"%PDF-1.7 ...") == "pdf"
    assert tep_van_ban.phat_hien_loai(b"PK\x03\x04....") == "docx"
    assert tep_van_ban.phat_hien_loai(b"\x89PNG\r\n") == "anh"
    assert tep_van_ban.phat_hien_loai(b"") == "anh"


def test_la_chu_tot():
    assert tep_van_ban._la_chu_tot("Thông báo về việc gia hạn thời gian nộp tiền học phí học kỳ 1 năm học 2026-2027.")
    assert not tep_van_ban._la_chu_tot("Ngắn quá")
    assert not tep_van_ban._la_chu_tot("���" * 20)  # lỗi mã hoá phông
    assert not tep_van_ban._la_chu_tot("1234567890 " * 10)  # toàn số, không có chữ


# ---------- Word ----------
def test_doc_docx_gom_doan_van_va_bang():
    du_lieu = _docx(["Thông báo nghỉ học", "Sinh viên được nghỉ ngày 24/11/2026."], bang=[["STT", "Nội dung"], ["1", "Nghỉ Ngày Văn hóa Việt Nam"]])
    van_ban = tep_van_ban.doc_docx(du_lieu)
    assert "Thông báo nghỉ học" in van_ban and "nghỉ ngày 24/11/2026" in van_ban
    assert "STT | Nội dung" in van_ban and "1 | Nghỉ Ngày Văn hóa Việt Nam" in van_ban
    assert van_ban.index("Thông báo nghỉ học") < van_ban.index("STT")  # giữ đúng thứ tự trong tệp


def test_docx_nen_bom_bi_tu_choi():
    b = io.BytesIO()
    with zipfile.ZipFile(b, "w", zipfile.ZIP_DEFLATED) as z:
        z.writestr("word/document.xml", "<w:document/>")
        z.writestr("word/media/bom.bin", b"\0" * (tep_van_ban.TOI_DA_GIAI_NEN + 1))  # nén rất nhỏ nhưng giải ra rất lớn
    assert len(b.getvalue()) < 200_000
    with pytest.raises(HTTPException) as e:
        tep_van_ban.doc_docx(b.getvalue())
    assert e.value.status_code == 422 and "quá lớn khi giải nén" in e.value.detail


def test_zip_khong_phai_word_bi_tu_choi():
    b = io.BytesIO()
    with zipfile.ZipFile(b, "w") as z:
        z.writestr("a.txt", "x")
    with pytest.raises(HTTPException) as e:
        tep_van_ban.doc_docx(b.getvalue())
    assert e.value.status_code == 422 and ".docx" in e.value.detail
    with pytest.raises(HTTPException):
        tep_van_ban.doc_docx(b"PK\x03\x04 hong")


# ---------- PDF ----------
def test_pdf_co_lop_chu_doc_truc_tiep_khong_can_ocr(monkeypatch):
    def khong_duoc_goi(*a, **k):
        raise AssertionError("PDF có chữ không được gọi OCR")
    monkeypatch.setattr(ocr_service, "doc_chu_tu_hinh", khong_duoc_goi)
    kq = tep_van_ban.doc_tep(_pdf_co_chu("Thong bao ve viec gia han nop hoc phi hoc ky 1 nam hoc 2026 2027"))
    assert kq["kind"] == "pdf" and "gia han nop hoc phi" in kq["text"]
    assert (kq["pages_read"], kq["pages_total"], kq["used_ocr"]) == (1, 1, False)


def test_pdf_ban_quet_duoc_dung_thanh_anh_roi_ocr(monkeypatch):
    pytest.importorskip("pypdfium2")
    pytest.importorskip("PIL")
    da_ocr = []
    monkeypatch.setattr(ocr_service, "doc_chu_tu_hinh", lambda hinh, gioi_han=None: da_ocr.append(hinh.size) or "Nội dung bản quét")
    kq = tep_van_ban.doc_tep(_pdf_anh(1))
    assert kq["text"] == "Nội dung bản quét" and kq["used_ocr"] is True and len(da_ocr) == 1
    assert max(da_ocr[0]) <= tep_van_ban.CANH_DAI_NHAT_PX


def test_pdf_chi_doc_toi_da_10_trang(monkeypatch):
    pytest.importorskip("pypdfium2")
    pytest.importorskip("PIL")
    dem = []
    monkeypatch.setattr(ocr_service, "doc_chu_tu_hinh", lambda hinh, gioi_han=None: dem.append(1) or "Trang chữ")
    kq = tep_van_ban.doc_tep(_pdf_anh(12))
    assert (kq["pages_read"], kq["pages_total"]) == (10, 12) and len(dem) == 10


def test_pdf_ban_quet_thieu_pypdfium2_bao_503(monkeypatch):
    pytest.importorskip("PIL")
    monkeypatch.setitem(sys.modules, "pypdfium2", None)  # import sẽ ném ImportError
    with pytest.raises(HTTPException) as e:
        tep_van_ban.doc_tep(_pdf_anh(1))
    assert e.value.status_code == 503 and "chưa được cài đặt" in e.value.detail


def test_pdf_hong_bi_tu_choi():
    with pytest.raises(HTTPException) as e:
        tep_van_ban.doc_tep(b"%PDF-1.4 day khong phai pdf that su")
    assert e.value.status_code == 422


def test_pdf_co_mat_khau_bi_tu_choi():
    from pypdf import PdfReader, PdfWriter
    w = PdfWriter(clone_from=PdfReader(io.BytesIO(_pdf_co_chu("Van ban bi bao ve bang mat khau cua nguoi dung"))))
    try:
        w.encrypt("matkhau", algorithm="RC4-128")
    except Exception:
        pytest.skip("Môi trường thiếu thư viện mã hoá PDF")
    b = io.BytesIO()
    w.write(b)
    with pytest.raises(HTTPException) as e:
        tep_van_ban.doc_tep(b.getvalue())
    assert e.value.status_code == 422 and "mật khẩu" in e.value.detail


# ---------- đường dẫn API ----------
def test_api_tep_word_thanh_cong():
    r = _gui(_docx(["Nhà trường thông báo gia hạn nộp học phí."]))
    d = r.json()
    assert r.status_code == 200 and d["kind"] == "docx" and "gia hạn nộp học phí" in d["text"]
    assert d["truncated"] is False and d["pages_read"] is None and d["used_ocr"] is False


def test_api_tep_pdf_thanh_cong():
    d = _gui(_pdf_co_chu("Thong bao ve viec gia han nop hoc phi hoc ky 1 nam hoc 2026 2027")).json()
    assert d["kind"] == "pdf" and d["pages_total"] == 1


def test_api_cat_van_ban_qua_dai():
    r = _gui(_docx(["Câu chữ dài mãi không hết. " * 1000]))
    d = r.json()
    assert r.status_code == 200 and d["truncated"] is True and len(d["text"]) == 20000


def test_api_tep_rong_hoac_khong_co_chu():
    assert _gui(_docx([])).status_code == 422
    assert client.post("/api/analyze/file", json={"file_base64": "!!!khong-phai-base64!!!"}).status_code == 422


def test_api_tep_qua_lon():
    r = client.post("/api/analyze/file", json={"file_base64": _b64(b"%PDF-" + b"x" * tep_van_ban.TOI_DA_BYTE)})
    assert r.status_code == 422 and "quá lớn" in r.json()["detail"]


def test_api_tep_doc_cu_khong_phai_anh_bi_tu_choi():
    pytest.importorskip("PIL")
    r = _gui(b"\xd0\xcf\x11\xe0\xa1\xb1\x1a\xe1" + b"\0" * 100)  # tệp .doc đời cũ (OLE)
    assert r.status_code == 422


def test_api_gioi_han_tan_suat():
    du_lieu = _docx(["Văn bản thử giới hạn tần suất."])
    ma = [_gui(du_lieu).status_code for _ in range(11)]
    assert ma[:10] == [200] * 10 and ma[10] == 429

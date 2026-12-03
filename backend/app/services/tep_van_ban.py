"""Lấy văn bản từ tệp người dùng tải lên: Word (.docx), PDF (có lớp chữ hoặc bản quét) và ảnh.

Loại tệp được nhận biết bằng nội dung đầu tệp, không tin tên tệp hay loại do trình duyệt khai báo.
Word và PDF có lớp chữ được đọc trực tiếp (không cần OCR); trang PDF không có chữ (bản quét) được dựng thành ảnh rồi OCR.
Tệp không được lưu lại: đọc xong là bỏ. Văn bản chỉ điền vào ô nhập để người dùng xem lại rồi mới kiểm tra.
"""
import io
import unicodedata
import zipfile

from fastapi import HTTPException, status

from app.services import ocr_service

TOI_DA_BYTE = 10_000_000
TOI_DA_TRANG = 10
TOI_DA_GIAI_NEN = 40_000_000  # tổng dung lượng sau giải nén của .docx (chống tệp nén "bom")
TOI_DA_MUC_ZIP = 2000
TOI_THIEU_CHU_MOI_TRANG = 30  # trang có ít chữ hơn mức này coi là trang ảnh quét
CANH_DAI_NHAT_PX = 3000  # trang PDF dựng thành ảnh có cạnh dài tối đa chừng này điểm ảnh
TI_LE_DUNG_ANH = 2.5
GIOI_HAN_GIAY_MOI_TRANG = 60

_HUONG_DAN_THIEU_THU_VIEN = "Chức năng đọc tệp Word/PDF chưa được cài đặt trên máy chủ (cần python-docx, pypdf; PDF bản quét cần thêm pypdfium2)."


def _loi(thong_diep: str, ma: int = status.HTTP_422_UNPROCESSABLE_CONTENT) -> HTTPException:
    return HTTPException(ma, thong_diep)


def phat_hien_loai(du_lieu: bytes) -> str:
    """'pdf', 'docx' (tệp zip, kiểm tra kỹ hơn khi đọc) hoặc 'anh' (để bước OCR tự kiểm tra)."""
    if du_lieu[:5] == b"%PDF-":
        return "pdf"
    if du_lieu[:4] == b"PK\x03\x04":
        return "docx"
    return "anh"


def _la_chu_tot(van_ban: str) -> bool:
    """Trang có lớp chữ dùng được: đủ chữ cái và không bị lỗi mã hoá phông (ký tự lạ, ô vuông...)."""
    khong_trang = [c for c in van_ban if not c.isspace()]
    if len(khong_trang) < TOI_THIEU_CHU_MOI_TRANG:
        return False
    chu = sum(c.isalpha() for c in khong_trang)
    la = sum(c == "�" or unicodedata.category(c) in ("Co", "Cn", "Cc") for c in khong_trang)
    return chu >= 0.4 * len(khong_trang) and la <= 0.05 * len(khong_trang)


def doc_docx(du_lieu: bytes) -> str:
    try:
        from docx import Document
        from docx.table import Table
        from docx.text.paragraph import Paragraph
    except ImportError:
        raise _loi(_HUONG_DAN_THIEU_THU_VIEN, status.HTTP_503_SERVICE_UNAVAILABLE)
    try:
        with zipfile.ZipFile(io.BytesIO(du_lieu)) as z:
            muc = z.infolist()
            if len(muc) > TOI_DA_MUC_ZIP or sum(m.file_size for m in muc) > TOI_DA_GIAI_NEN:
                raise _loi("Tệp Word quá lớn khi giải nén.")
            if "word/document.xml" not in z.namelist():
                raise _loi("Tệp không phải tệp Word (.docx) hợp lệ. Tệp .doc đời cũ cần lưu lại thành .docx.")
        tai_lieu = Document(io.BytesIO(du_lieu))
    except HTTPException:
        raise
    except (zipfile.BadZipFile, KeyError, ValueError, OSError):
        raise _loi("Không đọc được tệp Word (tệp hỏng hoặc không đúng định dạng .docx).")
    dong: list[str] = []
    for phan_tu in tai_lieu.element.body.iterchildren():
        if phan_tu.tag.endswith("}p"):
            dong.append(Paragraph(phan_tu, tai_lieu).text.strip())
        elif phan_tu.tag.endswith("}tbl"):
            for hang in Table(phan_tu, tai_lieu).rows:
                o = [c.text.strip().replace("\n", " ") for c in hang.cells]
                dong.append(" | ".join(dict.fromkeys(x for x in o if x)))  # ô gộp lặp lại cùng một nội dung
    return "\n".join(d for d in dong if d)


def doc_pdf(du_lieu: bytes) -> tuple[str, int, int, bool]:
    """(văn bản, số trang đã đọc, tổng số trang, có dùng OCR)."""
    try:
        from pypdf import PdfReader
        from pypdf.errors import PyPdfError
    except ImportError:
        raise _loi(_HUONG_DAN_THIEU_THU_VIEN, status.HTTP_503_SERVICE_UNAVAILABLE)
    try:
        doc = PdfReader(io.BytesIO(du_lieu))
        if doc.is_encrypted and not doc.decrypt(""):
            raise _loi("Tệp PDF được bảo vệ bằng mật khẩu nên không đọc được.")
        tong = len(doc.pages)
    except HTTPException:
        raise
    except (PyPdfError, ValueError, OSError, KeyError, RecursionError):
        raise _loi("Không đọc được tệp PDF (tệp hỏng hoặc không đúng định dạng).")
    doc_trang = min(tong, TOI_DA_TRANG)
    cac_trang: list[str | None] = []
    for i in range(doc_trang):
        try:
            van_ban = doc.pages[i].extract_text() or ""
        except Exception:  # pypdf có thể gặp nhiều lỗi khác nhau ở tệp lạ: coi như trang không có chữ
            van_ban = ""
        cac_trang.append(van_ban if _la_chu_tot(van_ban) else None)
    can_ocr = [i for i, t in enumerate(cac_trang) if t is None]
    if can_ocr:
        for i, van_ban in zip(can_ocr, _ocr_cac_trang(du_lieu, can_ocr), strict=True):
            cac_trang[i] = van_ban
    return "\n\n".join(t.strip() for t in cac_trang if t and t.strip()), doc_trang, tong, bool(can_ocr)


def _ocr_cac_trang(du_lieu: bytes, chi_so: list[int]) -> list[str]:
    try:
        import pypdfium2 as pdfium
    except ImportError:
        raise _loi(_HUONG_DAN_THIEU_THU_VIEN, status.HTTP_503_SERVICE_UNAVAILABLE)
    try:
        tai_lieu = pdfium.PdfDocument(du_lieu)
    except (pdfium.PdfiumError, ValueError, OSError):
        raise _loi("Không đọc được tệp PDF để nhận dạng chữ.")
    ket_qua = []
    try:
        for i in chi_so:
            trang = tai_lieu[i]
            rong, cao = trang.get_size()
            ti_le = min(TI_LE_DUNG_ANH, CANH_DAI_NHAT_PX / max(rong, cao, 1))
            hinh = trang.render(scale=ti_le).to_pil()
            ket_qua.append(ocr_service.doc_chu_tu_hinh(hinh, GIOI_HAN_GIAY_MOI_TRANG))
    except pdfium.PdfiumError:
        raise _loi("Không dựng được trang PDF để nhận dạng chữ.")
    finally:
        tai_lieu.close()
    return ket_qua


def doc_tep(du_lieu: bytes) -> dict:
    """{text, kind, pages_read, pages_total, used_ocr}: văn bản chưa cắt theo giới hạn ký tự của hệ thống."""
    loai = phat_hien_loai(du_lieu)
    trang_doc = tong = None
    dung_ocr = False
    if loai == "pdf":
        van_ban, trang_doc, tong, dung_ocr = doc_pdf(du_lieu)
    elif loai == "docx":
        van_ban = doc_docx(du_lieu)
    else:
        if len(du_lieu) > ocr_service.TOI_DA_BYTE:
            raise _loi(f"Ảnh quá lớn (tối đa {ocr_service.TOI_DA_BYTE // 1_000_000} MB).")
        van_ban, dung_ocr = ocr_service.nhan_dang(du_lieu), True
    van_ban = ocr_service.lam_sach(van_ban)
    if not van_ban:
        raise _loi("Không lấy được chữ trong tệp. Tệp có thể trống hoặc là ảnh quá mờ; hãy thử tệp rõ hơn hoặc dán nội dung trực tiếp.")
    return {"text": van_ban, "kind": loai, "pages_read": trang_doc, "pages_total": tong, "used_ocr": dung_ocr}

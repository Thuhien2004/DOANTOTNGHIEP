"""Nhận dạng chữ trong ảnh (OCR) bằng Tesseract. Thư viện là tùy chọn: thiếu thì báo 503 kèm hướng dẫn cài.

Cài đặt: pip install -r requirements-ocr.txt, cài chương trình Tesseract và gói ngôn ngữ tiếng Việt (vie).
Văn bản nhận dạng được chỉ điền vào ô nhập để người dùng xem lại, rồi mới đi qua luồng kiểm tra thông thường.
"""
import base64
import binascii
import io
import os
import re
import shutil
from pathlib import Path

from fastapi import HTTPException, status

TOI_DA_BYTE = 5_000_000
TOI_DA_DIEM_ANH = 25_000_000  # chống ảnh "bom" giải nén
NGON_NGU = "vie"
HUONG_DAN_CAI = ("Chức năng nhận dạng chữ trong ảnh chưa được cài đặt trên máy chủ "
                 "(cần Pillow, pytesseract, chương trình Tesseract và gói ngôn ngữ vie).")
THU_MUC_NGON_NGU = Path(__file__).resolve().parents[2] / "tessdata"  # chứa vie.traineddata đi kèm dự án
DUONG_TESSERACT_WINDOWS = (r"C:\Program Files\Tesseract-OCR\tesseract.exe", r"C:\Program Files (x86)\Tesseract-OCR\tesseract.exe")


def giai_ma_base64(du_lieu: str, toi_da_byte: int = TOI_DA_BYTE, ten: str = "Ảnh") -> bytes:
    if du_lieu.startswith("data:"):
        du_lieu = du_lieu.split(",", 1)[-1]
    try:
        anh = base64.b64decode(du_lieu, validate=True)
    except (binascii.Error, ValueError):
        raise HTTPException(status.HTTP_422_UNPROCESSABLE_CONTENT, f"Dữ liệu {ten.lower()} không hợp lệ.")
    if len(anh) > toi_da_byte:
        raise HTTPException(status.HTTP_422_UNPROCESSABLE_CONTENT, f"{ten} quá lớn (tối đa {toi_da_byte // 1_000_000} MB).")
    if not anh:
        raise HTTPException(status.HTTP_422_UNPROCESSABLE_CONTENT, f"Dữ liệu {ten.lower()} trống.")
    return anh


def lam_sach(van_ban: str) -> str:
    dong = [re.sub(r"[ \t]+", " ", d).strip() for d in van_ban.splitlines()]
    return re.sub(r"\n{3,}", "\n\n", "\n".join(dong)).strip()


def _chuan_bi_tesseract(pytesseract) -> None:
    """Dùng gói tiếng Việt đi kèm dự án nếu máy chưa đặt TESSDATA_PREFIX; tìm chương trình ở nơi cài mặc định nếu chưa có trong PATH."""
    if not os.environ.get("TESSDATA_PREFIX") and (THU_MUC_NGON_NGU / f"{NGON_NGU}.traineddata").exists():
        os.environ["TESSDATA_PREFIX"] = str(THU_MUC_NGON_NGU)
    if shutil.which("tesseract") is None:
        for duong in DUONG_TESSERACT_WINDOWS:
            if os.path.exists(duong):
                getattr(pytesseract, "pytesseract", pytesseract).tesseract_cmd = duong
                break


def doc_chu_tu_hinh(hinh, gioi_han_giay: int | None = None) -> str:
    """Chữ nhận dạng được trong một ảnh PIL (có thể rỗng). Thiếu thư viện hoặc chương trình Tesseract thì báo 503."""
    try:
        import pytesseract
    except ImportError:
        raise HTTPException(status.HTTP_503_SERVICE_UNAVAILABLE, HUONG_DAN_CAI)
    _chuan_bi_tesseract(pytesseract)
    them = {"timeout": gioi_han_giay} if gioi_han_giay else {}
    try:
        return lam_sach(pytesseract.image_to_string(hinh, lang=NGON_NGU, **them))
    except (pytesseract.TesseractNotFoundError, pytesseract.TesseractError):
        raise HTTPException(status.HTTP_503_SERVICE_UNAVAILABLE, HUONG_DAN_CAI)
    except RuntimeError:  # pytesseract báo quá thời gian bằng RuntimeError
        raise HTTPException(status.HTTP_422_UNPROCESSABLE_CONTENT, "Nhận dạng chữ mất quá nhiều thời gian. Vui lòng thử tệp nhỏ hơn.")


def nhan_dang(anh: bytes) -> str:
    try:
        import pytesseract
        from PIL import Image, UnidentifiedImageError
    except ImportError:
        raise HTTPException(status.HTTP_503_SERVICE_UNAVAILABLE, HUONG_DAN_CAI)
    _chuan_bi_tesseract(pytesseract)
    Image.MAX_IMAGE_PIXELS = TOI_DA_DIEM_ANH
    try:
        Image.open(io.BytesIO(anh)).verify()
        hinh = Image.open(io.BytesIO(anh))
        hinh.load()
    except (UnidentifiedImageError, OSError, Image.DecompressionBombError, SyntaxError):
        raise HTTPException(status.HTTP_422_UNPROCESSABLE_CONTENT, "Tệp không phải ảnh hợp lệ hoặc quá lớn.")
    try:
        van_ban = lam_sach(pytesseract.image_to_string(hinh, lang=NGON_NGU))
    except (pytesseract.TesseractNotFoundError, pytesseract.TesseractError):
        raise HTTPException(status.HTTP_503_SERVICE_UNAVAILABLE, HUONG_DAN_CAI)
    if not van_ban:
        raise HTTPException(status.HTTP_422_UNPROCESSABLE_CONTENT,
                            "Không nhận dạng được chữ trong ảnh. Vui lòng thử ảnh rõ hơn hoặc dán nội dung trực tiếp.")
    return van_ban

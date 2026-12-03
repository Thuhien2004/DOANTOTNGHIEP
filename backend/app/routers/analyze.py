"""API kiểm tra văn bản của người dùng (mục 5.2.2, 5.4)."""
from fastapi import APIRouter, Depends
from fastapi.security import HTTPAuthorizationCredentials, HTTPBearer
from sqlalchemy.exc import SQLAlchemyError
from sqlalchemy.orm import Session

from app.core.db import get_db
from app.core.deps import get_current_user
from app.core.gioi_han import gioi_han_yeu_cau, tao_gioi_han
from app.models.user import User
from app.schemas.analyze import (
    AnalyzeResult,
    AnalyzeTextRequest,
    ExtractUrlRequest,
    ExtractUrlResult,
    FileRequest,
    FileTextResult,
    ImageRequest,
    ImageTextResult,
)
from app.services import analyze_service, kiem_tra_van_ban, lay_bai_viet, ocr_service, tep_van_ban, uy_tin_ten_mien

gioi_han_lay_link = tao_gioi_han("lay_link", 10)
gioi_han_anh = tao_gioi_han("ocr", 10)
gioi_han_tep = tao_gioi_han("tep", 10)
router = APIRouter(prefix="/api", tags=["Người dùng - Kiểm tra văn bản"])
bearer_tuy_chon = HTTPBearer(auto_error=False)


def nguoi_dung_tuy_chon(
    credentials: HTTPAuthorizationCredentials | None = Depends(bearer_tuy_chon),
    db: Session = Depends(get_db),
) -> User | None:
    """Không có token thì coi là khách; có token thì phải hợp lệ."""
    if credentials is None:
        return None
    return get_current_user(credentials, db)


@router.post("/analyze/url", response_model=ExtractUrlResult)
def lay_tu_link(body: ExtractUrlRequest, db: Session = Depends(get_db),
                _gioi_han: None = Depends(gioi_han_lay_link)):
    """Lấy nội dung bài viết từ link để người dùng xem lại rồi mới kiểm tra."""
    ket_qua = lay_bai_viet.lay_bai_viet(body.url, kiem_tra_van_ban.GIOI_HAN_KY_TU)
    try:
        ket_qua["reputation"] = uy_tin_ten_mien.tra_cuu(db, ket_qua["url"])
    except SQLAlchemyError:  # phần phụ (ví dụ CSDL chưa chạy migration): không để làm hỏng việc lấy bài
        db.rollback()
        ket_qua["reputation"] = None
    return ket_qua


@router.post("/analyze/image", response_model=ImageTextResult)
def lay_tu_anh(body: ImageRequest, _gioi_han: None = Depends(gioi_han_anh)):
    """Nhận dạng chữ trong ảnh (ví dụ ảnh chụp màn hình bài đăng) để người dùng xem lại rồi mới kiểm tra."""
    van_ban = ocr_service.nhan_dang(ocr_service.giai_ma_base64(body.image_base64))
    bi_cat = len(van_ban) > kiem_tra_van_ban.GIOI_HAN_KY_TU
    return {"text": van_ban[:kiem_tra_van_ban.GIOI_HAN_KY_TU], "truncated": bi_cat}


@router.post("/analyze/file", response_model=FileTextResult)
def lay_tu_tep(body: FileRequest, _gioi_han: None = Depends(gioi_han_tep)):
    """Lấy văn bản từ tệp Word, PDF hoặc ảnh để người dùng xem lại rồi mới kiểm tra."""
    ket_qua = tep_van_ban.doc_tep(ocr_service.giai_ma_base64(body.file_base64, tep_van_ban.TOI_DA_BYTE, "Tệp"))
    van_ban = ket_qua.pop("text")
    return {**ket_qua, "text": van_ban[:kiem_tra_van_ban.GIOI_HAN_KY_TU], "truncated": len(van_ban) > kiem_tra_van_ban.GIOI_HAN_KY_TU}


@router.post("/analyze/text", response_model=AnalyzeResult)
def kiem_tra(
    body: AnalyzeTextRequest,
    db: Session = Depends(get_db),
    user: User | None = Depends(nguoi_dung_tuy_chon),
    _gioi_han: None = Depends(gioi_han_yeu_cau),
):
    van_ban, da_chuan_hoa = kiem_tra_van_ban.chuan_hoa_dau_vao(body.text)
    ket_qua = analyze_service.kiem_tra(db, van_ban, user.user_id if user else None)
    if da_chuan_hoa:
        ket_qua["original_text"] = body.text
    return ket_qua

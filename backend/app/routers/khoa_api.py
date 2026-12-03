"""API khóa API: quản lý (quản trị viên) và điểm vào công khai /api/v1 dành cho bên thứ ba."""
from fastapi import APIRouter, Depends
from sqlalchemy.orm import Session

from app.core.db import get_db
from app.core.deps import require_role
from app.core.gioi_han import tao_gioi_han
from app.models.nang_cao import ApiKey
from app.models.user import User
from app.schemas.analyze import AnalyzeResult, AnalyzeTextRequest
from app.schemas.nang_cao import ApiKeyCreate, ApiKeyCreated, ApiKeyOut
from app.services import analyze_service, khoa_api_service, kiem_tra_van_ban

quan_ly = APIRouter(prefix="/api/admin/api-keys", tags=["Quản trị - Khóa API"])
v1 = APIRouter(prefix="/api/v1", tags=["API công khai (khóa API)"])
quyen = require_role("ADMIN")
gioi_han_v1 = tao_gioi_han("api_v1", 120)  # chặn dồn dập; hạn mức ngày tính riêng theo khóa


@quan_ly.get("")
def danh_sach(db: Session = Depends(get_db), _u: User = Depends(quyen)):
    return {"items": [ApiKeyOut.model_validate(k) for k in khoa_api_service.liet_ke(db)]}


@quan_ly.post("", response_model=ApiKeyCreated, status_code=201)
def tao(body: ApiKeyCreate, db: Session = Depends(get_db), u: User = Depends(quyen)):
    k, khoa = khoa_api_service.tao(db, u.user_id, body.name, body.daily_quota)
    return ApiKeyCreated(**ApiKeyOut.model_validate(k).model_dump(), key=khoa)


@quan_ly.delete("/{key_id}", status_code=204)
def thu_hoi(key_id: int, db: Session = Depends(get_db), u: User = Depends(quyen)):
    khoa_api_service.thu_hoi(db, key_id, u.user_id)


@v1.post("/analyze", response_model=AnalyzeResult, dependencies=[Depends(gioi_han_v1)])
def phan_tich(body: AnalyzeTextRequest, db: Session = Depends(get_db),
              _k: ApiKey = Depends(khoa_api_service.xac_thuc)):
    """Kiểm tra văn bản bằng khóa API. Kết quả không được lưu vào lịch sử của ai."""
    van_ban, da_chuan_hoa = kiem_tra_van_ban.chuan_hoa_dau_vao(body.text)
    kq = analyze_service.kiem_tra(db, van_ban, None)
    if da_chuan_hoa:
        kq["original_text"] = body.text
    return kq


@v1.get("/usage")
def su_dung(db: Session = Depends(get_db), k: ApiKey = Depends(khoa_api_service.xac_thuc)):
    """Số yêu cầu đã dùng hôm nay (lần gọi này cũng được tính)."""
    return {"name": k.name, "daily_quota": k.daily_quota, "used_today": khoa_api_service.dung_hom_nay(db, k)}

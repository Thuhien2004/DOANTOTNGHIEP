"""API chạy chính sách lưu trữ, chỉ dành cho ADMIN (mục 5.2.4)."""
from fastapi import APIRouter, Depends
from sqlalchemy.orm import Session

from app.core.db import get_db
from app.core.deps import require_role
from app.models.user import User
from app.schemas.retention import RetentionResult
from app.services import retention_service

router = APIRouter(prefix="/api/admin/retention", tags=["Quản trị viên - Lưu trữ"])
quyen_admin = require_role("ADMIN")


@router.post("/run", response_model=RetentionResult)
def chay(db: Session = Depends(get_db), admin: User = Depends(quyen_admin)):
    return RetentionResult(**retention_service.chay_chinh_sach(db, admin.user_id))

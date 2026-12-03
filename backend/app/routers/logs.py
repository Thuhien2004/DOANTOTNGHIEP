"""API xem nhật ký hệ thống, chỉ dành cho ADMIN (mục 5.2.4)."""
from fastapi import APIRouter, Depends, Query
from sqlalchemy.orm import Session

from app.core.db import get_db
from app.core.deps import require_role
from app.models.user import User
from app.schemas.logs import LogItem, LogPage
from app.services import log_service

router = APIRouter(prefix="/api/admin/logs", tags=["Quản trị viên - Nhật ký"])
quyen_admin = require_role("ADMIN")


@router.get("", response_model=LogPage)
def xem_nhat_ky(
    action: str | None = Query(None),
    page: int = Query(1, ge=1),
    size: int = Query(50, ge=1, le=200),
    db: Session = Depends(get_db),
    admin: User = Depends(quyen_admin),
):
    items, total = log_service.liet_ke_nhat_ky(db, action, page, size)
    return LogPage(
        items=[LogItem.model_validate(i) for i in items],
        total=total,
        page=page,
        size=size,
    )

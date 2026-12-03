"""API thống kê vận hành và theo dõi lệch dữ liệu."""
from fastapi import APIRouter, Depends, Query
from sqlalchemy.orm import Session

from app.core.db import get_db
from app.core.deps import require_role
from app.models.user import User
from app.services import thong_ke_service

router = APIRouter(prefix="/api/stats", tags=["Thống kê"])


@router.get("/overview")
def tong_quan(days: int = Query(30, ge=1, le=365), db: Session = Depends(get_db),
              _u: User = Depends(require_role("MODERATOR", "ADMIN"))):
    return thong_ke_service.tong_quan(db, days)


@router.get("/drift")
def lech_du_lieu(recent_days: int = Query(7, ge=1, le=90), baseline_days: int = Query(30, ge=2, le=365),
                 db: Session = Depends(get_db), _u: User = Depends(require_role("ADMIN"))):
    return thong_ke_service.lech_du_lieu(db, recent_days, max(baseline_days, recent_days + 1))

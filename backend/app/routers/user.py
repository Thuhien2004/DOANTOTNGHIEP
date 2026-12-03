"""API người dùng: lịch sử kiểm tra, kết quả, đóng góp (mục 5.2.2)."""
from fastapi import APIRouter, Depends, Query
from sqlalchemy.orm import Session

from app.core.db import get_db
from app.core.deps import get_current_user
from app.models.user import User
from app.schemas.moderation import ContributionPage, ContributionSummary
from app.schemas.user_api import CheckResult, ContributionCreate, HistoryItem, HistoryPage
from app.services import user_service

router = APIRouter(tags=["Người dùng"])


@router.get("/api/history", response_model=HistoryPage)
def lich_su(
    page: int = Query(1, ge=1),
    size: int = Query(20, ge=1, le=100),
    db: Session = Depends(get_db),
    user: User = Depends(get_current_user),
):
    items, total = user_service.lich_su(db, user.user_id, page, size)
    return HistoryPage(
        items=[HistoryItem.model_validate(i) for i in items],
        total=total,
        page=page,
        size=size,
    )


@router.get("/api/result/{history_id}", response_model=CheckResult)
def ket_qua(history_id: int, db: Session = Depends(get_db), user: User = Depends(get_current_user)):
    return user_service.ket_qua(db, user.user_id, history_id)


@router.post("/api/contributions", response_model=ContributionSummary, status_code=201)
def gui_dong_gop(body: ContributionCreate, db: Session = Depends(get_db),
                 user: User = Depends(get_current_user)):
    return user_service.tao_dong_gop(db, user.user_id, body)


@router.get("/api/contributions/mine", response_model=ContributionPage)
def dong_gop_cua_toi(
    page: int = Query(1, ge=1),
    size: int = Query(20, ge=1, le=100),
    db: Session = Depends(get_db),
    user: User = Depends(get_current_user),
):
    items, total = user_service.dong_gop_cua_toi(db, user.user_id, page, size)
    return ContributionPage(
        items=[ContributionSummary.model_validate(i) for i in items],
        total=total,
        page=page,
        size=size,
    )

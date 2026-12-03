"""API kiểm duyệt đóng góp, dành cho MODERATOR và ADMIN (mục 5.2.2)."""
from fastapi import APIRouter, Depends, Query
from sqlalchemy.orm import Session

from app.core.db import get_db
from app.core.deps import require_role
from app.models.user import User
from app.schemas.moderation import (
    ContributionDetail,
    ContributionPage,
    ContributionSummary,
    DecisionRequest,
)
from app.services import moderation_service

router = APIRouter(prefix="/api/moderation/contributions", tags=["Kiểm duyệt viên"])
quyen_kiem_duyet = require_role("MODERATOR", "ADMIN")


@router.get("", response_model=ContributionPage)
def danh_sach(
    status_filter: str | None = Query(None, alias="status"),
    type_filter: str | None = Query(None, alias="type"),
    page: int = Query(1, ge=1),
    size: int = Query(50, ge=1, le=100),
    db: Session = Depends(get_db),
    user: User = Depends(quyen_kiem_duyet),
):
    items, total = moderation_service.liet_ke(db, status_filter, type_filter, page, size)
    return ContributionPage(
        items=[ContributionSummary.model_validate(i) for i in items],
        total=total,
        page=page,
        size=size,
    )


@router.get("/{contribution_id}", response_model=ContributionDetail)
def chi_tiet(contribution_id: int, db: Session = Depends(get_db),
             user: User = Depends(quyen_kiem_duyet)):
    contribution, goc = moderation_service.lay_chi_tiet(db, contribution_id)
    detail = ContributionDetail.model_validate(contribution)
    detail.original_result = goc
    return detail


@router.post("/{contribution_id}/decision", response_model=ContributionSummary)
def quyet_dinh(contribution_id: int, body: DecisionRequest, db: Session = Depends(get_db),
               user: User = Depends(quyen_kiem_duyet)):
    return moderation_service.quyet_dinh(db, contribution_id, body, user.user_id)

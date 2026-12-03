"""API quản lý luật mẫu, dành cho MODERATOR và ADMIN (mục 5.2.3)."""
from fastapi import APIRouter, Depends, Query
from sqlalchemy.orm import Session

from app.core.db import get_db
from app.core.deps import require_role
from app.models.user import User
from app.schemas.rules import (
    RuleBody,
    RuleCheckRequest,
    RuleCheckResponse,
    RuleHistoryResponse,
    RuleListResponse,
    RuleResponse,
    RuleStatusRequest,
)
from app.services import rule_service

router = APIRouter(prefix="/api/rules", tags=["Quản lý luật mẫu"])
quyen_quan_ly_luat = require_role("MODERATOR", "ADMIN")


@router.get("", response_model=RuleListResponse)
def danh_sach(
    status_filter: str | None = Query(None, alias="status"),
    db: Session = Depends(get_db),
    user: User = Depends(quyen_quan_ly_luat),
):
    return {"items": [RuleResponse.model_validate(r) for r in rule_service.liet_ke(db, status_filter)]}


@router.post("", response_model=RuleResponse, status_code=201)
def tao(body: RuleBody, db: Session = Depends(get_db), user: User = Depends(quyen_quan_ly_luat)):
    return RuleResponse.model_validate(rule_service.tao_luat(db, body, user.user_id))


@router.post("/check", response_model=RuleCheckResponse)
def kiem_tra(body: RuleCheckRequest, db: Session = Depends(get_db),
             user: User = Depends(quyen_quan_ly_luat)):
    return rule_service.kiem_tra_luat(db, body)


@router.put("/{rule_id}", response_model=RuleResponse)
def sua(rule_id: int, body: RuleBody, db: Session = Depends(get_db),
        user: User = Depends(quyen_quan_ly_luat)):
    return RuleResponse.model_validate(rule_service.sua_luat(db, rule_id, body, user.user_id))


@router.patch("/{rule_id}/status", response_model=RuleResponse)
def doi_trang_thai(rule_id: int, body: RuleStatusRequest, db: Session = Depends(get_db),
                   user: User = Depends(quyen_quan_ly_luat)):
    return RuleResponse.model_validate(
        rule_service.doi_trang_thai(db, rule_id, body.status, user.user_id)
    )


@router.get("/{rule_id}/history", response_model=RuleHistoryResponse)
def lich_su(rule_id: int, db: Session = Depends(get_db), user: User = Depends(quyen_quan_ly_luat)):
    return {"items": rule_service.lich_su_luat(db, rule_id)}

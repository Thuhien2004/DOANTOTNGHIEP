"""Nghiệp vụ API người dùng: lịch sử, kết quả và đóng góp (mục 5.2.2)."""
import json

from fastapi import HTTPException, status
from sqlalchemy.orm import Session

from app.models.check_history import CheckHistory
from app.models.contribution import Contribution
from app.schemas.user_api import CheckResult, ContributionCreate
from app.services import thong_bao_truong
from app.services.analyze_service import ly_do_va_khuyen_nghi


def lich_su(db: Session, user_id: int, page: int, size: int) -> tuple[list[CheckHistory], int]:
    query = db.query(CheckHistory).filter(CheckHistory.user_id == user_id)
    total = query.count()
    items = (
        query.order_by(CheckHistory.created_at.desc(), CheckHistory.history_id.desc())
        .offset((page - 1) * size)
        .limit(size)
        .all()
    )
    return items, total


def _lay_luot_kiem_tra(db: Session, user_id: int, history_id: int) -> CheckHistory:
    luot = (
        db.query(CheckHistory)
        .filter(CheckHistory.history_id == history_id, CheckHistory.user_id == user_id)
        .first()
    )
    if luot is None:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "Không tìm thấy kết quả kiểm tra")
    return luot


def ket_qua(db: Session, user_id: int, history_id: int) -> CheckResult:
    luot = _lay_luot_kiem_tra(db, user_id, history_id)
    chi_tiet = json.loads(luot.details)
    ly_do, khuyen_nghi = ly_do_va_khuyen_nghi(
        luot.content_type, luot.risk_level, luot.result_status, chi_tiet
    )
    return CheckResult(
        history_id=luot.history_id,
        text=luot.input_text,
        risk_level=luot.risk_level,
        content_type=luot.content_type,
        result_status=luot.result_status,
        details=chi_tiet,
        incomplete_reason=ly_do,
        spans=chi_tiet.get("spans", []),
        explanation=chi_tiet.get("explanation"),
        matched_rules=chi_tiet.get("matched_rules", []),
        evidence=chi_tiet.get("evidence", []),
        claims=chi_tiet.get("claims", []),
        advice=khuyen_nghi,
        school_notice=thong_bao_truong.tao(luot.input_text, chi_tiet.get("evidence", []), luot.result_status, chi_tiet.get("claims", [])),
        created_at=luot.created_at,
    )


def tao_dong_gop(db: Session, user_id: int, body: ContributionCreate) -> Contribution:
    if body.type == "WRONG_RESULT":
        if body.history_id is None:
            raise HTTPException(status.HTTP_400_BAD_REQUEST, "Thiếu mã kết quả cần báo sai")
        luot = _lay_luot_kiem_tra(db, user_id, body.history_id)
        noi_dung, lich_su_id = luot.input_text, luot.history_id
    else:
        if not body.content or not body.content.strip():
            raise HTTPException(status.HTTP_400_BAD_REQUEST, "Vui lòng nhập nội dung")
        noi_dung, lich_su_id = body.content.strip(), None

    contribution = Contribution(
        user_id=user_id,
        type=body.type,
        history_id=lich_su_id,
        content=noi_dung,
        suggested_label=body.suggested_label,
        reason=body.reason.strip() if body.reason and body.reason.strip() else None,
        status="PENDING",
    )
    db.add(contribution)
    db.commit()
    db.refresh(contribution)
    return contribution


def dong_gop_cua_toi(db: Session, user_id: int, page: int, size: int) -> tuple[list[Contribution], int]:
    query = db.query(Contribution).filter(Contribution.user_id == user_id)
    total = query.count()
    items = (
        query.order_by(Contribution.created_at.desc(), Contribution.contribution_id.desc())
        .offset((page - 1) * size)
        .limit(size)
        .all()
    )
    return items, total

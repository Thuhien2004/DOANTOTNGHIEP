"""Nghiệp vụ kiểm duyệt đóng góp (mục 5.2.2, 5.2.3, 5.2.4)."""
from datetime import datetime

from fastapi import HTTPException, status
from sqlalchemy import text
from sqlalchemy.orm import Session

from app.models.contribution import Contribution
from app.schemas.moderation import DecisionRequest
from app.schemas.rules import RuleBody
from app.services import dong_bo_luat, log_service, rule_service


def _ket_qua_goc(db: Session, history_id: int | None) -> dict | None:
    if history_id is None:
        return None
    row = db.execute(
        text("SELECT risk_level, content_type FROM check_history WHERE history_id = :hid"),
        {"hid": history_id},
    ).mappings().first()
    return dict(row) if row else None


def liet_ke(db: Session, status_filter: str | None, type_filter: str | None,
            page: int, size: int) -> tuple[list[Contribution], int]:
    query = db.query(Contribution)
    if status_filter:
        query = query.filter(Contribution.status == status_filter)
    if type_filter:
        query = query.filter(Contribution.type == type_filter)
    total = query.count()
    items = (
        query.order_by(Contribution.created_at.desc(), Contribution.contribution_id.desc())
        .offset((page - 1) * size)
        .limit(size)
        .all()
    )
    return items, total


def lay_chi_tiet(db: Session, contribution_id: int) -> tuple[Contribution, dict | None]:
    contribution = db.get(Contribution, contribution_id)
    if contribution is None:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "Không tìm thấy đóng góp")
    return contribution, _ket_qua_goc(db, contribution.history_id)


def _chap_nhan_de_xuat_luat(db: Session, contribution: Contribution,
                            body: DecisionRequest, reviewer_id: int) -> None:
    if body.match_type is None or body.min_risk is None:
        raise HTTPException(status.HTTP_400_BAD_REQUEST,
                            "Đề xuất luật cần kiểu khớp và mức rủi ro tối thiểu")
    if contribution.suggested_label not in ("FAKE_NEWS", "TOXIC"):
        raise HTTPException(status.HTTP_400_BAD_REQUEST, "Loại vi phạm của đề xuất không hợp lệ")
    if len(contribution.content) > 500:
        raise HTTPException(status.HTTP_400_BAD_REQUEST, "Nội dung luật tối đa 500 ký tự")
    if rule_service.co_luat_trung(db, contribution.suggested_label, body.match_type, contribution.content):
        raise HTTPException(status.HTTP_409_CONFLICT, "Đề xuất trùng với luật đang áp dụng")
    rule_service.tao_luat_trong_giao_dich(
        db,
        RuleBody(
            violation_type=contribution.suggested_label,
            match_type=body.match_type,
            min_risk=body.min_risk,
            content=contribution.content,
        ),
        reviewer_id,
        contribution_id=contribution.contribution_id,
    )


def quyet_dinh(db: Session, contribution_id: int, body: DecisionRequest,
               reviewer_id: int) -> Contribution:
    contribution = db.get(Contribution, contribution_id)
    if contribution is None:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "Không tìm thấy đóng góp")
    if contribution.status != "PENDING":
        raise HTTPException(status.HTTP_409_CONFLICT, "Đóng góp này đã được xử lý")

    if body.decision == "REJECT":
        if not body.reject_reason or not body.reject_reason.strip():
            raise HTTPException(status.HTTP_400_BAD_REQUEST, "Vui lòng nhập lý do từ chối")
        contribution.status = "REJECTED"
        contribution.reject_reason = body.reject_reason.strip()
    else:
        if contribution.type == "RULE_PROPOSAL":
            _chap_nhan_de_xuat_luat(db, contribution, body, reviewer_id)
        contribution.status = "ACCEPTED"

    contribution.reviewer_id = reviewer_id
    contribution.reviewed_at = datetime.now()
    log_service.ghi_nhat_ky(
        db, "CONTRIBUTION_DECIDE", actor_id=reviewer_id,
        target=f"contribution:{contribution.contribution_id}",
        detail={"decision": body.decision, "type": contribution.type},
    )
    db.commit()
    db.refresh(contribution)
    if contribution.type == "RULE_PROPOSAL" and contribution.status == "ACCEPTED":
        dong_bo_luat.dong_bo(db)
    return contribution

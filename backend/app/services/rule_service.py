"""Nghiệp vụ quản lý luật mẫu (mục 5.2.3, 5.2.4)."""
import json
from datetime import datetime

from fastapi import HTTPException, status
from sqlalchemy.orm import Session

from app.models.rule import Rule, RuleHistory
from app.models.user import User
from app.schemas.rules import RuleBody, RuleCheckRequest, RuleCheckResponse
from app.services import dong_bo_luat, log_service


def _snapshot(rule: Rule) -> str:
    return json.dumps(
        {
            "rule_code": rule.rule_code,
            "violation_type": rule.violation_type,
            "match_type": rule.match_type,
            "min_risk": rule.min_risk,
            "content": rule.content,
            "status": rule.status,
        },
        ensure_ascii=False,
    )


def _ghi_lich_su(db: Session, rule: Rule, action: str, before: str | None, actor_id: int) -> None:
    db.add(RuleHistory(
        rule_id=rule.rule_id,
        action=action,
        before_data=before,
        after_data=_snapshot(rule),
        actor_id=actor_id,
    ))
    log_service.ghi_nhat_ky(
        db, f"RULE_{action}", actor_id=actor_id,
        target=f"rule:{rule.rule_id}", detail={"rule_code": rule.rule_code},
    )


def co_luat_trung(db: Session, violation_type: str, match_type: str, content: str,
                  bo_qua_id: int | None = None) -> bool:
    query = db.query(Rule).filter(
        Rule.violation_type == violation_type,
        Rule.match_type == match_type,
        Rule.content == content.strip(),
        Rule.status == "ACTIVE",
    )
    if bo_qua_id is not None:
        query = query.filter(Rule.rule_id != bo_qua_id)
    return query.first() is not None


def _lay_luat(db: Session, rule_id: int) -> Rule:
    rule = db.get(Rule, rule_id)
    if rule is None:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "Không tìm thấy luật")
    return rule


def liet_ke(db: Session, status_filter: str | None) -> list[Rule]:
    query = db.query(Rule)
    if status_filter:
        query = query.filter(Rule.status == status_filter)
    return query.order_by(Rule.rule_id).all()


def tao_luat_trong_giao_dich(db: Session, body: RuleBody, actor_id: int,
                             contribution_id: int | None = None) -> Rule:
    """Thêm luật và ghi lịch sử, KHÔNG commit. Người gọi chịu trách nhiệm commit."""
    rule = Rule(
        rule_code="TAM",
        violation_type=body.violation_type,
        match_type=body.match_type,
        content=body.content.strip(),
        min_risk=body.min_risk,
        status="ACTIVE",
        contribution_id=contribution_id,
        approved_by=actor_id,
        updated_at=datetime.now(),
    )
    db.add(rule)
    db.flush()
    rule.rule_code = f"LM{rule.rule_id:04d}"
    _ghi_lich_su(db, rule, "CREATE", None, actor_id)
    return rule


def tao_luat(db: Session, body: RuleBody, actor_id: int) -> Rule:
    if co_luat_trung(db, body.violation_type, body.match_type, body.content):
        raise HTTPException(status.HTTP_409_CONFLICT, "Luật này đã tồn tại và đang áp dụng")
    rule = tao_luat_trong_giao_dich(db, body, actor_id)
    db.commit()
    db.refresh(rule)
    dong_bo_luat.dong_bo(db)
    return rule


def sua_luat(db: Session, rule_id: int, body: RuleBody, actor_id: int) -> Rule:
    rule = _lay_luat(db, rule_id)
    if co_luat_trung(db, body.violation_type, body.match_type, body.content, bo_qua_id=rule_id):
        raise HTTPException(status.HTTP_409_CONFLICT, "Đã có luật trùng đang áp dụng")
    before = _snapshot(rule)
    rule.violation_type = body.violation_type
    rule.match_type = body.match_type
    rule.min_risk = body.min_risk
    rule.content = body.content.strip()
    rule.updated_at = datetime.now()
    db.flush()
    _ghi_lich_su(db, rule, "UPDATE", before, actor_id)
    db.commit()
    db.refresh(rule)
    dong_bo_luat.dong_bo(db)
    return rule


def doi_trang_thai(db: Session, rule_id: int, new_status: str, actor_id: int) -> Rule:
    rule = _lay_luat(db, rule_id)
    if rule.status == new_status:
        raise HTTPException(status.HTTP_409_CONFLICT, "Luật đã ở trạng thái này")
    if new_status == "ACTIVE" and co_luat_trung(
        db, rule.violation_type, rule.match_type, rule.content, bo_qua_id=rule_id
    ):
        raise HTTPException(status.HTTP_409_CONFLICT, "Đã có luật trùng đang áp dụng")
    before = _snapshot(rule)
    rule.status = new_status
    rule.updated_at = datetime.now()
    db.flush()
    action = "REACTIVATE" if new_status == "ACTIVE" else "DEACTIVATE"
    _ghi_lich_su(db, rule, action, before, actor_id)
    db.commit()
    db.refresh(rule)
    dong_bo_luat.dong_bo(db)
    return rule


def kiem_tra_luat(db: Session, body: RuleCheckRequest) -> RuleCheckResponse:
    if not body.content.strip():
        return RuleCheckResponse(valid=False, message="Nội dung luật đang trống")
    if co_luat_trung(db, body.violation_type, body.match_type, body.content, bo_qua_id=body.rule_id):
        return RuleCheckResponse(valid=False, message="Đã có luật trùng đang áp dụng")
    return RuleCheckResponse(
        valid=True,
        message="Luật không trùng luật đang áp dụng. Cảnh báo mức khớp văn bản sẽ bổ sung khi tích hợp dịch vụ AI.",
    )


def lich_su_luat(db: Session, rule_id: int) -> list[dict]:
    _lay_luat(db, rule_id)
    rows = (
        db.query(RuleHistory.action, RuleHistory.created_at, User.email)
        .join(User, User.user_id == RuleHistory.actor_id)
        .filter(RuleHistory.rule_id == rule_id)
        .order_by(RuleHistory.rule_log_id)
        .all()
    )
    return [{"action": a, "actor": e, "created_at": t} for a, t, e in rows]

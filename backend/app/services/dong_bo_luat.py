"""Đồng bộ luật mẫu đang áp dụng sang Dịch vụ AI (mục 5.4.4)."""
import logging

from sqlalchemy.orm import Session

from app.ai_client import client as ai_client
from app.models.rule import Rule

log = logging.getLogger(__name__)


def danh_sach_luat_dang_ap_dung(db: Session) -> list[dict]:
    rows = db.query(Rule).filter(Rule.status == "ACTIVE").order_by(Rule.rule_id).all()
    return [
        {
            "code": r.rule_code,
            "violation_type": r.violation_type,
            "match_type": r.match_type,
            "min_risk": r.min_risk,
            "content": r.content,
        }
        for r in rows
    ]


def dong_bo(db: Session) -> bool:
    """Đẩy luật sang Dịch vụ AI. Lỗi chỉ ghi nhật ký, không làm hỏng thao tác của người dùng.
    Trả True nếu thành công."""
    try:
        ai_client.nap_lai_luat(danh_sach_luat_dang_ap_dung(db))
        return True
    except Exception:
        log.warning("Không đồng bộ được luật mẫu sang Dịch vụ AI", exc_info=True)
        return False

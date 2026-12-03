"""Ghi và đọc nhật ký hệ thống, lọc dữ liệu nhạy cảm trước khi ghi (mục 5.2.4)."""
import json

from sqlalchemy.orm import Session

from app.models.system_log import SystemLog

KHOA_NHAY_CAM = {"password", "mat_khau", "password_hash", "token", "access_token", "jwt_secret"}


def lam_sach(detail: dict | None) -> str | None:
    if not detail:
        return None
    sach = {k: ("[ẨN]" if k.lower() in KHOA_NHAY_CAM else v) for k, v in detail.items()}
    return json.dumps(sach, ensure_ascii=False, default=str)


def ghi_nhat_ky(db: Session, action: str, actor_id: int | None = None,
                target: str | None = None, detail: dict | None = None) -> None:
    """Thêm dòng nhật ký vào giao dịch hiện tại. KHÔNG commit: người gọi commit cùng nghiệp vụ."""
    db.add(SystemLog(actor_id=actor_id, action=action, target=target, detail=lam_sach(detail)))


def liet_ke_nhat_ky(db: Session, action: str | None, page: int, size: int) -> tuple[list[SystemLog], int]:
    query = db.query(SystemLog)
    if action:
        query = query.filter(SystemLog.action == action)
    total = query.count()
    items = query.order_by(SystemLog.log_id.desc()).offset((page - 1) * size).limit(size).all()
    return items, total

"""Ẩn danh hóa và xóa dữ liệu quá hạn theo chính sách lưu trữ (mục 5.2.4)."""
import secrets
from datetime import datetime, timedelta

from sqlalchemy.orm import Session

from app.core.security import hash_password
from app.models.check_history import CheckHistory
from app.models.contribution import Contribution
from app.models.system_log import SystemLog
from app.models.user import User
from app.services import log_service

THOI_HAN_LUU_THANG = 6
THOI_HAN_NHAT_KY_NGAY = 90
EMAIL_AN_DANH = "an-danh@he-thong.local"
NOI_DUNG_AN_DANH = "[đã ẩn danh]"


def _moc_thang(so_thang: int) -> datetime:
    now = datetime.now()
    tong = now.year * 12 + (now.month - 1) - so_thang
    nam, thang_0 = divmod(tong, 12)
    return now.replace(year=nam, month=thang_0 + 1, day=min(now.day, 28))


def lay_hoac_tao_nguoi_an_danh(db: Session) -> int:
    user = db.query(User).filter(User.email == EMAIL_AN_DANH).first()
    if user is None:
        user = User(
            email=EMAIL_AN_DANH,
            password_hash=hash_password(secrets.token_urlsafe(32)),
            role="USER",
            status="LOCKED",
        )
        db.add(user)
        db.flush()
    return user.user_id


def chay_chinh_sach(db: Session, actor_id: int) -> dict:
    anon_id = lay_hoac_tao_nguoi_an_danh(db)
    moc_luot = _moc_thang(THOI_HAN_LUU_THANG)

    so_luot = (
        db.query(CheckHistory)
        .filter(CheckHistory.created_at < moc_luot, CheckHistory.user_id != anon_id)
        .update(
            {
                CheckHistory.input_text: NOI_DUNG_AN_DANH,
                CheckHistory.details: "{}",
                CheckHistory.user_id: anon_id,
            },
            synchronize_session=False,
        )
    )
    so_dong_gop = (
        db.query(Contribution)
        .filter(Contribution.created_at < moc_luot, Contribution.user_id != anon_id)
        .update(
            {
                Contribution.content: NOI_DUNG_AN_DANH,
                Contribution.reason: None,
                Contribution.reject_reason: None,
                Contribution.user_id: anon_id,
            },
            synchronize_session=False,
        )
    )
    moc_nhat_ky = datetime.now() - timedelta(days=THOI_HAN_NHAT_KY_NGAY)
    so_nhat_ky = (
        db.query(SystemLog)
        .filter(SystemLog.created_at < moc_nhat_ky)
        .delete(synchronize_session=False)
    )

    ket_qua = {
        "anonymized_history": so_luot,
        "anonymized_contributions": so_dong_gop,
        "deleted_logs": so_nhat_ky,
    }
    log_service.ghi_nhat_ky(db, "RETENTION_RUN", actor_id=actor_id, detail=ket_qua)
    db.commit()
    return ket_qua

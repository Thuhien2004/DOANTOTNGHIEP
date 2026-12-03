"""Quên mật khẩu, xác thực email, thu hồi phiên và làm mới token."""
import hashlib
import secrets
from datetime import datetime, timedelta

from fastapi import HTTPException, status
from sqlalchemy.orm import Session

from app.core.config import get_settings
from app.core.security import create_access_token, hash_password
from app.models.nang_cao import AuthToken, UserSecurity
from app.models.user import User
from app.services import gui_thu, log_service

THONG_BAO_CHUNG = "Nếu email tồn tại trong hệ thống, hướng dẫn đã được gửi."


def _bam(ma: str) -> str:
    return hashlib.sha256(ma.encode()).hexdigest()


def bao_mat(db: Session, user_id: int) -> UserSecurity | None:
    return db.get(UserSecurity, user_id)


def phien_ban_token(db: Session, user_id: int) -> int:
    b = bao_mat(db, user_id)
    return b.token_version if b else 0


def da_xac_thuc(db: Session, user_id: int) -> bool:
    b = bao_mat(db, user_id)
    return b.email_verified if b else True  # không có dòng = tài khoản cũ, coi như đã xác thực


def _tao_ma(db: Session, user_id: int, muc_dich: str, het_han: timedelta) -> str:
    """Tạo mã dùng một lần; các mã cùng mục đích chưa dùng của người này bị vô hiệu."""
    db.query(AuthToken).filter(AuthToken.user_id == user_id, AuthToken.purpose == muc_dich,
                               AuthToken.used_at.is_(None)).update({"used_at": datetime.now()})
    ma = secrets.token_urlsafe(32)
    db.add(AuthToken(user_id=user_id, purpose=muc_dich, token_hash=_bam(ma), expires_at=datetime.now() + het_han))
    return ma


def _dung_ma(db: Session, ma: str, muc_dich: str) -> AuthToken:
    t = db.query(AuthToken).filter(AuthToken.token_hash == _bam(ma), AuthToken.purpose == muc_dich).first()
    if t is None or t.used_at is not None or t.expires_at < datetime.now():
        raise HTTPException(status.HTTP_400_BAD_REQUEST, "Liên kết không hợp lệ hoặc đã hết hạn.")
    t.used_at = datetime.now()
    return t


def gui_thu_xac_thuc(db: Session, user: User) -> None:
    cfg = get_settings()
    ma = _tao_ma(db, user.user_id, "VERIFY", timedelta(hours=cfg.verify_ttl_hours))
    db.commit()
    gui_thu.gui(user.email, "Xác thực email",
                f"Mở liên kết sau để xác thực email (hết hạn sau {cfg.verify_ttl_hours} giờ):\n"
                f"{cfg.frontend_url}/xac-thuc-email?token={ma}")


def danh_dau_chua_xac_thuc(db: Session, user: User) -> None:
    db.add(UserSecurity(user_id=user.user_id, token_version=0, email_verified=False))


def xac_thuc_email(db: Session, ma: str) -> None:
    t = _dung_ma(db, ma, "VERIFY")
    b = bao_mat(db, t.user_id)
    if b is None:
        db.add(UserSecurity(user_id=t.user_id, token_version=0, email_verified=True))
    else:
        b.email_verified = True
    log_service.ghi_nhat_ky(db, "EMAIL_VERIFIED", actor_id=t.user_id, target=f"user:{t.user_id}")
    db.commit()


def gui_lai_xac_thuc(db: Session, email: str) -> str:
    user = db.query(User).filter(User.email == email.strip().lower()).first()
    if user is not None and user.status == "ACTIVE" and not da_xac_thuc(db, user.user_id):
        gui_thu_xac_thuc(db, user)
    return THONG_BAO_CHUNG


def quen_mat_khau(db: Session, email: str) -> str:
    """Luôn trả cùng một thông báo dù email có tồn tại hay không (chống dò email)."""
    user = db.query(User).filter(User.email == email.strip().lower()).first()
    if user is not None and user.status == "ACTIVE":
        cfg = get_settings()
        ma = _tao_ma(db, user.user_id, "RESET", timedelta(minutes=cfg.reset_ttl_minutes))
        log_service.ghi_nhat_ky(db, "PASSWORD_RESET_REQUEST", actor_id=user.user_id, target=f"user:{user.user_id}")
        db.commit()
        gui_thu.gui(user.email, "Đặt lại mật khẩu",
                    f"Mở liên kết sau để đặt mật khẩu mới (hết hạn sau {cfg.reset_ttl_minutes} phút). "
                    f"Nếu bạn không yêu cầu, hãy bỏ qua thư này:\n{cfg.frontend_url}/dat-lai-mat-khau?token={ma}")
    return THONG_BAO_CHUNG


def dat_lai_mat_khau(db: Session, ma: str, mat_khau_moi: str) -> None:
    t = _dung_ma(db, ma, "RESET")
    user = db.get(User, t.user_id)
    if user is None or user.status != "ACTIVE":
        raise HTTPException(status.HTTP_400_BAD_REQUEST, "Liên kết không hợp lệ hoặc đã hết hạn.")
    user.password_hash = hash_password(mat_khau_moi)
    _tang_phien_ban(db, user.user_id)
    log_service.ghi_nhat_ky(db, "PASSWORD_RESET", actor_id=user.user_id, target=f"user:{user.user_id}")
    db.commit()


def _tang_phien_ban(db: Session, user_id: int) -> None:
    b = bao_mat(db, user_id)
    if b is None:
        db.add(UserSecurity(user_id=user_id, token_version=1, email_verified=True))
    else:
        b.token_version += 1


def dang_xuat_moi_noi(db: Session, user: User) -> None:
    _tang_phien_ban(db, user.user_id)
    log_service.ghi_nhat_ky(db, "LOGOUT_ALL", actor_id=user.user_id, target=f"user:{user.user_id}")
    db.commit()


def lam_moi_token(db: Session, user: User) -> str:
    return create_access_token(user.user_id, user.role, phien_ban_token(db, user.user_id))

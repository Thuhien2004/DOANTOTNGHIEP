"""Nghiệp vụ đăng ký và đăng nhập (mục 5.2.1, 5.2.4)."""
from fastapi import HTTPException, status
from sqlalchemy.orm import Session

from app.core.config import get_settings
from app.core.security import create_access_token, hash_password, verify_password
from app.models.user import User
from app.services import log_service, tai_khoan_service

# Băm giả để thời gian phản hồi khi email không tồn tại ngang với khi sai mật khẩu (chống dò email)
_BAM_GIA = hash_password("mat-khau-gia-khong-dung-that")


def che_email(email: str) -> str:
    """Che bớt email khi ghi nhật ký, ví dụ ten@example.com thành t***@example.com."""
    if "@" not in email:
        return "***"
    ten, mien = email.split("@", 1)
    return f"{ten[:1]}***@{mien}"


def dang_ky(db: Session, email: str, password: str) -> User:
    email = email.strip().lower()
    if db.query(User).filter(User.email == email).first():
        raise HTTPException(status.HTTP_409_CONFLICT, "Email đã được đăng ký")
    user = User(email=email, password_hash=hash_password(password), role="USER", status="ACTIVE")
    db.add(user)
    db.flush()
    yeu_cau_xac_thuc = get_settings().require_email_verification
    if yeu_cau_xac_thuc:
        tai_khoan_service.danh_dau_chua_xac_thuc(db, user)
    log_service.ghi_nhat_ky(db, "USER_REGISTER", actor_id=user.user_id,
                            target=f"user:{user.user_id}", detail={"email": che_email(email)})
    db.commit()
    db.refresh(user)
    if yeu_cau_xac_thuc:
        tai_khoan_service.gui_thu_xac_thuc(db, user)
    return user


def dang_nhap(db: Session, email: str, password: str) -> str:
    email = email.strip().lower()
    user = db.query(User).filter(User.email == email).first()
    dung_mat_khau = verify_password(password, user.password_hash if user else _BAM_GIA)
    if user is None or not dung_mat_khau:
        log_service.ghi_nhat_ky(
            db, "LOGIN_FAILED", actor_id=user.user_id if user else None,
            target=f"email:{che_email(email)}",
        )
        db.commit()
        raise HTTPException(status.HTTP_401_UNAUTHORIZED, "Email hoặc mật khẩu không đúng")
    if user.status != "ACTIVE":
        log_service.ghi_nhat_ky(db, "LOGIN_LOCKED", actor_id=user.user_id,
                                target=f"user:{user.user_id}")
        db.commit()
        raise HTTPException(status.HTTP_403_FORBIDDEN, "Tài khoản đã bị khóa")
    if not tai_khoan_service.da_xac_thuc(db, user.user_id):
        raise HTTPException(status.HTTP_403_FORBIDDEN, "Vui lòng xác thực email trước khi đăng nhập")
    return create_access_token(user.user_id, user.role, tai_khoan_service.phien_ban_token(db, user.user_id))

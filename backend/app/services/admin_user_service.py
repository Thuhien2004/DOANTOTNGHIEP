"""Nghiệp vụ quản trị người dùng (mục 5.2.2, 5.2.4)."""
from fastapi import HTTPException, status
from sqlalchemy.orm import Session

from app.core.security import hash_password
from app.models.user import User
from app.schemas.admin import AdminUserCreate, AdminUserUpdate
from app.services import log_service


def liet_ke(db: Session) -> list[User]:
    return db.query(User).order_by(User.user_id).all()


def tao_nguoi_dung(db: Session, body: AdminUserCreate, actor_id: int) -> User:
    email = body.email.strip().lower()
    if db.query(User).filter(User.email == email).first():
        raise HTTPException(status.HTTP_409_CONFLICT, "Email đã tồn tại")
    user = User(email=email, password_hash=hash_password(body.password), role=body.role, status="ACTIVE")
    db.add(user)
    db.flush()
    log_service.ghi_nhat_ky(
        db, "USER_CREATE", actor_id=actor_id, target=f"user:{user.user_id}",
        detail={"email": email, "role": body.role},
    )
    db.commit()
    db.refresh(user)
    return user


def cap_nhat(db: Session, user_id: int, body: AdminUserUpdate, admin_id: int) -> User:
    user = db.get(User, user_id)
    if user is None:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "Không tìm thấy người dùng")
    tu_khoa_hoac_ha_quyen = user.user_id == admin_id and (
        body.status == "LOCKED" or (body.role is not None and body.role != "ADMIN")
    )
    if tu_khoa_hoac_ha_quyen:
        raise HTTPException(status.HTTP_400_BAD_REQUEST, "Không thể tự khóa hoặc tự hạ quyền ADMIN của mình")

    truoc = {"role": user.role, "status": user.status}
    if body.role is not None:
        user.role = body.role
    if body.status is not None:
        user.status = body.status
    db.flush()
    log_service.ghi_nhat_ky(
        db, "USER_UPDATE", actor_id=admin_id, target=f"user:{user.user_id}",
        detail={"before": truoc, "after": {"role": user.role, "status": user.status}},
    )
    db.commit()
    db.refresh(user)
    return user

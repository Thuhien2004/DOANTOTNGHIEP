"""API quản trị người dùng, chỉ dành cho ADMIN (mục 5.2.2)."""
from fastapi import APIRouter, Depends
from sqlalchemy.orm import Session

from app.core.db import get_db
from app.core.deps import require_role
from app.models.user import User
from app.schemas.admin import (
    AdminUserCreate,
    AdminUserListResponse,
    AdminUserResponse,
    AdminUserUpdate,
)
from app.services import admin_user_service

router = APIRouter(prefix="/api/admin/users", tags=["Quản trị viên - Người dùng"])
quyen_admin = require_role("ADMIN")


@router.get("", response_model=AdminUserListResponse)
def liet_ke(db: Session = Depends(get_db), admin: User = Depends(quyen_admin)):
    return {"items": admin_user_service.liet_ke(db)}


@router.post("", response_model=AdminUserResponse, status_code=201)
def tao(body: AdminUserCreate, db: Session = Depends(get_db), admin: User = Depends(quyen_admin)):
    return admin_user_service.tao_nguoi_dung(db, body, admin.user_id)


@router.patch("/{user_id}", response_model=AdminUserResponse)
def cap_nhat(user_id: int, body: AdminUserUpdate, db: Session = Depends(get_db),
             admin: User = Depends(quyen_admin)):
    return admin_user_service.cap_nhat(db, user_id, body, admin.user_id)

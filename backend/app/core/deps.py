"""Xác thực người dùng từ JWT và kiểm tra vai trò (mục 5.2.1)."""
from collections.abc import Callable

import jwt
from fastapi import Depends, HTTPException, status
from fastapi.security import HTTPAuthorizationCredentials, HTTPBearer
from sqlalchemy.orm import Session

from app.core.db import get_db
from app.core.security import decode_access_token
from app.models.nang_cao import UserSecurity
from app.models.user import User

bearer = HTTPBearer(auto_error=False)


def get_current_user(
    credentials: HTTPAuthorizationCredentials | None = Depends(bearer),
    db: Session = Depends(get_db),
) -> User:
    if credentials is None:
        raise HTTPException(status.HTTP_401_UNAUTHORIZED, "Thiếu token xác thực")
    try:
        payload = decode_access_token(credentials.credentials)
    except jwt.PyJWTError:
        raise HTTPException(status.HTTP_401_UNAUTHORIZED, "Token không hợp lệ hoặc đã hết hạn")
    user = db.get(User, int(payload["sub"]))
    if user is None or user.status != "ACTIVE":
        raise HTTPException(status.HTTP_401_UNAUTHORIZED, "Tài khoản không tồn tại hoặc đã bị khóa")
    bao_mat = db.get(UserSecurity, user.user_id)
    if payload.get("ver", 0) != (bao_mat.token_version if bao_mat else 0):
        raise HTTPException(status.HTTP_401_UNAUTHORIZED, "Phiên đăng nhập đã bị thu hồi. Vui lòng đăng nhập lại")
    return user


def require_role(*roles: str) -> Callable[[User], User]:
    def kiem_tra(user: User = Depends(get_current_user)) -> User:
        if user.role not in roles:
            raise HTTPException(status.HTTP_403_FORBIDDEN, "Không đủ quyền truy cập")
        return user

    return kiem_tra

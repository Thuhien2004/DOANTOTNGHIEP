"""API xác thực: đăng ký, đăng nhập, quên mật khẩu, xác thực email, làm mới và thu hồi phiên (mục 5.2.1)."""
from fastapi import APIRouter, Depends
from sqlalchemy.orm import Session

from app.core.db import get_db
from app.core.deps import get_current_user
from app.core.gioi_han import tao_gioi_han
from app.core.security import decode_access_token
from app.models.user import User
from app.schemas.auth import LoginRequest, RegisterRequest, TokenResponse, UserResponse
from app.schemas.nang_cao import EmailRequest, ResetPasswordRequest, TokenOnlyRequest
from app.services import auth_service, tai_khoan_service

router = APIRouter(prefix="/api/auth", tags=["Xác thực"])
gioi_han_dang_nhap = tao_gioi_han("dang_nhap", 20)  # chống dò mật khẩu
gioi_han_dang_ky = tao_gioi_han("dang_ky", 10)
gioi_han_thu = tao_gioi_han("gui_thu", 5)  # chống dùng hệ thống để gửi thư rác


@router.post("/register", response_model=UserResponse, status_code=201, dependencies=[Depends(gioi_han_dang_ky)])
def register(body: RegisterRequest, db: Session = Depends(get_db)):
    return auth_service.dang_ky(db, body.email, body.password)


@router.post("/login", response_model=TokenResponse, dependencies=[Depends(gioi_han_dang_nhap)])
def login(body: LoginRequest, db: Session = Depends(get_db)):
    token = auth_service.dang_nhap(db, body.email, body.password)
    return TokenResponse(access_token=token, token=token, role=decode_access_token(token)["role"])


@router.get("/me", response_model=UserResponse)
def me(user: User = Depends(get_current_user)):
    return user


@router.post("/refresh", response_model=TokenResponse)
def refresh(db: Session = Depends(get_db), user: User = Depends(get_current_user)):
    """Đổi token còn hạn lấy token mới (gia hạn phiên đang dùng)."""
    token = tai_khoan_service.lam_moi_token(db, user)
    return TokenResponse(access_token=token, token=token, role=user.role)


@router.post("/logout-all", status_code=204)
def logout_all(db: Session = Depends(get_db), user: User = Depends(get_current_user)):
    """Thu hồi mọi token đã cấp, kể cả token đang dùng."""
    tai_khoan_service.dang_xuat_moi_noi(db, user)


@router.post("/forgot-password", status_code=202, dependencies=[Depends(gioi_han_thu)])
def forgot_password(body: EmailRequest, db: Session = Depends(get_db)):
    return {"message": tai_khoan_service.quen_mat_khau(db, body.email)}


@router.post("/reset-password", status_code=204, dependencies=[Depends(gioi_han_dang_nhap)])
def reset_password(body: ResetPasswordRequest, db: Session = Depends(get_db)):
    tai_khoan_service.dat_lai_mat_khau(db, body.token, body.password)


@router.post("/verify-email", status_code=204, dependencies=[Depends(gioi_han_dang_nhap)])
def verify_email(body: TokenOnlyRequest, db: Session = Depends(get_db)):
    tai_khoan_service.xac_thuc_email(db, body.token)


@router.post("/resend-verification", status_code=202, dependencies=[Depends(gioi_han_thu)])
def resend_verification(body: EmailRequest, db: Session = Depends(get_db)):
    return {"message": tai_khoan_service.gui_lai_xac_thuc(db, body.email)}

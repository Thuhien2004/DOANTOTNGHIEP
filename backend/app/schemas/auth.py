"""Schema dữ liệu cho đăng ký, đăng nhập và thông tin tài khoản (mục 5.2.1)."""
from pydantic import BaseModel, ConfigDict, Field, field_validator

EMAIL_PATTERN = r"^[^@\s]+@[^@\s]+\.[^@\s]+$"


class RegisterRequest(BaseModel):
    email: str = Field(min_length=5, max_length=255, pattern=EMAIL_PATTERN)
    password: str = Field(min_length=8)

    @field_validator("password")
    @classmethod
    def kiem_tra_byte(cls, v: str) -> str:
        if len(v.encode("utf-8")) > 72:
            raise ValueError("Mật khẩu quá dài (tối đa 72 byte)")
        return v


class LoginRequest(BaseModel):
    email: str = Field(min_length=5, max_length=255, pattern=EMAIL_PATTERN)
    password: str = Field(min_length=1)

    @field_validator("password")
    @classmethod
    def kiem_tra_byte(cls, v: str) -> str:
        if len(v.encode("utf-8")) > 72:
            raise ValueError("Mật khẩu quá dài (tối đa 72 byte)")
        return v


class TokenResponse(BaseModel):
    access_token: str
    token_type: str = "bearer"
    # Hai trường frontend đọc (api.js, Login.jsx): token trùng access_token, role lấy từ token
    token: str
    role: str


class UserResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    user_id: int
    email: str
    role: str
    status: str

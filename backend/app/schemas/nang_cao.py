"""Schema dữ liệu cho thống kê, uy tín tên miền, chia sẻ kết quả, khóa API và bảo mật tài khoản."""
from datetime import datetime
from typing import Literal

from pydantic import BaseModel, ConfigDict, Field, field_validator


class DomainCreate(BaseModel):
    domain: str = Field(min_length=3, max_length=255)
    rating: Literal["TRUSTED", "WARNED"]
    note: str | None = Field(None, max_length=500)


class DomainUpdate(BaseModel):
    rating: Literal["TRUSTED", "WARNED"] | None = None
    note: str | None = Field(None, max_length=500)


class DomainOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    domain_id: int
    domain: str
    rating: str
    note: str | None
    updated_at: datetime


class ShareCreate(BaseModel):
    hide_text: bool = True


class ShareOut(BaseModel):
    token: str
    hide_text: bool
    url_path: str


class ApiKeyCreate(BaseModel):
    name: str = Field(min_length=1, max_length=100)
    daily_quota: int = Field(1000, ge=1, le=100000)


class ApiKeyOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    key_id: int
    name: str
    prefix: str
    daily_quota: int
    status: str
    created_at: datetime
    last_used_at: datetime | None


class ApiKeyCreated(ApiKeyOut):
    key: str  # chỉ hiển thị một lần lúc tạo


class EmailRequest(BaseModel):
    email: str = Field(min_length=5, max_length=255, pattern=r"^[^@\s]+@[^@\s]+\.[^@\s]+$")


class ResetPasswordRequest(BaseModel):
    token: str = Field(min_length=10, max_length=200)
    password: str = Field(min_length=8, max_length=72)

    @field_validator("password")
    @classmethod
    def kiem_tra_byte(cls, v: str) -> str:
        if len(v.encode("utf-8")) > 72:  # bcrypt chỉ nhận tối đa 72 byte
            raise ValueError("Mật khẩu quá dài (tối đa 72 byte)")
        return v


class TokenOnlyRequest(BaseModel):
    token: str = Field(min_length=10, max_length=200)

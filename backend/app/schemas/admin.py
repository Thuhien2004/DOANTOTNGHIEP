"""Schema dữ liệu cho API quản trị người dùng (mục 5.2.2)."""
from datetime import datetime
from typing import Literal

from pydantic import BaseModel, ConfigDict, Field, field_validator

from app.schemas.auth import EMAIL_PATTERN

Role = Literal["USER", "MODERATOR", "ADMIN"]
Status = Literal["ACTIVE", "LOCKED"]


class AdminUserCreate(BaseModel):
    email: str = Field(min_length=5, max_length=255, pattern=EMAIL_PATTERN)
    password: str = Field(min_length=8)
    role: Role = "USER"

    @field_validator("password")
    @classmethod
    def kiem_tra_byte(cls, v: str) -> str:
        if len(v.encode("utf-8")) > 72:
            raise ValueError("Mật khẩu quá dài (tối đa 72 byte)")
        return v


class AdminUserUpdate(BaseModel):
    role: Role | None = None
    status: Status | None = None


class AdminUserResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    user_id: int
    email: str
    role: str
    status: str
    created_at: datetime


class AdminUserListResponse(BaseModel):
    items: list[AdminUserResponse]

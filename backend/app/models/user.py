"""Ánh xạ bảng users trong schema_sqlserver MỚI.sql."""
from datetime import datetime

from sqlalchemy import DateTime, Unicode, text
from sqlalchemy.orm import Mapped, mapped_column

from app.core.db import Base


class User(Base):
    __tablename__ = "users"

    user_id: Mapped[int] = mapped_column(primary_key=True, autoincrement=True)
    email: Mapped[str] = mapped_column(Unicode(255), unique=True, nullable=False)
    password_hash: Mapped[str] = mapped_column(Unicode(255), nullable=False)
    role: Mapped[str] = mapped_column(Unicode(10), nullable=False, default="USER")
    status: Mapped[str] = mapped_column(Unicode(10), nullable=False, default="ACTIVE")
    created_at: Mapped[datetime] = mapped_column(
        DateTime, nullable=False, server_default=text("SYSDATETIME()")
    )

"""Ánh xạ các bảng của tính năng nâng cao trong migration_nang_cao.sql."""
from datetime import date, datetime

from sqlalchemy import Boolean, Date, DateTime, ForeignKey, Integer, Unicode, text
from sqlalchemy.orm import Mapped, mapped_column

from app.core.db import Base

_BAY_GIO = text("SYSDATETIME()")


class UserSecurity(Base):
    __tablename__ = "user_security"

    user_id: Mapped[int] = mapped_column(ForeignKey("users.user_id"), primary_key=True)
    token_version: Mapped[int] = mapped_column(Integer, nullable=False, default=0)
    email_verified: Mapped[bool] = mapped_column(Boolean, nullable=False, default=True)


class AuthToken(Base):
    __tablename__ = "auth_tokens"

    token_id: Mapped[int] = mapped_column(primary_key=True, autoincrement=True)
    user_id: Mapped[int] = mapped_column(ForeignKey("users.user_id"), nullable=False)
    purpose: Mapped[str] = mapped_column(Unicode(10), nullable=False)
    token_hash: Mapped[str] = mapped_column(Unicode(64), unique=True, nullable=False)
    expires_at: Mapped[datetime] = mapped_column(DateTime, nullable=False)
    used_at: Mapped[datetime | None] = mapped_column(DateTime)
    created_at: Mapped[datetime] = mapped_column(DateTime, nullable=False, server_default=_BAY_GIO)


class SharedResult(Base):
    __tablename__ = "shared_results"

    share_id: Mapped[int] = mapped_column(primary_key=True, autoincrement=True)
    token: Mapped[str] = mapped_column(Unicode(64), unique=True, nullable=False)
    history_id: Mapped[int] = mapped_column(ForeignKey("check_history.history_id"), nullable=False)
    hide_text: Mapped[bool] = mapped_column(Boolean, nullable=False, default=True)
    revoked: Mapped[bool] = mapped_column(Boolean, nullable=False, default=False)
    created_by: Mapped[int] = mapped_column(ForeignKey("users.user_id"), nullable=False)
    created_at: Mapped[datetime] = mapped_column(DateTime, nullable=False, server_default=_BAY_GIO)


class DomainReputation(Base):
    __tablename__ = "domain_reputation"

    domain_id: Mapped[int] = mapped_column(primary_key=True, autoincrement=True)
    domain: Mapped[str] = mapped_column(Unicode(255), unique=True, nullable=False)
    rating: Mapped[str] = mapped_column(Unicode(10), nullable=False)
    note: Mapped[str | None] = mapped_column(Unicode(500))
    updated_by: Mapped[int | None] = mapped_column(ForeignKey("users.user_id"))
    updated_at: Mapped[datetime] = mapped_column(DateTime, nullable=False, server_default=_BAY_GIO)


class ApiKey(Base):
    __tablename__ = "api_keys"

    key_id: Mapped[int] = mapped_column(primary_key=True, autoincrement=True)
    user_id: Mapped[int] = mapped_column(ForeignKey("users.user_id"), nullable=False)
    name: Mapped[str] = mapped_column(Unicode(100), nullable=False)
    prefix: Mapped[str] = mapped_column(Unicode(12), nullable=False)
    key_hash: Mapped[str] = mapped_column(Unicode(64), unique=True, nullable=False)
    daily_quota: Mapped[int] = mapped_column(Integer, nullable=False, default=1000)
    status: Mapped[str] = mapped_column(Unicode(10), nullable=False, default="ACTIVE")
    created_at: Mapped[datetime] = mapped_column(DateTime, nullable=False, server_default=_BAY_GIO)
    last_used_at: Mapped[datetime | None] = mapped_column(DateTime)


class ApiKeyUsage(Base):
    __tablename__ = "api_key_usage"

    key_id: Mapped[int] = mapped_column(ForeignKey("api_keys.key_id"), primary_key=True)
    usage_date: Mapped[date] = mapped_column(Date, primary_key=True)
    request_count: Mapped[int] = mapped_column(Integer, nullable=False, default=0)

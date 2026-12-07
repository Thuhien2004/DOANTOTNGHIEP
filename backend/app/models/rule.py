"""Ánh xạ bảng rules và rule_history trong schema_sqlserver MỚI.sql."""
from datetime import datetime

from sqlalchemy import DateTime, Integer, Unicode, UnicodeText, text
from sqlalchemy.orm import Mapped, mapped_column

from app.core.db import Base


class Rule(Base):
    __tablename__ = "rules"

    rule_id: Mapped[int] = mapped_column(primary_key=True, autoincrement=True)
    rule_code: Mapped[str] = mapped_column(Unicode(20), nullable=False, unique=True)
    violation_type: Mapped[str] = mapped_column(Unicode(10), nullable=False)
    match_type: Mapped[str] = mapped_column(Unicode(10), nullable=False)
    content: Mapped[str] = mapped_column(UnicodeText, nullable=False)
    min_risk: Mapped[str] = mapped_column(Unicode(10), nullable=False)
    status: Mapped[str] = mapped_column(Unicode(10), nullable=False, default="ACTIVE")
    contribution_id: Mapped[int | None] = mapped_column(Integer)
    approved_by: Mapped[int] = mapped_column(Integer, nullable=False)
    updated_at: Mapped[datetime] = mapped_column(DateTime, nullable=False, default=datetime.now)


class RuleHistory(Base):
    __tablename__ = "rule_history"

    rule_log_id: Mapped[int] = mapped_column(primary_key=True, autoincrement=True)
    rule_id: Mapped[int] = mapped_column(Integer, nullable=False)
    action: Mapped[str] = mapped_column(Unicode(12), nullable=False)
    before_data: Mapped[str | None] = mapped_column(UnicodeText)
    after_data: Mapped[str] = mapped_column(UnicodeText, nullable=False)
    actor_id: Mapped[int] = mapped_column(Integer, nullable=False)
    created_at: Mapped[datetime] = mapped_column(
        DateTime, nullable=False, server_default=text("SYSDATETIME()")
    )

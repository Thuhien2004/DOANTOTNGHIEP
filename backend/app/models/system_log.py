"""Ánh xạ bảng system_logs trong schema_sqlserver MỚI.sql."""
from datetime import datetime

from sqlalchemy import DateTime, Integer, Unicode, UnicodeText, text
from sqlalchemy.orm import Mapped, mapped_column

from app.core.db import Base


class SystemLog(Base):
    __tablename__ = "system_logs"

    log_id: Mapped[int] = mapped_column(primary_key=True, autoincrement=True)
    actor_id: Mapped[int | None] = mapped_column(Integer)
    action: Mapped[str] = mapped_column(Unicode(50), nullable=False)
    target: Mapped[str | None] = mapped_column(Unicode(100))
    detail: Mapped[str | None] = mapped_column(UnicodeText)
    created_at: Mapped[datetime] = mapped_column(
        DateTime, nullable=False, server_default=text("SYSDATETIME()")
    )

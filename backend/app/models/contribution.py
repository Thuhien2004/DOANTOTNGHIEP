"""Ánh xạ bảng contributions trong schema_sqlserver MỚI.sql."""
from datetime import datetime

from sqlalchemy import DateTime, Integer, Unicode, UnicodeText, text
from sqlalchemy.orm import Mapped, mapped_column

DO_DAI_TOM_TAT = 50

from app.core.db import Base


class Contribution(Base):
    __tablename__ = "contributions"

    contribution_id: Mapped[int] = mapped_column(primary_key=True, autoincrement=True)
    user_id: Mapped[int] = mapped_column(Integer, nullable=False)
    type: Mapped[str] = mapped_column(Unicode(15), nullable=False)
    history_id: Mapped[int | None] = mapped_column(Integer)
    content: Mapped[str] = mapped_column(UnicodeText, nullable=False)
    suggested_label: Mapped[str] = mapped_column(Unicode(20), nullable=False)
    reason: Mapped[str | None] = mapped_column(UnicodeText)
    status: Mapped[str] = mapped_column(Unicode(10), nullable=False, default="PENDING")
    reviewer_id: Mapped[int | None] = mapped_column(Integer)
    reject_reason: Mapped[str | None] = mapped_column(UnicodeText)
    dataset_version_id: Mapped[int | None] = mapped_column(Integer)
    created_at: Mapped[datetime] = mapped_column(
        DateTime, nullable=False, server_default=text("SYSDATETIME()")
    )
    reviewed_at: Mapped[datetime | None] = mapped_column(DateTime)

    @property
    def summary(self) -> str:
        """Tóm tắt nội dung hiển thị ở danh sách đóng góp (tính từ content, không lưu cột riêng)."""
        return self.content[:DO_DAI_TOM_TAT]

"""Ánh xạ bảng check_history trong schema_sqlserver MỚI.sql."""
from datetime import datetime

from sqlalchemy import DateTime, Integer, Unicode, UnicodeText, text
from sqlalchemy.orm import Mapped, mapped_column

DO_DAI_TRICH_DOAN = 60

from app.core.db import Base


class CheckHistory(Base):
    __tablename__ = "check_history"

    history_id: Mapped[int] = mapped_column(primary_key=True, autoincrement=True)
    user_id: Mapped[int] = mapped_column(Integer, nullable=False)
    input_text: Mapped[str] = mapped_column(UnicodeText, nullable=False)
    risk_level: Mapped[str | None] = mapped_column(Unicode(10))
    content_type: Mapped[str] = mapped_column(Unicode(10), nullable=False)
    result_status: Mapped[str] = mapped_column(Unicode(10), nullable=False)
    details: Mapped[str] = mapped_column(UnicodeText, nullable=False)
    model_version_id: Mapped[int] = mapped_column(Integer, nullable=False)
    created_at: Mapped[datetime] = mapped_column(
        DateTime, nullable=False, server_default=text("SYSDATETIME()")
    )

    @property
    def excerpt(self) -> str:
        """Trích đoạn văn bản hiển thị ở trang Lịch sử (tính từ input_text, không lưu cột riêng)."""
        return self.input_text[:DO_DAI_TRICH_DOAN]

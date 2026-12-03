"""Schema dữ liệu cho xem nhật ký hệ thống (mục 5.2.4)."""
from datetime import datetime

from pydantic import BaseModel, ConfigDict


class LogItem(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    log_id: int
    actor_id: int | None
    action: str
    target: str | None
    detail: str | None
    created_at: datetime


class LogPage(BaseModel):
    items: list[LogItem]
    total: int
    page: int
    size: int

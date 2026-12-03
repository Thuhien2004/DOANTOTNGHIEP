"""Schema dữ liệu cho API người dùng: lịch sử, kết quả và đóng góp (mục 5.2.2)."""
from datetime import datetime
from typing import Any, Literal

from pydantic import BaseModel, ConfigDict, Field


class HistoryItem(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    history_id: int
    risk_level: str | None
    content_type: str
    result_status: str
    excerpt: str
    created_at: datetime


class HistoryPage(BaseModel):
    items: list[HistoryItem]
    total: int
    page: int
    size: int


class CheckResult(BaseModel):
    history_id: int
    text: str
    risk_level: str | None
    content_type: str
    result_status: str
    details: dict[str, Any]
    incomplete_reason: str | None = None
    spans: list[dict] = []
    explanation: str | None = None
    matched_rules: list[dict] = []
    evidence: list[dict] = []
    claims: list[dict] = []
    advice: list[str] = []
    school_notice: dict | None = None
    created_at: datetime


class ContributionCreate(BaseModel):
    type: Literal["WRONG_RESULT", "NEW_SAMPLE", "RULE_PROPOSAL"]
    history_id: int | None = None
    content: str | None = Field(default=None, max_length=5000)
    suggested_label: Literal["NONE", "FAKE_NEWS", "TOXIC", "BOTH"]
    reason: str | None = Field(default=None, max_length=1000)

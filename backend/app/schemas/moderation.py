"""Schema dữ liệu cho API kiểm duyệt đóng góp (mục 5.2.2)."""
from datetime import datetime
from typing import Any, Literal

from pydantic import BaseModel, ConfigDict


class ContributionSummary(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    contribution_id: int
    type: str
    status: str
    suggested_label: str
    summary: str
    created_at: datetime


class ContributionDetail(ContributionSummary):
    content: str
    reason: str | None
    reject_reason: str | None
    reviewed_at: datetime | None
    original_result: dict[str, Any] | None = None


class ContributionPage(BaseModel):
    items: list[ContributionSummary]
    total: int
    page: int
    size: int


class DecisionRequest(BaseModel):
    decision: Literal["ACCEPT", "REJECT"]
    reject_reason: str | None = None
    match_type: Literal["PHRASE", "PATTERN"] | None = None
    min_risk: Literal["MEDIUM", "HIGH"] | None = None

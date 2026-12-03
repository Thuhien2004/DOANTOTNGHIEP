"""Schema dữ liệu cho quản lý luật mẫu (mục 5.2.3)."""
from datetime import datetime
from typing import Literal

from pydantic import BaseModel, ConfigDict, Field

ViolationType = Literal["FAKE_NEWS", "TOXIC"]
MatchType = Literal["PHRASE", "PATTERN"]
MinRisk = Literal["MEDIUM", "HIGH"]
RuleStatus = Literal["ACTIVE", "INACTIVE"]


class RuleBody(BaseModel):
    violation_type: ViolationType
    match_type: MatchType
    min_risk: MinRisk
    content: str = Field(min_length=1, max_length=500)


class RuleCheckRequest(BaseModel):
    violation_type: ViolationType
    match_type: MatchType
    content: str = Field(default="", max_length=500)
    rule_id: int | None = None


class RuleCheckResponse(BaseModel):
    valid: bool
    message: str


class RuleResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    rule_id: int
    code: str = Field(validation_alias="rule_code")
    violation_type: str
    match_type: str
    min_risk: str
    content: str
    status: str


class RuleListResponse(BaseModel):
    items: list[RuleResponse]


class RuleStatusRequest(BaseModel):
    status: RuleStatus


class RuleHistoryItem(BaseModel):
    action: str
    actor: str
    created_at: datetime


class RuleHistoryResponse(BaseModel):
    items: list[RuleHistoryItem]

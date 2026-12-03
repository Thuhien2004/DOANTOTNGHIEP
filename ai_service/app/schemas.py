"""Hợp đồng dữ liệu giữa Backend và Dịch vụ AI (mục 5.4.1)."""
from typing import Any, Literal

from pydantic import BaseModel, Field


class AnalyzeRequest(BaseModel):
    text: str = Field(min_length=1, max_length=5000)


class AnalyzeResponse(BaseModel):
    risk_level: Literal["LOW", "MEDIUM", "HIGH"] | None
    content_type: Literal["FAKE_NEWS", "TOXIC", "BOTH", "NONE"]
    result_status: Literal["COMPLETE", "INCOMPLETE", "UNASSESSED"]
    details: dict[str, Any]
    spans: list[dict[str, int]] = []
    explanation: str | None = None
    matched_rules: list[dict[str, str]] = []
    evidence: list[dict[str, str]] = []
    claims: list[dict[str, Any]] = []  # phân tích từng câu (văn bản nhiều câu); rỗng khi chỉ có một câu


class LoadRequest(BaseModel):
    fake_model: str | None = Field(default=None, pattern=r"^[A-Za-z0-9_\-]+$")


class LoadResponse(BaseModel):
    loaded: bool
    model: str
    device: str
    load_seconds: float
    vram_mb: float | None
    evidence_loaded: bool = False
    evidence_note: str | None = None


class RuleIn(BaseModel):
    code: str = Field(min_length=1, max_length=20)
    violation_type: Literal["FAKE_NEWS", "TOXIC"]
    match_type: Literal["PHRASE", "PATTERN"]
    min_risk: Literal["MEDIUM", "HIGH"]
    content: str = Field(min_length=1, max_length=500)


class RulesReloadRequest(BaseModel):
    rules: list[RuleIn] = Field(max_length=5000)


class RulesReloadResponse(BaseModel):
    loaded: int
    skipped: list[str]


class EvidenceConfigRequest(BaseModel):
    enabled: bool


class EvidenceConfigResponse(BaseModel):
    enabled: bool

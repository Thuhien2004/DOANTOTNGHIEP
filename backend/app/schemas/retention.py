"""Schema dữ liệu cho chính sách lưu trữ (mục 5.2.4)."""
from pydantic import BaseModel


class RetentionResult(BaseModel):
    anonymized_history: int
    anonymized_contributions: int
    deleted_logs: int

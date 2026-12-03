"""Schema dữ liệu cho quản trị nguồn đối chiếu, tập dữ liệu và mô hình (mục 5.2.2)."""
from typing import Literal

from pydantic import BaseModel, ConfigDict, Field

URL_PATTERN = r"^https?://\S+$"
URL_HOAC_CUC_BO = r"^(https?://\S+|local://vifactcheck)$"


class SourceCreate(BaseModel):
    name: str = Field(min_length=1, max_length=100)
    endpoint: str = Field(min_length=10, max_length=500, pattern=URL_PATTERN)


class SourceUpdate(BaseModel):
    name: str | None = Field(default=None, min_length=1, max_length=100)
    endpoint: str | None = Field(default=None, min_length=10, max_length=500, pattern=URL_HOAC_CUC_BO)
    status: Literal["ENABLED", "DISABLED"] | None = None


class SourceResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    source_id: int
    name: str
    endpoint: str = Field(validation_alias="endpoint_url")
    status: str


class SourceListResponse(BaseModel):
    items: list[SourceResponse]


class DatasetOverview(BaseModel):
    unused_approved: int
    current_dataset_version: str | None


class ModelVersionItem(BaseModel):
    model_version_id: int
    version_name: str
    macro_f1: float | None
    recall_risk: float | None
    ece: float | None
    passed: bool
    status: str


class ModelVersionListResponse(BaseModel):
    items: list[ModelVersionItem]


class DeployRequest(BaseModel):
    model_version_id: int

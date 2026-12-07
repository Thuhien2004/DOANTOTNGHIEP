"""Ánh xạ các bảng quản trị: sources, dataset_versions, model_versions, model_deployments."""
from datetime import datetime

from sqlalchemy import Boolean, DateTime, Integer, Unicode, UnicodeText, text
from sqlalchemy.orm import Mapped, mapped_column

from app.core.db import Base


class Source(Base):
    __tablename__ = "sources"

    source_id: Mapped[int] = mapped_column(primary_key=True, autoincrement=True)
    name: Mapped[str] = mapped_column(Unicode(100), nullable=False)
    endpoint_url: Mapped[str] = mapped_column(Unicode(500), nullable=False)
    status: Mapped[str] = mapped_column(Unicode(10), nullable=False, default="ENABLED")
    updated_at: Mapped[datetime] = mapped_column(DateTime, nullable=False, default=datetime.now)


class DatasetVersion(Base):
    __tablename__ = "dataset_versions"

    dataset_version_id: Mapped[int] = mapped_column(primary_key=True, autoincrement=True)
    version_code: Mapped[str] = mapped_column(Unicode(30), nullable=False, unique=True)
    sample_count: Mapped[int] = mapped_column(Integer, nullable=False)
    storage_path: Mapped[str] = mapped_column(Unicode(500), nullable=False)
    created_by: Mapped[int] = mapped_column(Integer, nullable=False)
    created_at: Mapped[datetime] = mapped_column(
        DateTime, nullable=False, server_default=text("SYSDATETIME()")
    )


class ModelVersion(Base):
    __tablename__ = "model_versions"

    model_version_id: Mapped[int] = mapped_column(primary_key=True, autoincrement=True)
    version_code: Mapped[str] = mapped_column(Unicode(30), nullable=False, unique=True)
    dataset_version_id: Mapped[int] = mapped_column(Integer, nullable=False)
    model_path: Mapped[str] = mapped_column(Unicode(500), nullable=False)
    evaluation: Mapped[str] = mapped_column(UnicodeText, nullable=False)
    passed: Mapped[bool] = mapped_column(Boolean, nullable=False)
    status: Mapped[str] = mapped_column(Unicode(10), nullable=False, default="CANDIDATE")
    created_at: Mapped[datetime] = mapped_column(
        DateTime, nullable=False, server_default=text("SYSDATETIME()")
    )


class ModelDeployment(Base):
    __tablename__ = "model_deployments"

    deployment_id: Mapped[int] = mapped_column(primary_key=True, autoincrement=True)
    model_version_id: Mapped[int] = mapped_column(Integer, nullable=False)
    action: Mapped[str] = mapped_column(Unicode(10), nullable=False)
    actor_id: Mapped[int] = mapped_column(Integer, nullable=False)
    created_at: Mapped[datetime] = mapped_column(
        DateTime, nullable=False, server_default=text("SYSDATETIME()")
    )

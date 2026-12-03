"""Nghiệp vụ quản trị nguồn đối chiếu, tập dữ liệu và phiên bản mô hình (mục 5.2.2, 5.2.4)."""
import json
import logging
import re
from datetime import datetime

from fastapi import HTTPException, status
from sqlalchemy import func
from sqlalchemy.orm import Session

from app.ai_client import client as ai_client
from app.models.admin_tables import DatasetVersion, ModelDeployment, ModelVersion, Source
from app.models.contribution import Contribution
from app.schemas.admin_resources import SourceCreate, SourceUpdate
from app.services import dong_bo_nguon, log_service

log = logging.getLogger(__name__)
MA_THU_MUC_MO_HINH = re.compile(r"^models/([A-Za-z0-9_\-]+)$")


def nap_vao_dich_vu_ai(model_path: str) -> None:
    """Bảo Dịch vụ AI nạp đúng mô hình của phiên bản trước khi đổi trạng thái trong CSDL, để CSDL không bao giờ báo "đang chạy" một bản mà
    Dịch vụ AI chưa phục vụ. Đường dẫn dạng cũ (không phải models/<tên>) không nạp được theo tên nên bỏ qua và ghi cảnh báo."""
    m = MA_THU_MUC_MO_HINH.match((model_path or "").strip())
    if m is None:
        log.warning("Phiên bản có model_path %r không nạp được theo tên; chỉ đổi trạng thái trong CSDL", model_path)
        return
    ai_client.nap_mo_hinh(m.group(1))


def liet_ke_nguon(db: Session) -> list[Source]:
    return db.query(Source).order_by(Source.source_id).all()


def tao_nguon(db: Session, body: SourceCreate, actor_id: int) -> Source:
    nguon = Source(
        name=body.name.strip(),
        endpoint_url=body.endpoint.strip(),
        status="ENABLED",
        updated_at=datetime.now(),
    )
    db.add(nguon)
    db.flush()
    log_service.ghi_nhat_ky(db, "SOURCE_CREATE", actor_id=actor_id,
                            target=f"source:{nguon.source_id}", detail={"name": nguon.name})
    db.commit()
    db.refresh(nguon)
    return nguon


def cap_nhat_nguon(db: Session, source_id: int, body: SourceUpdate, actor_id: int) -> Source:
    nguon = db.get(Source, source_id)
    if nguon is None:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "Không tìm thấy nguồn đối chiếu")
    truoc = {"name": nguon.name, "endpoint": nguon.endpoint_url, "status": nguon.status}
    if body.name is not None:
        nguon.name = body.name.strip()
    if body.endpoint is not None:
        nguon.endpoint_url = body.endpoint.strip()
    if body.status is not None:
        nguon.status = body.status
    nguon.updated_at = datetime.now()
    db.flush()
    log_service.ghi_nhat_ky(
        db, "SOURCE_UPDATE", actor_id=actor_id, target=f"source:{nguon.source_id}",
        detail={"before": truoc,
                "after": {"name": nguon.name, "endpoint": nguon.endpoint_url, "status": nguon.status}},
    )
    db.commit()
    db.refresh(nguon)
    dong_bo_nguon.dong_bo(db)
    return nguon


def tong_quan_du_lieu(db: Session) -> dict:
    chua_dung = (
        db.query(func.count(Contribution.contribution_id))
        .filter(Contribution.status == "ACCEPTED", Contribution.dataset_version_id.is_(None),
                Contribution.type != "RULE_PROPOSAL")
        .scalar()
    )
    moi_nhat = (
        db.query(DatasetVersion)
        .order_by(DatasetVersion.created_at.desc(), DatasetVersion.dataset_version_id.desc())
        .first()
    )
    return {
        "unused_approved": chua_dung,
        "current_dataset_version": moi_nhat.version_code if moi_nhat else None,
    }


def _chi_so(evaluation: str, khoa: str) -> float | None:
    try:
        gia_tri = json.loads(evaluation).get(khoa)
    except (ValueError, AttributeError):
        return None
    return float(gia_tri) if isinstance(gia_tri, (int, float)) else None


def liet_ke_phien_ban(db: Session) -> list[dict]:
    rows = (
        db.query(ModelVersion)
        .order_by(ModelVersion.created_at.desc(), ModelVersion.model_version_id.desc())
        .all()
    )
    return [
        {
            "model_version_id": m.model_version_id,
            "version_name": m.version_code,
            "macro_f1": _chi_so(m.evaluation, "macro_f1"),
            "recall_risk": _chi_so(m.evaluation, "recall_risk"),
            "ece": _chi_so(m.evaluation, "ece"),
            "passed": m.passed,
            "status": m.status,
        }
        for m in rows
    ]


def trien_khai(db: Session, model_version_id: int, actor_id: int) -> None:
    moi = db.get(ModelVersion, model_version_id)
    if moi is None:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "Không tìm thấy phiên bản mô hình")
    if not moi.passed:
        raise HTTPException(status.HTTP_409_CONFLICT, "Phiên bản chưa đạt tiêu chí, không thể triển khai")
    if moi.status == "ACTIVE":
        raise HTTPException(status.HTTP_409_CONFLICT, "Phiên bản này đang chạy")

    nap_vao_dich_vu_ai(moi.model_path)
    dang_chay = db.query(ModelVersion).filter(ModelVersion.status == "ACTIVE").first()
    ma_thay_the = dang_chay.version_code if dang_chay is not None else None
    if dang_chay is not None:
        dang_chay.status = "ARCHIVED"
        db.flush()
    moi.status = "ACTIVE"
    db.add(ModelDeployment(model_version_id=moi.model_version_id, action="DEPLOY", actor_id=actor_id))
    log_service.ghi_nhat_ky(
        db, "MODEL_DEPLOY", actor_id=actor_id, target=f"model:{moi.model_version_id}",
        detail={"version": moi.version_code, "replaced": ma_thay_the},
    )
    db.commit()


def hoan_tac(db: Session, actor_id: int) -> None:
    dang_chay = db.query(ModelVersion).filter(ModelVersion.status == "ACTIVE").first()
    if dang_chay is None:
        raise HTTPException(status.HTTP_409_CONFLICT, "Chưa có phiên bản đang chạy")
    lan_truoc = (
        db.query(ModelDeployment)
        .filter(
            ModelDeployment.action.in_(["DEPLOY", "ROLLBACK"]),
            ModelDeployment.model_version_id != dang_chay.model_version_id,
        )
        .order_by(ModelDeployment.deployment_id.desc())
        .first()
    )
    if lan_truoc is None:
        raise HTTPException(status.HTTP_409_CONFLICT, "Không có phiên bản trước để hoàn tác")
    dich = db.get(ModelVersion, lan_truoc.model_version_id)
    nap_vao_dich_vu_ai(dich.model_path)
    tu = dang_chay.version_code
    dang_chay.status = "ARCHIVED"
    db.flush()
    dich.status = "ACTIVE"
    db.add(ModelDeployment(model_version_id=dich.model_version_id, action="ROLLBACK", actor_id=actor_id))
    log_service.ghi_nhat_ky(
        db, "MODEL_ROLLBACK", actor_id=actor_id, target=f"model:{dich.model_version_id}",
        detail={"from": tu, "to": dich.version_code},
    )
    db.commit()

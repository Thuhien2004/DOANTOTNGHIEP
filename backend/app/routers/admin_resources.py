"""API quản trị nguồn đối chiếu, tập dữ liệu và mô hình, chỉ dành cho ADMIN (mục 5.2.2)."""
from fastapi import APIRouter, Depends, Response
from pydantic import BaseModel
from sqlalchemy.orm import Session

from app.ai_client import client as ai_client
from app.core.db import get_db
from app.core.deps import require_role
from app.models.user import User
from app.schemas.admin_resources import (
    DatasetOverview,
    DeployRequest,
    ModelVersionListResponse,
    SourceCreate,
    SourceListResponse,
    SourceResponse,
    SourceUpdate,
)
from app.services import admin_resource_service as svc
from app.services import huan_luyen_service, log_service
from app.services import kho_nguon_ngoai as kho_nguon_ngoai_service

router = APIRouter(prefix="/api/admin", tags=["Quản trị viên - Nguồn và mô hình"])
quyen_admin = require_role("ADMIN")


@router.get("/sources", response_model=SourceListResponse)
def ds_nguon(db: Session = Depends(get_db), admin: User = Depends(quyen_admin)):
    return {"items": [SourceResponse.model_validate(s) for s in svc.liet_ke_nguon(db)]}


@router.post("/sources", response_model=SourceResponse, status_code=201)
def tao_nguon(body: SourceCreate, db: Session = Depends(get_db), admin: User = Depends(quyen_admin)):
    return SourceResponse.model_validate(svc.tao_nguon(db, body, admin.user_id))


@router.put("/sources/{source_id}", response_model=SourceResponse)
def cap_nhat_nguon(source_id: int, body: SourceUpdate, db: Session = Depends(get_db),
                   admin: User = Depends(quyen_admin)):
    return SourceResponse.model_validate(svc.cap_nhat_nguon(db, source_id, body, admin.user_id))


@router.get("/dataset", response_model=DatasetOverview)
def tong_quan_du_lieu(db: Session = Depends(get_db), admin: User = Depends(quyen_admin)):
    return svc.tong_quan_du_lieu(db)


@router.get("/model/versions", response_model=ModelVersionListResponse)
def phien_ban(db: Session = Depends(get_db), admin: User = Depends(quyen_admin)):
    return {"items": svc.liet_ke_phien_ban(db)}


@router.post("/model/deploy", status_code=204)
def trien_khai(body: DeployRequest, db: Session = Depends(get_db), admin: User = Depends(quyen_admin)):
    svc.trien_khai(db, body.model_version_id, admin.user_id)
    return Response(status_code=204)


@router.post("/model/rollback", status_code=204)
def hoan_tac(db: Session = Depends(get_db), admin: User = Depends(quyen_admin)):
    svc.hoan_tac(db, admin.user_id)
    return Response(status_code=204)


@router.post("/model/train", status_code=202)
def huan_luyen(db: Session = Depends(get_db), admin: User = Depends(quyen_admin)):
    huan_luyen_service.bat_dau(db, admin.user_id)
    return {"status": "RUNNING"}


class _YKienPhuBody(BaseModel):
    enabled: bool


@router.get("/y-kien-phu")
def doc_y_kien_phu(admin: User = Depends(quyen_admin)):
    """Trạng thái nhánh ý kiến phụ từ mô hình ngoài (mặc định tắt)."""
    return ai_client.y_kien_phu(None)


@router.put("/y-kien-phu")
def dat_y_kien_phu(body: _YKienPhuBody, db: Session = Depends(get_db), admin: User = Depends(quyen_admin)):
    """Bật/tắt nhánh ý kiến phụ. Khi bật, một phần văn bản (chỉ bài có kết quả Thấp và chưa được nguồn chính thống xác nhận) được gửi tới nhà cung cấp mô hình ngoài."""
    kq = ai_client.y_kien_phu(body.enabled)
    log_service.ghi_nhat_ky(db, "SECONDARY_OPINION_CONFIG", actor_id=admin.user_id, detail={"enabled": body.enabled})
    db.commit()
    return kq


@router.get("/corpus-sources")
def kho_nguon_ngoai(admin: User = Depends(quyen_admin)):
    """Các nguồn trong kho bài đối chiếu đã thu thập, kèm số bài và thời điểm cập nhật gần nhất."""
    return kho_nguon_ngoai_service.thong_ke()

"""Đồng bộ trạng thái bật/tắt của nguồn đối chiếu cục bộ sang Dịch vụ AI (mục 5.4.4)."""
import logging

from sqlalchemy.orm import Session

from app.ai_client import client as ai_client
from app.models.admin_tables import Source

log = logging.getLogger(__name__)
NGUON_CUC_BO = "local://vifactcheck"


def quyet_dinh(trang_thai_cac_nguon: list[str]) -> bool:
    """Chưa có dòng nguồn cục bộ thì coi là bật; có thì bật khi ít nhất một dòng ENABLED."""
    return not trang_thai_cac_nguon or "ENABLED" in trang_thai_cac_nguon


def nguon_cuc_bo_dang_bat(db: Session) -> bool:
    dong = db.query(Source.status).filter(Source.endpoint_url == NGUON_CUC_BO).all()
    return quyet_dinh([d[0] for d in dong])


def dong_bo(db: Session) -> bool:
    """Đẩy trạng thái sang Dịch vụ AI. Lỗi chỉ ghi nhật ký, không làm hỏng thao tác của người dùng."""
    try:
        ai_client.cau_hinh_nguon(nguon_cuc_bo_dang_bat(db))
        return True
    except Exception:
        log.warning("Không đồng bộ được cấu hình nguồn đối chiếu sang Dịch vụ AI", exc_info=True)
        return False

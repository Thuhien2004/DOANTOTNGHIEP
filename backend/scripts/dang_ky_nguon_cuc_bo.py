"""Đăng ký nguồn đối chiếu cục bộ (chỉ mục ViFactCheck) vào bảng sources nếu chưa có (mục 5.4.4).

Chạy từ thư mục backend:
    ..\\.venv\\Scripts\\python.exe -m scripts.dang_ky_nguon_cuc_bo
"""
from datetime import datetime

from app.core.db import SessionLocal
from app.models.admin_tables import Source
from app.services.dong_bo_nguon import NGUON_CUC_BO


def main() -> None:
    with SessionLocal() as db:
        co = db.query(Source).filter(Source.endpoint_url == NGUON_CUC_BO).first()
        if co is not None:
            print(f"Đã có nguồn cục bộ (source_id = {co.source_id}, trạng thái {co.status}).")
            return
        nguon = Source(name="Chỉ mục cục bộ ViFactCheck", endpoint_url=NGUON_CUC_BO,
                       status="ENABLED", updated_at=datetime.now())
        db.add(nguon)
        db.commit()
        db.refresh(nguon)
        print(f"Đã đăng ký nguồn cục bộ (source_id = {nguon.source_id}).")


if __name__ == "__main__":
    main()

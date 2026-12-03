"""Đăng ký phiên bản mô hình đang chạy và triển khai (mục 5.2.4, 5.4.1).

Chạy từ thư mục backend, một lần duy nhất:
    ..\\.venv\\Scripts\\python.exe -m scripts.dang_ky_mo_hinh --admin-email EMAIL_ADMIN
Script không đọc hay in mật khẩu.
"""
import argparse
import json

from app.core.db import SessionLocal
from app.models.admin_tables import DatasetVersion, ModelVersion
from app.models.user import User
from app.services import admin_resource_service

MA_PHIEN_BAN = "V-PHOBERT-S42"
MA_TAP_DU_LIEU = "DS-REINTEL-VIHSD"
# Tổng mẫu huấn luyện: ReINTEL train 3.101 + ViHSD train 22.380
SO_MAU = 25481
DUONG_DAN = "models/deploy_fake; models/deploy_toxic"

# Chỉ ghi số đã có trong tài liệu nguồn (mục 4.4, 4.5, 4.9 và results/)
DANH_GIA = {
    "tin_gia": {
        "tap": "ReINTEL đóng băng (590 bài), một lần chạy",
        "pr_auc": 0.692,
        "ece_truoc": 0.029,
        "ece_sau": 0.012,
        "tau1": 0.06,
        "tau2": 0.68,
    },
    "doc_hai": {
        "tap": "ViHSD test (5.701 mẫu), seed 42",
        "macro_f1_3_lop": 0.672,
        "pr_auc": 0.765,
        "ece_truoc": 0.077,
        "ece_sau": 0.022,
    },
}


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--admin-email", required=True)
    args = parser.parse_args()

    db = SessionLocal()
    try:
        admin = (
            db.query(User)
            .filter(User.email == args.admin_email.strip().lower(), User.role == "ADMIN")
            .first()
        )
        if admin is None:
            raise SystemExit("Không tìm thấy tài khoản ADMIN với email này.")

        if db.query(ModelVersion).filter(ModelVersion.version_code == MA_PHIEN_BAN).first():
            print("Phiên bản đã tồn tại, không tạo lại.")
            return

        ds = db.query(DatasetVersion).filter(DatasetVersion.version_code == MA_TAP_DU_LIEU).first()
        if ds is None:
            ds = DatasetVersion(
                version_code=MA_TAP_DU_LIEU,
                sample_count=SO_MAU,
                storage_path=DUONG_DAN,
                created_by=admin.user_id,
            )
            db.add(ds)
            db.flush()

        mv = ModelVersion(
            version_code=MA_PHIEN_BAN,
            dataset_version_id=ds.dataset_version_id,
            model_path=DUONG_DAN,
            evaluation=json.dumps(DANH_GIA, ensure_ascii=False),
            passed=True,
            status="CANDIDATE",
        )
        db.add(mv)
        db.commit()
        db.refresh(mv)

        admin_resource_service.trien_khai(db, mv.model_version_id, admin.user_id)
        print(f"Đã triển khai {MA_PHIEN_BAN} (model_version_id = {mv.model_version_id}).")
    finally:
        db.close()


if __name__ == "__main__":
    main()

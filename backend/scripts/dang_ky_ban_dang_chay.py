"""Đăng ký mô hình tin giả ĐANG PHỤC VỤ làm phiên bản đang chạy trong CSDL (để Hoàn tác về đúng bản này sau khi triển khai ứng viên mới).

Vì sao cần: phiên bản đăng ký lần đầu (V-PHOBERT-S42) ghi đường dẫn dạng cũ "models/deploy_fake; models/deploy_toxic" nên không nạp lại được theo tên,
trong khi Dịch vụ AI thực tế đang phục vụ một thư mục khác (ví dụ deploy_fake_v2). Script đo mô hình bằng CÙNG mã đánh giá của hậu trường huấn luyện
(tập đóng băng) rồi ghi một phiên bản ACTIVE có model_path = models/<tên> và một dòng triển khai; bản đang ACTIVE cũ chuyển sang lưu trữ.

Chạy từ thư mục backend (cần admin đã có; chạy lại với cùng mã thì không tạo trùng):
    ..\\.venv\\Scripts\\python.exe -m scripts.dang_ky_ban_dang_chay --admin-email EMAIL [--ten deploy_fake_v2] [--ma V-FAKE-V2]
"""
import argparse
import json
import sys
from pathlib import Path

from app.core.db import SessionLocal
from app.models.admin_tables import DatasetVersion, ModelDeployment, ModelVersion
from app.models.user import User
from app.services import log_service

GOC = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(GOC / "ai_service" / "scripts"))
sys.path.insert(0, str(GOC / "ai_service"))


def do_mo_hinh(ten: str) -> dict:
    import hau_truong_huan_luyen as hlt
    import torch

    thu_muc = GOC / "models" / ten
    if not thu_muc.exists():
        raise SystemExit(f"Không thấy thư mục mô hình: {thu_muc}")
    thiet_bi = "cuda" if torch.cuda.is_available() else "cpu"
    bo = hlt.Bo(thu_muc, thiet_bi)
    kq = hlt.danh_gia(bo, hlt.doc_hieu_chuan(thu_muc), hlt.doc_tap_dong_bang())
    ru = kq["reintel_test"]
    return {"macro_f1": ru["macro_f1_tau1"], "recall_risk": ru["recall_tau1"], "ece": ru["ece"],
            "tap_danh_gia": "ReINTEL test (711), tin chính thống test (1.281), tập thử thách (38), đóng băng", "chi_tiet": kq}


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--admin-email", required=True)
    ap.add_argument("--ten", default="deploy_fake_v2", help="tên thư mục trong models đang được Dịch vụ AI phục vụ")
    ap.add_argument("--ma", default="V-FAKE-V2")
    ap.add_argument("--so-mau", type=int, default=8402, help="số mẫu huấn luyện (v2: ReINTEL 3.307 + tin chính thống 1.607 + tổng hợp 488 + bình luận 3.000)")
    a = ap.parse_args()
    with SessionLocal() as db:
        admin = db.query(User).filter(User.email == a.admin_email.strip().lower(), User.role == "ADMIN").first()
        if admin is None:
            raise SystemExit("Không tìm thấy tài khoản ADMIN với email này.")
        if db.query(ModelVersion).filter(ModelVersion.version_code == a.ma).first():
            print("Phiên bản đã tồn tại, không tạo lại.")
            return
        admin_id = admin.user_id
    danh_gia = do_mo_hinh(a.ten)
    with SessionLocal() as db:
        ds = DatasetVersion(version_code=f"DS-{a.ma}", sample_count=a.so_mau, storage_path="data/split_tin_gia_v2; data/split_v2; data/tong_hop", created_by=admin_id)
        db.add(ds)
        db.flush()
        cu = db.query(ModelVersion).filter(ModelVersion.status == "ACTIVE").all()
        for m in cu:
            m.status = "ARCHIVED"
        db.flush()
        mv = ModelVersion(version_code=a.ma, dataset_version_id=ds.dataset_version_id, model_path=f"models/{a.ten}",
                          evaluation=json.dumps(danh_gia, ensure_ascii=False), passed=True, status="ACTIVE")
        db.add(mv)
        db.flush()
        db.add(ModelDeployment(model_version_id=mv.model_version_id, action="DEPLOY", actor_id=admin_id))
        log_service.ghi_nhat_ky(db, "MODEL_DEPLOY", actor_id=admin_id, target=f"model:{mv.model_version_id}",
                                detail={"version": a.ma, "replaced": [m.version_code for m in cu], "note": "đăng ký bản đang phục vụ"})
        db.commit()
        print(f"Đã đăng ký {a.ma} (models/{a.ten}) là phiên bản đang chạy; macro_f1={danh_gia['macro_f1']:.3f}, recall={danh_gia['recall_risk']:.3f}")


if __name__ == "__main__":
    main()

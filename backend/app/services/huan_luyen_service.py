"""Huấn luyện nền cho học liên tục có kiểm duyệt (mục 5.4.4): nhận yêu cầu (202), mỗi lúc một vòng (409),
chạy hậu trường ở luồng riêng; khi xong mới tạo phiên bản dữ liệu, đánh dấu đóng góp đã dùng và lưu ứng viên.
Vòng thất bại hoặc bị dừng giữa chừng thì đóng góp vẫn ở trạng thái chưa dùng."""
import json
import logging
import threading
from datetime import datetime
from pathlib import Path

from fastapi import HTTPException, status
from sqlalchemy.orm import Session

from app.core.config import BACKEND_DIR, get_settings
from app.core.db import SessionLocal
from app.models.admin_tables import DatasetVersion, ModelVersion
from app.models.contribution import Contribution
from app.services import log_service
from app.services.hau_truong import HauTruong, HauTruongTienTrinh, KetQuaHuanLuyen

log = logging.getLogger(__name__)
_khoa = threading.Lock()
_dang_chay = False
_luong: threading.Thread | None = None
KICH_THUOC_LO = 500


def dang_chay() -> bool:
    return _dang_chay


def cho_xong(gioi_han_giay: float = 30) -> None:
    """Chờ luồng nền kết thúc (dùng trong kiểm thử)."""
    luong = _luong
    if luong is not None:
        luong.join(gioi_han_giay)


def lay_hau_truong() -> HauTruong | None:
    cau_hinh = get_settings()
    if not cau_hinh.train_command.strip():
        return None
    return HauTruongTienTrinh(cau_hinh.train_command, cau_hinh.train_timeout_seconds)


def _thu_muc_goc() -> Path:
    return (BACKEND_DIR / get_settings().train_dir).resolve()


def _lay_dong_gop(db: Session) -> list[Contribution]:
    """Đóng góp đã duyệt, chưa dùng, không phải đề xuất luật."""
    return (
        db.query(Contribution)
        .filter(Contribution.status == "ACCEPTED", Contribution.dataset_version_id.is_(None),
                Contribution.type != "RULE_PROPOSAL")
        .order_by(Contribution.contribution_id)
        .all()
    )


def bat_dau(db: Session, actor_id: int) -> None:
    """Kiểm tra điều kiện rồi khởi chạy vòng nền. 503: chưa cấu hình hậu trường; 409: đang chạy hoặc không có dữ liệu."""
    global _dang_chay, _luong
    hau_truong = lay_hau_truong()
    if hau_truong is None:
        raise HTTPException(status.HTTP_503_SERVICE_UNAVAILABLE, "Chưa cấu hình hậu trường huấn luyện")
    with _khoa:
        if _dang_chay:
            raise HTTPException(status.HTTP_409_CONFLICT, "Đang có một vòng huấn luyện chạy")
        dong_gop = _lay_dong_gop(db)
        if not dong_gop:
            raise HTTPException(status.HTTP_409_CONFLICT, "Không có đóng góp đã duyệt chưa sử dụng")
        _dang_chay = True
    try:
        mau = [{"id": c.contribution_id, "text": c.content, "label": c.suggested_label, "type": c.type}
               for c in dong_gop]
        dang_chay_ma = db.query(ModelVersion.version_code).filter(ModelVersion.status == "ACTIVE").scalar()
        log_service.ghi_nhat_ky(db, "TRAIN_START", actor_id=actor_id, detail={"samples": len(mau)})
        db.commit()
        luong = threading.Thread(target=_chay_vong, args=(hau_truong, mau, dang_chay_ma, actor_id), daemon=True)
        luong.start()
    except Exception:
        with _khoa:
            _dang_chay = False
        raise
    _luong = luong


def _chay_vong(hau_truong: HauTruong, mau: list[dict], ma_dang_chay: str | None, actor_id: int) -> None:
    global _dang_chay
    try:
        try:
            ma = datetime.now().strftime("%Y%m%d%H%M%S")
            vao = _thu_muc_goc() / ma / "vao"
            vao.mkdir(parents=True, exist_ok=True)
            with open(vao / "du_lieu.jsonl", "w", encoding="utf-8") as tep:
                for m in mau:
                    tep.write(json.dumps(m, ensure_ascii=False) + "\n")
            ket_qua = hau_truong.chay(vao, vao.parent / "ra", ma_dang_chay)
            _luu_ung_vien(ma, vao, mau, ket_qua, actor_id)
        except Exception as loi:
            log.exception("Vòng huấn luyện thất bại")
            _ghi_that_bai(actor_id, loi)
    finally:
        with _khoa:
            _dang_chay = False


def _luu_ung_vien(ma: str, vao: Path, mau: list[dict], ket_qua: KetQuaHuanLuyen, actor_id: int) -> None:
    ids = [m["id"] for m in mau]
    with SessionLocal() as db:
        ds = DatasetVersion(version_code=f"DS-{ma}", sample_count=len(mau), storage_path=str(vao),
                            created_by=actor_id)
        db.add(ds)
        db.flush()
        for i in range(0, len(ids), KICH_THUOC_LO):
            db.query(Contribution).filter(
                Contribution.contribution_id.in_(ids[i:i + KICH_THUOC_LO]),
                Contribution.dataset_version_id.is_(None),
            ).update({"dataset_version_id": ds.dataset_version_id}, synchronize_session=False)
        mv = ModelVersion(version_code=f"V-HLT-{ma}", dataset_version_id=ds.dataset_version_id,
                          model_path=ket_qua.model_path,
                          evaluation=json.dumps(ket_qua.evaluation, ensure_ascii=False),
                          passed=ket_qua.passed, status="CANDIDATE")
        db.add(mv)
        db.flush()
        log_service.ghi_nhat_ky(
            db, "TRAIN_DONE", actor_id=actor_id, target=f"model:{mv.model_version_id}",
            detail={"dataset": ds.version_code, "version": mv.version_code, "passed": ket_qua.passed,
                    "samples": len(mau)},
        )
        db.commit()


def _ghi_that_bai(actor_id: int, loi: Exception) -> None:
    try:
        with SessionLocal() as db:
            log_service.ghi_nhat_ky(db, "TRAIN_FAILED", actor_id=actor_id, detail={"reason": str(loi)[:500]})
            db.commit()
    except Exception:
        log.exception("Không ghi được nhật ký lỗi huấn luyện")

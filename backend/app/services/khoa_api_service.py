"""Khóa API cho đơn vị bên thứ ba: tạo, thu hồi, xác thực và tính hạn mức theo ngày."""
import hashlib
import secrets
from datetime import date, datetime

from fastapi import Depends, Header, HTTPException, status
from sqlalchemy import text
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from app.core.db import get_db
from app.models.nang_cao import ApiKey
from app.services import log_service

TIEN_TO = "tg_"
SO_KHOA_TOI_DA = 20


def _bam(khoa: str) -> str:
    return hashlib.sha256(khoa.encode()).hexdigest()


def tao(db: Session, user_id: int, ten: str, han_muc: int) -> tuple[ApiKey, str]:
    if db.query(ApiKey).filter(ApiKey.user_id == user_id, ApiKey.status == "ACTIVE").count() >= SO_KHOA_TOI_DA:
        raise HTTPException(status.HTTP_409_CONFLICT, f"Đã đạt tối đa {SO_KHOA_TOI_DA} khóa đang hoạt động")
    khoa = TIEN_TO + secrets.token_urlsafe(32)
    k = ApiKey(user_id=user_id, name=ten.strip(), prefix=khoa[:11], key_hash=_bam(khoa), daily_quota=han_muc)
    db.add(k)
    db.flush()
    log_service.ghi_nhat_ky(db, "APIKEY_CREATE", actor_id=user_id, target=f"apikey:{k.key_id}",
                            detail={"name": k.name, "quota": han_muc})
    db.commit()
    db.refresh(k)
    return k, khoa


def liet_ke(db: Session) -> list[ApiKey]:
    return db.query(ApiKey).order_by(ApiKey.key_id.desc()).all()


def thu_hoi(db: Session, key_id: int, actor_id: int) -> None:
    k = db.get(ApiKey, key_id)
    if k is None:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "Không tìm thấy khóa API")
    k.status = "REVOKED"
    log_service.ghi_nhat_ky(db, "APIKEY_REVOKE", actor_id=actor_id, target=f"apikey:{k.key_id}")
    db.commit()


def _tinh_han_muc(db: Session, k: ApiKey) -> None:
    """Tăng bộ đếm trong ngày một cách nguyên tử; hết hạn mức thì báo 429."""
    hom_nay = date.today()
    tham_so = {"k": k.key_id, "d": hom_nay, "q": k.daily_quota}
    cap_nhat = text("UPDATE api_key_usage SET request_count = request_count + 1 "
                    "WHERE key_id = :k AND usage_date = :d AND request_count < :q")
    if db.execute(cap_nhat, tham_so).rowcount == 0:
        da_co = db.execute(text("SELECT 1 FROM api_key_usage WHERE key_id = :k AND usage_date = :d"), tham_so).first()
        if da_co is None:
            try:
                db.execute(text("INSERT INTO api_key_usage (key_id, usage_date, request_count) VALUES (:k, :d, 1)"),
                           tham_so)
            except IntegrityError:  # hai yêu cầu đầu ngày cùng tạo dòng: thử cộng lại
                db.rollback()
                if db.execute(cap_nhat, tham_so).rowcount == 0:
                    raise HTTPException(status.HTTP_429_TOO_MANY_REQUESTS, "Đã hết hạn mức yêu cầu trong ngày")
        else:
            db.rollback()
            raise HTTPException(status.HTTP_429_TOO_MANY_REQUESTS, "Đã hết hạn mức yêu cầu trong ngày",
                                headers={"Retry-After": "3600"})
    db.query(ApiKey).filter(ApiKey.key_id == k.key_id).update({"last_used_at": datetime.now()})
    db.commit()


def xac_thuc(x_api_key: str | None = Header(None), db: Session = Depends(get_db)) -> ApiKey:
    """Dependency: kiểm tra khóa và trừ hạn mức."""
    if not x_api_key:
        raise HTTPException(status.HTTP_401_UNAUTHORIZED, "Thiếu khóa API (tiêu đề X-API-Key)")
    k = db.query(ApiKey).filter(ApiKey.key_hash == _bam(x_api_key)).first()
    if k is None or k.status != "ACTIVE":
        raise HTTPException(status.HTTP_401_UNAUTHORIZED, "Khóa API không hợp lệ hoặc đã bị thu hồi")
    _tinh_han_muc(db, k)
    return k


def dung_hom_nay(db: Session, k: ApiKey) -> int:
    d = db.execute(text("SELECT request_count FROM api_key_usage WHERE key_id = :k AND usage_date = :d"),
                   {"k": k.key_id, "d": date.today()}).scalar()
    return d or 0

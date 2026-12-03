"""Uy tín tên miền do quản trị viên quản lý; tra cứu theo tên miền chính xác hoặc tên miền cha."""
import urllib.parse
from datetime import datetime

from fastapi import HTTPException, status
from sqlalchemy.orm import Session

from app.models.nang_cao import DomainReputation
from app.services import log_service


def chuan_hoa_ten_mien(gia_tri: str) -> str:
    """Nhận tên miền hoặc cả đường dẫn; trả tên miền viết thường, bỏ www và cổng."""
    gia_tri = gia_tri.strip().lower()
    host = urllib.parse.urlsplit(gia_tri if "//" in gia_tri else "//" + gia_tri).hostname or ""
    host = host.rstrip(".")
    return host[4:] if host.startswith("www.") else host


def tra_cuu(db: Session, url: str) -> dict | None:
    """Trả {domain, rating, note} của tên miền khớp dài nhất (vd. a.b.vn khớp b.vn), hoặc None."""
    host = chuan_hoa_ten_mien(url)
    if not host:
        return None
    phan = host.split(".")
    ung_vien = [".".join(phan[i:]) for i in range(len(phan) - 1)]  # bỏ phần cuối cùng (TLD đứng một mình)
    if not ung_vien:
        return None
    dong = {d.domain: d for d in db.query(DomainReputation).filter(DomainReputation.domain.in_(ung_vien)).all()}
    for c in ung_vien:  # dài nhất trước
        if c in dong:
            return {"domain": c, "rating": dong[c].rating, "note": dong[c].note}
    return None


def liet_ke(db: Session) -> list[DomainReputation]:
    return db.query(DomainReputation).order_by(DomainReputation.domain).all()


def _hop_le(ten_mien: str) -> None:
    if "." not in ten_mien or " " in ten_mien or len(ten_mien) > 255:
        raise HTTPException(status.HTTP_422_UNPROCESSABLE_CONTENT, "Tên miền không hợp lệ.")


def tao(db: Session, ten_mien: str, rating: str, note: str | None, actor_id: int) -> DomainReputation:
    ten_mien = chuan_hoa_ten_mien(ten_mien)
    _hop_le(ten_mien)
    if db.query(DomainReputation).filter(DomainReputation.domain == ten_mien).first():
        raise HTTPException(status.HTTP_409_CONFLICT, "Tên miền đã có trong danh sách.")
    d = DomainReputation(domain=ten_mien, rating=rating, note=note, updated_by=actor_id, updated_at=datetime.now())
    db.add(d)
    db.flush()
    log_service.ghi_nhat_ky(db, "DOMAIN_CREATE", actor_id=actor_id, target=f"domain:{d.domain_id}",
                            detail={"domain": ten_mien, "rating": rating})
    db.commit()
    db.refresh(d)
    return d


def cap_nhat(db: Session, domain_id: int, rating: str | None, note: str | None, actor_id: int) -> DomainReputation:
    d = db.get(DomainReputation, domain_id)
    if d is None:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "Không tìm thấy tên miền.")
    if rating is not None:
        d.rating = rating
    if note is not None:
        d.note = note
    d.updated_by, d.updated_at = actor_id, datetime.now()
    log_service.ghi_nhat_ky(db, "DOMAIN_UPDATE", actor_id=actor_id, target=f"domain:{d.domain_id}",
                            detail={"domain": d.domain, "rating": d.rating})
    db.commit()
    db.refresh(d)
    return d


def xoa(db: Session, domain_id: int, actor_id: int) -> None:
    d = db.get(DomainReputation, domain_id)
    if d is None:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "Không tìm thấy tên miền.")
    log_service.ghi_nhat_ky(db, "DOMAIN_DELETE", actor_id=actor_id, target=f"domain:{d.domain_id}",
                            detail={"domain": d.domain})
    db.delete(d)
    db.commit()

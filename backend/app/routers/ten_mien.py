"""API quản lý uy tín tên miền (quản trị viên)."""
from fastapi import APIRouter, Depends
from sqlalchemy.orm import Session

from app.core.db import get_db
from app.core.deps import require_role
from app.models.user import User
from app.schemas.nang_cao import DomainCreate, DomainOut, DomainUpdate
from app.services import uy_tin_ten_mien

router = APIRouter(prefix="/api/admin/domains", tags=["Quản trị - Uy tín tên miền"])
quyen = require_role("ADMIN")


@router.get("")
def danh_sach(db: Session = Depends(get_db), _u: User = Depends(quyen)):
    return {"items": [DomainOut.model_validate(d) for d in uy_tin_ten_mien.liet_ke(db)]}


@router.post("", response_model=DomainOut, status_code=201)
def tao(body: DomainCreate, db: Session = Depends(get_db), u: User = Depends(quyen)):
    return uy_tin_ten_mien.tao(db, body.domain, body.rating, body.note, u.user_id)


@router.patch("/{domain_id}", response_model=DomainOut)
def cap_nhat(domain_id: int, body: DomainUpdate, db: Session = Depends(get_db), u: User = Depends(quyen)):
    return uy_tin_ten_mien.cap_nhat(db, domain_id, body.rating, body.note, u.user_id)


@router.delete("/{domain_id}", status_code=204)
def xoa(domain_id: int, db: Session = Depends(get_db), u: User = Depends(quyen)):
    uy_tin_ten_mien.xoa(db, domain_id, u.user_id)

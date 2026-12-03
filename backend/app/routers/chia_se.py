"""API chia sẻ kết quả kiểm tra bằng liên kết chỉ đọc."""
from fastapi import APIRouter, Depends
from sqlalchemy.orm import Session

from app.core.db import get_db
from app.core.deps import get_current_user
from app.core.gioi_han import tao_gioi_han
from app.models.user import User
from app.schemas.nang_cao import ShareCreate, ShareOut
from app.services import chia_se_service

router = APIRouter(tags=["Chia sẻ kết quả"])
gioi_han_xem = tao_gioi_han("xem_chia_se", 60)
gioi_han_tao = tao_gioi_han("tao_chia_se", 30)


@router.post("/api/result/{history_id}/share", response_model=ShareOut, status_code=201,
             dependencies=[Depends(gioi_han_tao)])
def tao_chia_se(history_id: int, body: ShareCreate, db: Session = Depends(get_db),
                user: User = Depends(get_current_user)):
    c = chia_se_service.tao(db, user.user_id, history_id, body.hide_text)
    return ShareOut(token=c.token, hide_text=c.hide_text, url_path=f"/chia-se/{c.token}")


@router.get("/api/share/{token}", dependencies=[Depends(gioi_han_xem)])
def xem_chia_se(token: str, db: Session = Depends(get_db)):
    return chia_se_service.xem_cong_khai(db, token)


@router.delete("/api/share/{token}", status_code=204)
def thu_hoi_chia_se(token: str, db: Session = Depends(get_db), user: User = Depends(get_current_user)):
    chia_se_service.thu_hoi(db, user.user_id, token)

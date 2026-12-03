"""Thông tin công khai, không cần đăng nhập: chỉ số bài trong kho đối chiếu (không lộ tên nguồn hay nội dung bài)."""
from fastapi import APIRouter

from app.services import kho_nguon_ngoai

router = APIRouter(prefix="/api/public", tags=["Công khai"])


@router.get("/kho")
def so_bai_trong_kho():
    t = kho_nguon_ngoai.thong_ke()
    return {"articles": t["total"]["CHINH_THONG"], "fact_checks": t["total"]["KIEM_CHUNG"]}

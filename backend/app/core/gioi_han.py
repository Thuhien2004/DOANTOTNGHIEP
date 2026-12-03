"""Giới hạn số yêu cầu theo IP trong một phút (mục 5.2.4), tính riêng cho từng nhóm chức năng."""
import threading
import time
from collections import defaultdict, deque
from collections.abc import Callable

from fastapi import HTTPException, Request, status

GIOI_HAN = 10
CUA_SO_GIAY = 60
CHU_KY_DON_GIAY = 60  # cứ chừng này giây thì xóa các IP không còn yêu cầu nào trong cửa sổ, tránh phình bộ nhớ
_lich_su: dict[tuple[str, str], deque] = defaultdict(deque)
_khoa = threading.Lock()
_lan_don_cuoi = 0.0


def _don_dep(now: float) -> None:
    """Gọi khi đang giữ khóa."""
    global _lan_don_cuoi
    if now - _lan_don_cuoi < CHU_KY_DON_GIAY:
        return
    _lan_don_cuoi = now
    for khoa in [k for k, dq in _lich_su.items() if not dq or now - dq[-1] > CUA_SO_GIAY]:
        del _lich_su[khoa]


def _kiem_tra(request: Request, nhom: str, toi_da: int) -> None:
    ip = request.client.host if request.client else "unknown"
    now = time.monotonic()
    with _khoa:
        _don_dep(now)
        dq = _lich_su[(nhom, ip)]
        while dq and now - dq[0] > CUA_SO_GIAY:
            dq.popleft()
        if len(dq) >= toi_da:
            raise HTTPException(
                status.HTTP_429_TOO_MANY_REQUESTS,
                "Bạn gửi quá nhiều yêu cầu. Vui lòng thử lại sau ít phút.",
                headers={"Retry-After": str(CUA_SO_GIAY)},
            )
        dq.append(now)


def gioi_han_yeu_cau(request: Request) -> None:
    """Kiểm tra văn bản: 10 yêu cầu mỗi phút."""
    _kiem_tra(request, "kiem_tra", GIOI_HAN)


def tao_gioi_han(nhom: str, toi_da: int) -> Callable[[Request], None]:
    """Tạo dependency giới hạn riêng cho một nhóm chức năng (đăng nhập, lấy bài từ link...)."""
    def kiem_tra(request: Request) -> None:
        _kiem_tra(request, nhom, toi_da)

    return kiem_tra


def dat_lai() -> None:
    """Xóa bộ đếm, dùng trong kiểm thử."""
    with _khoa:
        _lich_su.clear()

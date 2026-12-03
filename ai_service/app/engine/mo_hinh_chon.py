"""Nhớ mô hình tin giả đang được chọn qua trang quản trị (triển khai hoặc hoàn tác), để Dịch vụ AI khởi động lại vẫn dùng đúng bản đó.

Lưu ở data/cau_hinh_mo_hinh.json: {"fake_model": "<tên thư mục trong models>"}. Chưa có tệp thì dùng FAKE_MODEL_NAME trong .env như trước."""
import json
import re
from pathlib import Path

TEP = Path(__file__).resolve().parents[3] / "data" / "cau_hinh_mo_hinh.json"
TEN_HOP_LE = re.compile(r"^[A-Za-z0-9_\-]+$")


def doc(tep: Path = TEP) -> str | None:
    try:
        ten = json.loads(tep.read_text(encoding="utf-8")).get("fake_model")
    except (OSError, ValueError):
        return None
    return ten if isinstance(ten, str) and TEN_HOP_LE.match(ten) else None


def luu(ten: str, tep: Path = TEP) -> None:
    if not TEN_HOP_LE.match(ten):
        raise ValueError("Tên mô hình không hợp lệ")
    tep.parent.mkdir(parents=True, exist_ok=True)
    tep.write_text(json.dumps({"fake_model": ten}), encoding="utf-8")

"""Chọn khuyến nghị từ bộ mẫu theo loại nội dung và mức rủi ro (mục 3.7, 5.4.3)."""
import json
from functools import lru_cache
from pathlib import Path

DUONG_DAN = Path(__file__).resolve().parents[1] / "resources" / "mau_tu_van.json"


@lru_cache(maxsize=1)
def _bo_mau() -> dict[str, str]:
    du_lieu = json.loads(DUONG_DAN.read_text(encoding="utf-8"))
    return {m["ma"]: m["noi_dung"] for m in du_lieu["mau"]}


def chon_ma(content_type: str, risk_level: str | None, result_status: str) -> list[str]:
    if result_status == "UNASSESSED":
        return ["TV07"]
    if content_type == "NONE":
        ma = ["TV05"]
    else:
        cao = risk_level == "HIGH"
        ma = []
        if content_type in ("FAKE_NEWS", "BOTH"):
            ma.append("TV02" if cao else "TV01")
        if content_type in ("TOXIC", "BOTH"):
            ma.append("TV04" if cao else "TV03")
    if result_status == "INCOMPLETE":
        ma.append("TV06")
    return ma


def khuyen_nghi(content_type: str, risk_level: str | None, result_status: str,
                ly_do_chua_du: str | None = None) -> list[str]:
    mau = _bo_mau()
    ket_qua = []
    for ma in chon_ma(content_type, risk_level, result_status):
        noi_dung = mau[ma]
        if ma == "TV06":
            noi_dung = noi_dung.replace("{phan_thieu}", ly_do_chua_du or "một phần kết quả")
        ket_qua.append(noi_dung)
    return ket_qua

"""Phát hiện tin đã được kiểm tra trước đó bằng độ giống nhau của các cụm 3 từ (Jaccard).

Chỉ trả số liệu tổng hợp, không trả nội dung hay danh tính của lượt kiểm tra khác (bảo vệ riêng tư).
Chưa dùng embedding: cách này bắt được tin chép lại gần nguyên văn, chưa bắt được tin diễn đạt lại.
"""
import re
from collections import Counter

from sqlalchemy.orm import Session

from app.models.check_history import CheckHistory

NGUONG_GIONG = 0.6
SO_LUOT_XET = 500
KICH_THUOC_CUM = 3
TU = re.compile(r"\w+")


def cum_tu(van_ban: str) -> frozenset[int]:
    tu = TU.findall(van_ban.lower())
    if len(tu) < KICH_THUOC_CUM:
        return frozenset({hash(" ".join(tu))}) if tu else frozenset()
    return frozenset(hash(" ".join(tu[i:i + KICH_THUOC_CUM])) for i in range(len(tu) - KICH_THUOC_CUM + 1))


def jaccard(a: frozenset, b: frozenset) -> float:
    if not a or not b:
        return 0.0
    return len(a & b) / len(a | b)


def tim(db: Session, van_ban: str, nguong: float = NGUONG_GIONG) -> dict | None:
    """Trả {count, by_risk, most_common_risk} của các lượt kiểm tra gần đây giống văn bản này, hoặc None nếu không có."""
    goc = cum_tu(van_ban)
    if not goc:
        return None
    cac_luot = (db.query(CheckHistory.input_text, CheckHistory.risk_level)
                .order_by(CheckHistory.history_id.desc()).limit(SO_LUOT_XET).all())
    dem = Counter()
    for noi_dung, muc in cac_luot:
        if 0.5 <= len(noi_dung) / max(1, len(van_ban)) <= 2 and jaccard(goc, cum_tu(noi_dung)) >= nguong:
            dem[muc or "CHUA_DANH_GIA"] += 1
    if not dem:
        return None
    return {"count": sum(dem.values()), "by_risk": dict(dem), "most_common_risk": dem.most_common(1)[0][0]}

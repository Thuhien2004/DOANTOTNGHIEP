"""Luật mẫu: giữ trong bộ nhớ và khớp văn bản (mục 3.6, 5.4.2, 5.4.4).
Chuẩn hóa NFC, không phân biệt hoa thường, không bỏ dấu.
PHRASE: cụm từ khớp trọn từ. PATTERN: '...' hoặc '…' là chỗ trống, khớp 1 đến 5 từ bất kỳ (tối đa 3 chỗ trống)."""
import re
import threading
import unicodedata
from dataclasses import dataclass

from app.engine.rui_ro import DOC_HAI, TIN_GIA

TU_TOI_DA_CHO_TRONG = 5  # giá trị tạm, chưa được đo
CHO_TRONG_TOI_DA = 3
SPAN_TOI_DA_MOI_LUAT = 5
LOAI_VI = {"FAKE_NEWS": TIN_GIA, "TOXIC": DOC_HAI}
MUC_VI = {"MEDIUM": "Trung bình", "HIGH": "Cao"}
_DAU_CHO_TRONG = "\x00"
_CHO_TRONG_RE = r"\S+(?:\s+\S+){0,%d}" % (TU_TOI_DA_CHO_TRONG - 1)


@dataclass(frozen=True)
class LuatDaBien:
    ma: str
    loai: str
    muc_toi_thieu: str
    noi_dung: str
    mau: re.Pattern


def _bien_dich(kieu: str, noi_dung: str) -> re.Pattern:
    chuan = unicodedata.normalize("NFC", noi_dung).strip()
    if kieu == "PATTERN":
        chuan = re.sub(r"\s*(?:\.\.\.|…)\s*", f" {_DAU_CHO_TRONG} ", chuan)
    to = chuan.split()
    if not [t for t in to if t != _DAU_CHO_TRONG]:
        raise ValueError("luật không có từ nào")
    if to.count(_DAU_CHO_TRONG) > CHO_TRONG_TOI_DA:
        raise ValueError("quá nhiều chỗ trống")
    phan = [_CHO_TRONG_RE if t == _DAU_CHO_TRONG else re.escape(t) for t in to]
    return re.compile(r"(?<!\w)" + r"\s+".join(phan) + r"(?!\w)", re.IGNORECASE)


class KhoLuat:
    def __init__(self) -> None:
        self._khoa = threading.Lock()
        self._luat: list[LuatDaBien] | None = None  # None = chưa nạp

    @property
    def da_nap(self) -> bool:
        return self._luat is not None

    def nap(self, danh_sach: list[dict]) -> dict:
        """Thay toàn bộ danh sách luật. Luật không hợp lệ bị bỏ qua và được báo lại."""
        moi, bo_qua = [], []
        for r in danh_sach:
            try:
                moi.append(LuatDaBien(
                    ma=r["code"],
                    loai=LOAI_VI[r["violation_type"]],
                    muc_toi_thieu=MUC_VI[r["min_risk"]],
                    noi_dung=r["content"],
                    mau=_bien_dich(r["match_type"], r["content"]),
                ))
            except (KeyError, ValueError, re.error):
                bo_qua.append(str(r.get("code", "?")))
        with self._khoa:
            self._luat = moi
        return {"loaded": len(moi), "skipped": bo_qua}

    def khop(self, van_ban: str) -> list[dict]:
        """Các luật khớp, kèm khoảng ký tự khớp trong văn bản gốc (rỗng nếu văn bản chưa ở dạng NFC)."""
        with self._khoa:
            luat = list(self._luat or [])
        chuan = unicodedata.normalize("NFC", van_ban)
        giu_vi_tri = chuan == van_ban
        ket_qua = []
        for l in luat:
            dong = list(l.mau.finditer(chuan))
            if not dong:
                continue
            ket_qua.append({
                "ma": l.ma, "loai": l.loai, "muc_toi_thieu": l.muc_toi_thieu, "noi_dung": l.noi_dung,
                "spans": ([{"start": m.start(), "end": m.end()} for m in dong[:SPAN_TOI_DA_MOI_LUAT]]
                          if giu_vi_tri else []),
            })
        return ket_qua

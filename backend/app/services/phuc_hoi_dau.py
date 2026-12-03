"""Khôi phục dấu tiếng Việt và chuẩn hóa teen-code trước khi phân tích.

Từ điển (từ không dấu -> các dạng có dấu kèm tần suất) và bigram được dựng từ ViFactCheck bằng
scripts/xay_tu_dien_dau.py. Chọn dạng có dấu bằng Viterbi trên bigram; từ lạ giữ nguyên.
Việc khôi phục giữ nguyên độ dài từng từ nên vị trí các đoạn nghi vấn không bị lệch.
"""
import json
import math
import re
import unicodedata
from functools import lru_cache
from pathlib import Path

DUONG_DAN_MAC_DINH = Path(__file__).resolve().parents[1] / "resources" / "phuc_hoi_dau.json"
TU = re.compile(r"[^\W\d_]+")
NGAT_CAU = re.compile(r"[.!?\n]")
LAMBDA = 5.0
# Teen-code phổ biến, không nhập nhằng; chỉ thay khi đứng riêng thành một từ
TEEN_CODE = {"ko": "không", "hok": "không", "dc": "được", "đc": "được", "vs": "với", "ntn": "như thế nào",
             "ng": "người", "mk": "mình", "mn": "mọi người", "vn": "Việt Nam", "tg": "thời gian"}


def bo_dau(s: str) -> str:
    s = unicodedata.normalize("NFD", s.replace("đ", "d").replace("Đ", "D"))
    return unicodedata.normalize("NFC", "".join(c for c in s if not unicodedata.combining(c)))


class TuDien:
    def __init__(self, du_lieu: dict) -> None:
        self.dang: dict[str, dict[str, int]] = du_lieu["forms"]
        self.bi: dict[str, int] = du_lieu["bi"]
        self.tong: int = max(1, du_lieu["total"])
        self.dem = {f: c for ds in self.dang.values() for f, c in ds.items()}

    def _diem(self, truoc: str | None, c: str) -> float:
        p_c = self.dem.get(c, 0) / self.tong
        if truoc is None or truoc not in self.dem:
            return math.log(p_c + 1e-12)
        return math.log((self.bi.get(f"{truoc} {c}", 0) + LAMBDA * p_c + 1e-12) / (self.dem[truoc] + LAMBDA))

    def khoi_phuc_cau(self, tu_khong_dau: list[str]) -> tuple[list[str], int]:
        """Trả (các từ đã khôi phục, số từ có trong từ điển). Viterbi theo bigram."""
        ung_vien = []
        for t in tu_khong_dau:
            cs = [c for c in self.dang.get(t, {}) if len(c) == len(t)]
            ung_vien.append(cs or [t])
        diem: list[dict[str, tuple[float, str | None]]] = []
        for i, cs in enumerate(ung_vien):
            dong = {}
            for c in cs:
                if i == 0:
                    dong[c] = (self._diem(None, c), None)
                else:
                    dong[c] = max(((d + self._diem(p, c), p) for p, (d, _) in diem[i - 1].items()),
                                  key=lambda x: x[0])
            diem.append(dong)
        if not diem:
            return [], 0
        cuoi = max(diem[-1], key=lambda c: diem[-1][c][0])
        ra = [cuoi]
        for i in range(len(diem) - 1, 0, -1):
            ra.append(diem[i][ra[-1]][1])
        ra.reverse()
        return ra, sum(t in self.dang for t in tu_khong_dau)


def _giu_hoa_thuong(goc: str, moi: str) -> str:
    if goc.isupper() and len(goc) > 1:
        return moi.upper()
    if goc[:1].isupper():
        return moi[:1].upper() + moi[1:]
    return moi


@lru_cache
def nap(duong_dan: str = str(DUONG_DAN_MAC_DINH)) -> TuDien | None:
    tep = Path(duong_dan)
    if not tep.exists():
        return None
    return TuDien(json.loads(tep.read_text(encoding="utf-8")))


def mo_rong_teen_code(van_ban: str) -> str:
    def thay(m: re.Match) -> str:
        t = m.group(0)
        return _giu_hoa_thuong(t, TEEN_CODE[t.lower()]) if t.lower() in TEEN_CODE else t

    return TU.sub(thay, van_ban)


def khoi_phuc(van_ban: str, tu_dien: TuDien | None = None) -> tuple[str, float]:
    """Trả (văn bản đã khôi phục dấu, tỷ lệ từ có trong từ điển). Giữ nguyên dấu câu, xuống dòng và chữ hoa."""
    tu_dien = tu_dien or nap()
    if tu_dien is None:
        return van_ban, 0.0
    van_ban = unicodedata.normalize("NFC", van_ban)
    cac_tu = list(TU.finditer(van_ban))
    if not cac_tu:
        return van_ban, 0.0
    ra = list(van_ban)
    dem = [0, 0]  # [từ có trong từ điển, tổng số từ]

    def xu_ly(nhom: list[re.Match]) -> None:
        if not nhom:
            return
        khoi, so = tu_dien.khoi_phuc_cau([bo_dau(m.group(0)).lower() for m in nhom])
        dem[0] += so
        dem[1] += len(nhom)
        for m, moi in zip(nhom, khoi, strict=True):
            moi = _giu_hoa_thuong(m.group(0), moi)
            if len(moi) == m.end() - m.start():
                ra[m.start():m.end()] = list(moi)

    nhom: list[re.Match] = []
    truoc = 0
    for m in cac_tu:  # tách theo câu để Viterbi không nối qua dấu chấm hay xuống dòng
        if NGAT_CAU.search(van_ban[truoc:m.start()]):
            xu_ly(nhom)
            nhom = []
        nhom.append(m)
        truoc = m.end()
    xu_ly(nhom)
    return "".join(ra), dem[0] / max(1, dem[1])

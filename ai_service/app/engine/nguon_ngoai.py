"""Nguồn đối chiếu ngoài: bài đã thu thập sẵn (backend/scripts/thu_thap_nguon_ngoai.py) vào tệp JSONL.

- CHINH_THONG (báo chính thống, cổng Chính phủ): thành chỉ mục BM25 gộp chung với ViFactCheck, đi qua NLI.
- KIEM_CHUNG (trang xử lý tin giả, mục kiểm chứng của báo): chỉ hiển thị thêm cho người dùng, không qua NLI vì
  bài kiểm chứng thường nhắc lại chính nội dung tin giả để bác bỏ, NLI có thể coi nhầm là "phù hợp"."""
import json
import logging
import re
from pathlib import Path

import numpy as np

from app.engine.bang_chung import ChiMucBM25Chung, _cua_so, _tach_tu, co_the_doi_chieu, tach_don_vi

log = logging.getLogger(__name__)

TY_LE_UU_TIEN = 0.7  # đoạn của nguồn ưu tiên phải đạt ít nhất 70% điểm thô của đoạn tốt nhất trong kho
NGUONG_KIEM_CHUNG = 0.5 # điểm BM25 chuẩn hóa tối thiểu để coi một bài kiểm chứng là liên quan
SO_KIEM_CHUNG_TOI_DA = 3
DO_DAI_TRICH_DAN = 300


def doc_kho(duong_dan: Path) -> list[dict]:
    """Đọc tệp JSONL; dòng hỏng hoặc thiếu trường bị bỏ qua. Tệp không tồn tại thì trả danh sách rỗng."""
    if not duong_dan.exists():
        return []
    bai = []
    for dong in duong_dan.read_text(encoding="utf-8").splitlines():
        try:
            b = json.loads(dong)
            if b["url"] and b["text"] and b["loai"] in ("CHINH_THONG", "KIEM_CHUNG"):
                bai.append(b)
        except (ValueError, KeyError, TypeError):
            continue
    return bai


def _gop_tieu_de(tieu_de: str, van_ban: str) -> str:
    """Tiêu đề thường nêu ý chính của bài nên ghép vào đầu (trừ khi văn bản đã bắt đầu bằng chính tiêu đề). Mỗi dòng của
    bài là một ranh giới câu: hàng bảng (lịch tuần) hay mục liệt kê không dính thành một 'câu' khổng lồ."""
    dong = [d.strip() for d in str(van_ban).splitlines() if d.strip()]
    if tieu_de and not (dong and dong[0].startswith(tieu_de)):
        dong.insert(0, tieu_de)
    return re.sub(r"\s+", " ", " ".join(d if d[-1] in ".!?" else d + "." for d in dong))


class ChiMucNgoai(ChiMucBM25Chung):
    def __init__(self, bai: list[dict], ten: str) -> None:
        if not bai:
            raise ValueError("Không có bài nào để dựng chỉ mục")
        self.ten = ten
        self.meta: dict[str, tuple[str, str]] = {b["url"]: (b.get("title", ""), b.get("source_name", "")) for b in bai}
        url, doan = [], []
        for b in bai:
            for d in _cua_so(_gop_tieu_de(b.get("title", ""), b["text"])):
                url.append(b["url"])
                doan.append(d)
        self.url, self.text = np.array(url, dtype=object), np.array(doan, dtype=object)
        self.so_bai, self.so_doan = len(bai), len(doan)
        uu_tien_bai = {b["url"] for b in bai if b.get("uu_tien")}
        self.uu_tien = np.array([u in uu_tien_bai for u in url], dtype=bool)
        self.nguong_uu_tien: float | None = None  # đặt khi nạp (ngưỡng "có bằng chứng" của bộ đối chiếu); None = không ưu tiên
        self._xay_bm25([_tach_tu(d) for d in doan])

    def _chon_top(self, S, toi_da):
        """Nguồn ưu tiên (trang chính thức của trường) thắng khi đủ liên quan: điểm chuẩn hóa đạt ngưỡng bằng chứng và
        không kém xa đoạn tốt nhất của cả kho (TY_LE_UU_TIEN). Ngược lại lấy đoạn điểm cao nhất như thường."""
        top = S.argmax(1)
        if self.nguong_uu_tien is None or not self.uu_tien.any():
            return top
        hang = np.arange(len(S))
        top_u = np.where(self.uu_tien[None, :], S, -1.0).argmax(1)
        dung = (S[hang, top_u] / np.maximum(toi_da, 1e-9) >= self.nguong_uu_tien) & (S[hang, top_u] >= TY_LE_UU_TIEN * S[hang, top])
        return np.where(dung, top_u, top)

    def tim_kiem_chung(self, van_ban: str, nguong: float = NGUONG_KIEM_CHUNG) -> list[dict]:
        """Các bài kiểm chứng liên quan nhất: [{source, snippet}], không trùng địa chỉ, tối đa SO_KIEM_CHUNG_TOI_DA."""
        don_vi = tach_don_vi(van_ban)
        if not don_vi:
            return []
        tot: dict[str, dict] = {}
        for dv, h in zip(don_vi, self.tim(don_vi), strict=True):
            # cùng cổng "có thể kiểm chứng" như đối chiếu bằng chứng: câu quá ngắn hay chỉ trùng từ thông dụng không được gắn với một bài kiểm chứng
            if h["diem"] >= nguong and co_the_doi_chieu(dv, h["doan"]) and (h["url"] not in tot or h["diem"] > tot[h["url"]]["diem"]):
                tot[h["url"]] = h
        ket_qua = []
        for h in sorted(tot.values(), key=lambda x: -x["diem"])[:SO_KIEM_CHUNG_TOI_DA]:
            tieu_de, nguon = self.meta.get(h["url"], ("", ""))
            doan = h["doan"]
            if tieu_de and doan.startswith(tieu_de):  # đoạn đầu bài mở đầu bằng chính tiêu đề đã ghép khi dựng chỉ mục
                doan = doan[len(tieu_de):].lstrip(". ")
            mo_ta = f"[{nguon or 'Bài kiểm chứng'}] {tieu_de}: {doan}"
            ket_qua.append({"source": h["url"], "snippet": mo_ta[:DO_DAI_TRICH_DAN], "diem": h["diem"]})
        return ket_qua


class NguonGop:
    """Truy hồi trên nhiều chỉ mục, mỗi truy vấn lấy đoạn có điểm cao nhất (điểm đều đã chuẩn hóa về [0, 1])."""

    def __init__(self, cac_nguon: list) -> None:
        self.cac_nguon = cac_nguon
        self.ten = " + ".join(n.ten for n in cac_nguon)

    def tim(self, truy_van: list[str]) -> list[dict]:
        ket_qua = [n.tim(truy_van) for n in self.cac_nguon]
        return [max(cac_hit, key=lambda h: h["diem"]) for cac_hit in zip(*ket_qua, strict=True)]


def dung_chi_muc(duong_dan: Path) -> tuple[ChiMucNgoai | None, ChiMucNgoai | None]:
    """(chỉ mục nguồn chính thống, chỉ mục nguồn kiểm chứng); loại nào không có bài thì None."""
    bai = doc_kho(duong_dan)
    ket_qua = []
    for loai, ten in (("CHINH_THONG", "Nguồn chính thống (báo, cổng Chính phủ)"), ("KIEM_CHUNG", "Nguồn kiểm chứng")):
        rieng = [b for b in bai if b["loai"] == loai]
        ket_qua.append(ChiMucNgoai(rieng, ten) if rieng else None)
    return ket_qua[0], ket_qua[1]

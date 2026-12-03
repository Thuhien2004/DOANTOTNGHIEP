"""Mục 4.9.1: tiếp nhận đóng góp đã duyệt và cập nhật tập huấn luyện (bước 2 của Bảng 3.9.1.1).

Luồng một lần cập nhật cho MỘT mô hình (tin giả hoặc nội dung độc hại):
    đóng góp đã chấp nhận, chưa dùng  ->  lọc theo loại và nhãn  ->  ẩn danh hóa và chuẩn hóa
    ->  loại mẫu trùng tập huấn luyện hiện có, trùng tập đóng băng, trùng trong đợt  ->  tập huấn luyện mới.

Chỉ dùng pandas và thư viện chuẩn; không phụ thuộc mô hình học máy.
"""
from __future__ import annotations

import re
import unicodedata
from collections import Counter
from dataclasses import dataclass, field

import pandas as pd

# ---- Nhãn đóng góp (suggested_label) và mô hình dùng nhãn đó ----
TIN_GIA, DOC_HAI = "tin_gia", "doc_hai"
NHAN_DONG_GOP = {
    "FAKE_NEWS": (TIN_GIA, 1), "NOT_FAKE": (TIN_GIA, 0),                       # nhãn nhị phân của mô-đun tin giả
    "NOT_TOXIC": (DOC_HAI, 0), "OFFENSIVE": (DOC_HAI, 1), "HATE": (DOC_HAI, 2),  # nhãn ba lớp của mô-đun độc hại (như ViHSD)
}
LOAI_DUNG_DE_HUAN_LUYEN = ("WRONG_RESULT", "NEW_SAMPLE")   # RULE_PROPOSAL không đi vào huấn luyện (mục 3.8, API 3.11.4)

# ---- Chuẩn hóa như mục 4.2 ----
_AN = re.compile(r"[​-‏﻿\x00-\x08\x0b\x0c\x0e-\x1f]")
_KY_TU_LOI = "�"
_EMAIL = re.compile(r"[\w.+\-]+@[\w\-]+(?:\.[\w\-]+)+")
_SDT = re.compile(r"(?<!\d)(?:\+?84|0)(?:[\s.\-]?\d){8,10}(?!\d)")


def chuan_hoa(van_ban: str, lap_toi_da: int = 3) -> str:
    """NFC, bỏ ký tự ẩn và điều khiển, gộp ký tự lặp tối đa 3, gộp khoảng trắng; giữ chữ hoa và emoji (mục 4.2)."""
    s = unicodedata.normalize("NFC", str(van_ban))
    s = _AN.sub("", s)
    s = re.sub(r"(.)\1{%d,}" % lap_toi_da, lambda m: m.group(1) * lap_toi_da, s, flags=re.DOTALL)
    return re.sub(r"\s+", " ", s).strip()


def an_danh(van_ban: str) -> tuple[str, int]:
    """Loại email và số điện thoại khỏi văn bản (mục 3.13). Họ tên, địa chỉ KHÔNG được xử lý tự động.
    Trả về (văn bản đã loại, số chuỗi bị loại)."""
    s, n1 = _EMAIL.subn(" ", str(van_ban))
    s, n2 = _SDT.subn(" ", s)
    return re.sub(r"\s+", " ", s).strip(), n1 + n2


def khoa_trung(van_ban: str) -> str:
    """Khóa so sánh trùng: văn bản đã chuẩn hóa, không phân biệt hoa thường."""
    return chuan_hoa(van_ban).casefold()


@dataclass
class KetQuaLoc:
    """Kết quả một lần lọc: các mẫu giữ lại và số mẫu bị loại theo từng lý do."""
    giu: pd.DataFrame
    loai: Counter = field(default_factory=Counter)
    so_email_sdt_bi_loai: int = 0


def loc_dong_gop(dong_gop: pd.DataFrame, mo_hinh: str, tap_huan_luyen: pd.DataFrame,
                 tap_dong_bang: pd.DataFrame) -> KetQuaLoc:
    """Chọn các đóng góp dùng được cho `mo_hinh` (TIN_GIA hoặc DOC_HAI).

    dong_gop: cột contribution_id, type, content, suggested_label, status, dataset_version_id (như Bảng 3.10.2.3).
    tap_huan_luyen, tap_dong_bang: cột text (văn bản đã chuẩn hóa).
    Trả về cột contribution_id, text, label; số mẫu bị loại tính theo lý do, mỗi mẫu chỉ tính một lý do (đầu tiên gặp)."""
    kq = KetQuaLoc(giu=pd.DataFrame(columns=["contribution_id", "text", "label"]))
    da_co = set(map(khoa_trung, tap_huan_luyen["text"]))
    dong_bang = set(map(khoa_trung, tap_dong_bang["text"]))
    dong = []
    for r in dong_gop.itertuples(index=False):
        if r.status != "ACCEPTED":
            kq.loai["chưa được chấp nhận"] += 1
        elif pd.notna(r.dataset_version_id):
            kq.loai["đã dùng ở phiên bản trước"] += 1
        elif r.type not in LOAI_DUNG_DE_HUAN_LUYEN:
            kq.loai["không phải mẫu dữ liệu (đề xuất luật)"] += 1
        elif r.suggested_label not in NHAN_DONG_GOP or NHAN_DONG_GOP[r.suggested_label][0] != mo_hinh:
            kq.loai["nhãn thuộc mô hình khác hoặc không hợp lệ"] += 1
        else:
            van_ban, n = an_danh(r.content)
            kq.so_email_sdt_bi_loai += n
            van_ban = chuan_hoa(van_ban)
            khoa = van_ban.casefold()
            if not van_ban or _KY_TU_LOI in van_ban:
                kq.loai["văn bản rỗng hoặc có ký tự lỗi"] += 1
            elif khoa in dong_bang:
                kq.loai["trùng tập đóng băng"] += 1
            elif khoa in da_co:
                kq.loai["trùng tập huấn luyện hiện có"] += 1
            else:
                da_co.add(khoa)                                      # trùng trong cùng đợt: giữ mẫu đầu tiên
                dong.append((r.contribution_id, van_ban, NHAN_DONG_GOP[r.suggested_label][1]))
    kq.giu = pd.DataFrame(dong, columns=["contribution_id", "text", "label"])
    return kq


def gop_tap_huan_luyen(tap_cu: pd.DataFrame, mau_moi: pd.DataFrame) -> pd.DataFrame:
    """Tập huấn luyện mới = tập hiện có + mẫu mới đã lọc (cột text, label)."""
    return pd.concat([tap_cu[["text", "label"]], mau_moi[["text", "label"]]], ignore_index=True)


def lay_mau_replay(tap_cu: pd.DataFrame, so_mau_moi: int, ti_le: float = 1.0, seed: int = 0) -> pd.DataFrame:
    """Mẫu cũ lấy lại (Replay): ngẫu nhiên không hoàn lại, số lượng = ti_le x số mẫu mới, tối đa bằng cả tập cũ."""
    n = min(len(tap_cu), int(round(ti_le * so_mau_moi)))
    return tap_cu[["text", "label"]].sample(n=n, random_state=seed)

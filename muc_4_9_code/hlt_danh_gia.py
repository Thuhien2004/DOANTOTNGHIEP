"""Mục 4.9.2: đo một phiên bản trên tập đóng băng và quyết định chấp nhận (bước 4 của Bảng 3.9.1.1, tiêu chí Bảng 3.9.2.1).

Ba tiêu chí, so với phiên bản đang chạy, cho MỖI mô hình:
    chất lượng chung  : Macro-F1 không giảm quá mức cho phép;
    phát hiện nguy cơ : Recall của lớp nguy cơ không giảm quá mức cho phép;
    hiệu chỉnh        : ECE không tăng quá mức cho phép.
Độ đo và cách chọn ngưỡng giống mục 4.4 (tin giả) và 4.5 (nội dung độc hại); ngưỡng chọn trên tập kiểm định, KHÔNG chọn trên
tập đóng băng. Mức cho phép lấy từ độ lệch chuẩn của ba seed đã báo cáo (hàm muc_cho_phep).
"""
from __future__ import annotations

import numpy as np
from sklearn.metrics import average_precision_score, f1_score

from evalutil import best_thr, metrics            # mục 4.4: nhị phân
from evalutil3 import best_thr_bin, metrics3, p_toxic   # mục 4.5: ba lớp, điểm pT

TIN_GIA, DOC_HAI = "tin_gia", "doc_hai"
CHI_TIEU = ("macro_f1", "recall", "ece")
HUONG = {"macro_f1": +1, "recall": +1, "ece": -1}       # +1: càng cao càng tốt; -1: càng thấp càng tốt


def _lop_1(p) -> np.ndarray:
    p = np.asarray(p)
    return p[:, 1] if p.ndim == 2 else p


def do_mo_hinh(mo_hinh: str, y_kiem_dinh, p_kiem_dinh, y_dong_bang, p_dong_bang) -> dict:
    """Ngưỡng chọn trên tập kiểm định, rồi đo trên tập đóng băng.

    Tin giả: p_* là xác suất lớp 1 (mảng một chiều) hoặc ma trận xác suất hai lớp. Nội dung độc hại: ma trận xác suất ba lớp.
    Trả về dict gồm ngưỡng và ba độ đo trong CHI_TIEU."""
    if mo_hinh == TIN_GIA:
        p_kiem_dinh, p_dong_bang = (_lop_1(p) for p in (p_kiem_dinh, p_dong_bang))
        thr = best_thr(y_kiem_dinh, p_kiem_dinh)
        m = metrics(y_dong_bang, p_dong_bang, thr)
        return {"nguong": thr, "macro_f1": float(m["macro_f1"]), "recall": float(m["recall_1"]), "ece": float(m["ece"])}
    if mo_hinh == DOC_HAI:
        thr = best_thr_bin((np.asarray(y_kiem_dinh) > 0).astype(int), p_toxic(p_kiem_dinh))
        m = metrics3(y_dong_bang, p_dong_bang, thr)
        return {"nguong": thr, "macro_f1": float(m["macro_f1_3"]), "recall": float(m["recall_tox"]), "ece": float(m["ece"])}
    raise ValueError(f"Mô hình không hợp lệ: {mo_hinh}")


def diem_dung_som(mo_hinh: str, y_kiem_dinh, p_kiem_dinh) -> float:
    """Điểm chọn epoch trên tập kiểm định, như 4.4 (tin giả: PR-AUC) và 4.5 (độc hại: Macro-F1 ba lớp)."""
    if mo_hinh == TIN_GIA:
        return float(average_precision_score(y_kiem_dinh, np.asarray(p_kiem_dinh)[:, 1]))
    return float(f1_score(y_kiem_dinh, np.asarray(p_kiem_dinh).argmax(1), average="macro"))


def muc_cho_phep(do_theo_seed: dict[str, list[float]], he_so: float = 2.0) -> dict[str, float]:
    """Mức cho phép của từng tiêu chí = he_so x độ lệch chuẩn (ddof = 1) của tiêu chí đó qua các seed."""
    return {k: float(he_so * np.std(np.asarray(v, dtype=float), ddof=1)) for k, v in do_theo_seed.items()}


def chap_nhan(ung_vien: dict[str, dict], dang_chay: dict[str, dict], cho_phep: dict[str, dict[str, float]]) -> dict:
    """So sánh ứng viên với phiên bản đang chạy trên từng mô hình và từng tiêu chí.

    ung_vien, dang_chay: {mô hình: {macro_f1, recall, ece, ...}}; cho_phep: {mô hình: {tiêu chí: mức cho phép}}.
    Đạt khi MỌI tiêu chí của MỌI mô hình đạt. Trả về {"dat": bool, "chi_tiet": {mô hình: {tiêu chí: {...}}}}."""
    chi_tiet, dat = {}, True
    for mh in ung_vien:
        chi_tiet[mh] = {}
        for k in CHI_TIEU:
            moi, cu, dung_sai = ung_vien[mh][k], dang_chay[mh][k], cho_phep[mh][k]
            chenh = HUONG[k] * (moi - cu)                      # âm là xấu đi
            ok = chenh >= -dung_sai
            chi_tiet[mh][k] = {"ung_vien": moi, "dang_chay": cu, "chenh_lech": moi - cu, "cho_phep": dung_sai, "dat": bool(ok)}
            dat &= ok
    return {"dat": bool(dat), "chi_tiet": chi_tiet}

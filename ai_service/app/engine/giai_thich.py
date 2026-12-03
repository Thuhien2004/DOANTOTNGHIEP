"""Mục 4.8: giải thích "đoạn nghi vấn" bằng LIME mức đơn vị (Ribeiro và cộng sự, 2016), cài đặt trực tiếp để kiểm soát cách che đơn vị.
Đơn vị: âm tiết cách nhau bởi khoảng trắng (nội dung độc hại) hoặc câu (tin giả). Mô hình được gọi như hộp đen qua predict_fn.
LIME: che ngẫu nhiên một số đơn vị, đo điểm của nhánh (pT hoặc pF) trên văn bản còn lại, khớp hồi quy Ridge có trọng số trên mặt nạ nhị phân.
Hệ số dương lớn = đơn vị làm tăng điểm. Mọi đơn vị bị che được BỎ khỏi văn bản (không thay bằng ký hiệu).
"""
import ast
import re

import numpy as np
from sklearn.linear_model import Ridge


def don_vi_am_tiet(van_ban):
    """[(đơn vị, vị trí đầu, vị trí cuối)] theo khoảng trắng."""
    return [(m.group(), m.start(), m.end()) for m in re.finditer(r"\S+", van_ban)]

def don_vi_cau(van_ban):
    """Tách câu theo dấu . ! ? … và xuống dòng; giữ vị trí ký tự."""
    return [(m.group().strip(), m.start(), m.end()) for m in re.finditer(r"[^.!?…\n]+[.!?…]*", van_ban) if m.group().strip()]


def lime_don_vi(units, predict_fn, so_mau=300, seed=0, kernel=25.0):
    """units: danh sách chuỗi. predict_fn(list[str]) -> np.ndarray điểm của nhánh. Trả về (hệ số mỗi đơn vị, điểm gốc)."""
    n = len(units)
    if n == 0: return np.zeros(0), 0.0
    rng = np.random.default_rng(seed)
    Z = np.ones((so_mau, n), dtype=int)
    for i in range(1, so_mau):                                  # dòng 0 = văn bản gốc; còn lại che 1..n-1 đơn vị (n = 1: không che được)
        k = rng.integers(1, max(n, 2)) if n > 1 else 0
        Z[i, rng.choice(n, size=k, replace=False)] = 0
    texts = [" ".join(u for u, keep in zip(units, z) if keep) for z in Z]
    y = np.asarray(predict_fn(texts), dtype=float)
    d = 1.0 - Z.sum(1) / (np.sqrt(Z.sum(1)) * np.sqrt(n) + 1e-12)          # khoảng cách cosine tới vector toàn 1
    w = np.exp(-(100 * d) ** 2 / kernel ** 2)
    mdl = Ridge(alpha=1.0).fit(Z, y, sample_weight=w)
    return mdl.coef_, float(y[0])


def doan_nghi_van(units, coef, k=3):
    """Chỉ số k đơn vị có hệ số dương lớn nhất (sắp theo hệ số giảm dần); có thể ít hơn k nếu không đủ hệ số dương."""
    order = np.argsort(-coef)
    return [int(i) for i in order[:k] if coef[i] > 0]


def nhan_vang_theo_don_vi(spans_chi_so, units_pos, min_phu=0.5):
    """Nhãn vàng của một đơn vị = tỷ lệ ký tự của đơn vị nằm trong chỉ số ViHOS >= min_phu."""
    chi_so = set(ast.literal_eval(spans_chi_so) if isinstance(spans_chi_so, str) else spans_chi_so)
    return np.array([np.mean([c in chi_so for c in range(s, e)]) >= min_phu for _, s, e in units_pos], dtype=bool)


def prf(chon, vang):
    """Precision, Recall, F1 ở mức đơn vị cho một văn bản: chon = tập chỉ số được chọn, vang = mảng bool."""
    tp = sum(bool(vang[i]) for i in chon)
    return tp, len(chon), int(vang.sum())


def do_trung_thuc(units, chon, predict_fn, rng, so_ngau_nhien=5):
    """Xóa (deletion) và chỉ giữ (insertion) k đơn vị được chọn, so với k đơn vị ngẫu nhiên. Trả về điểm gốc, điểm sau xóa/giữ
    và trung bình của các lần ngẫu nhiên. Độ giảm điểm càng lớn khi xóa càng trung thực."""
    n, k = len(units), len(chon)
    if k == 0 or k >= n: return None
    def xoa(idx):  return " ".join(u for i, u in enumerate(units) if i not in set(idx))
    def giu(idx):  return " ".join(u for i, u in enumerate(units) if i in set(idx))
    ngau = [rng.choice(n, size=k, replace=False) for _ in range(so_ngau_nhien)]
    texts = [" ".join(units), xoa(chon), giu(chon)] + [xoa(r) for r in ngau] + [giu(r) for r in ngau]
    p = np.asarray(predict_fn(texts), dtype=float)
    return {"goc": p[0], "xoa_chon": p[1], "giu_chon": p[2],
            "xoa_ngau": float(p[3:3 + so_ngau_nhien].mean()), "giu_ngau": float(p[3 + so_ngau_nhien:].mean())}

"""Mục 4.7: xác định mức rủi ro (mục 3.6) và chọn mẫu tư vấn (mục 3.7). Không dùng mô hình học máy; chỉ nhận điểm và kết quả các nhánh.

Bốn bước (Bảng 3.6.2): (1) Noisy-OR p = 1 - (1 - pF)(1 - pT); (2) chia mức theo hai ngưỡng tau1, tau2;
(3) bằng chứng "mâu thuẫn" nâng một mức (tối đa Cao); (4) mức sàn của luật khớp. Từ bước 3 chỉ nâng, không hạ.
Nhánh bị lỗi hoặc thiếu truyền None; kết quả mang cờ day_du = False, mức Thấp kèm cờ này không phải "an toàn".
"""
import json, os
import numpy as np

MUC = ["Thấp", "Trung bình", "Cao"]
TIN_GIA, DOC_HAI, CA_HAI, KHONG = "tin giả", "nội dung độc hại", "cả hai", "không phát hiện"
PHU_HOP, MAU_THUAN, KHONG_THAY, CHUA_DC = "phù hợp", "mâu thuẫn", "không tìm thấy bằng chứng", "chưa đối chiếu được"
CHUA_DANH_GIA = "chưa thể đánh giá"


# ---------- hiệu chỉnh (Platt) ----------
def _logit(p):
    p = np.clip(np.asarray(p, dtype=float), 1e-6, 1 - 1e-6)
    return np.log(p / (1 - p))

def platt_fit(y, p):
    """Khớp sigmoid(a * logit(p) + b) trên tập kiểm định; trả về (a, b)."""
    from sklearn.linear_model import LogisticRegression
    lr = LogisticRegression(C=1e6, max_iter=1000).fit(_logit(p).reshape(-1, 1), np.asarray(y))
    return float(lr.coef_[0, 0]), float(lr.intercept_[0])

def platt_apply(p, ab):
    a, b = ab
    return 1.0 / (1.0 + np.exp(-(a * _logit(p) + b)))


# ---------- ngưỡng ----------
def chon_nguong(y, p, recall_min=0.90, precision_min=0.50, grid=None):
    """tau1 = ngưỡng lớn nhất còn đạt Recall >= recall_min (không bỏ sót);
    tau2 = ngưỡng nhỏ nhất đạt Precision >= precision_min, không nhỏ hơn tau1. Chọn trên điểm đã hiệu chỉnh của tập kiểm định."""
    y = np.asarray(y).astype(int); p = np.asarray(p)
    grid = np.round(np.arange(0.01, 1.0, 0.01), 2) if grid is None else grid
    rec = np.array([((p >= t) & (y == 1)).sum() / max(y.sum(), 1) for t in grid])
    pre = np.array([((p >= t) & (y == 1)).sum() / max((p >= t).sum(), 1) for t in grid])
    ok1 = np.where(rec >= recall_min)[0]
    tau1 = float(grid[ok1.max()]) if len(ok1) else float(grid[0])
    ok2 = np.where((pre >= precision_min) & (grid >= tau1))[0]
    tau2 = float(grid[ok2.min()]) if len(ok2) else float(grid[-1])
    return tau1, max(tau2, tau1)


# ---------- xác định mức ----------
def _muc_theo_p(p, tau1, tau2):
    return 0 if p < tau1 else (1 if p < tau2 else 2)

def xac_dinh_muc(pF, pT, doi_chieu, luat, tau1, tau2):
    """pF, pT: điểm đã hiệu chỉnh hoặc None (nhánh lỗi). doi_chieu: một trong bốn trạng thái hoặc None (không chạy).
    luat: danh sách {"ma", "loai", "muc_toi_thieu"} (muc_toi_thieu là "Trung bình" hoặc "Cao").
    Trả về dict: muc (hoặc None), loai, trang_thai ("day_du", "chua_day_du", "chua_the_danh_gia"), ma_luat, ly_do_thieu."""
    luat = luat or []
    thieu = []
    if pF is None: thieu.append("nhánh phát hiện tin giả")
    if pT is None: thieu.append("nhánh phát hiện nội dung độc hại")
    if doi_chieu == CHUA_DC: thieu.append("đối chiếu bằng chứng")
    co_diem = [p for p in (pF, pT) if p is not None]
    if not co_diem and not luat:
        return {"muc": None, "loai": None, "trang_thai": "chua_the_danh_gia", "ma_luat": [], "ly_do_thieu": thieu}

    # Bước 1-2: Noisy-OR rồi chia mức; nhánh thiếu bị bỏ qua (không coi là điểm 0 "an toàn": xem cờ trạng thái)
    p = 1.0 - float(np.prod([1.0 - x for x in co_diem])) if co_diem else 0.0
    m = _muc_theo_p(p, tau1, tau2) if co_diem else 0
    # Bước 3: bằng chứng mâu thuẫn nâng một mức (tối đa Cao)
    nang_bang_chung = doi_chieu == MAU_THUAN and m < 2
    if nang_bang_chung: m += 1
    # Bước 4: mức sàn của luật khớp
    san = max([MUC.index(l["muc_toi_thieu"]) for l in luat], default=0)
    m = max(m, san)

    # Loại nội dung: theo nguồn gây ra mức từ Trung bình trở lên
    loai = set()
    if m >= 1:
        if pF is not None and pF >= tau1: loai.add(TIN_GIA)
        if pT is not None and pT >= tau1: loai.add(DOC_HAI)
        if doi_chieu == MAU_THUAN: loai.add(TIN_GIA)
        for l in luat:
            if MUC.index(l["muc_toi_thieu"]) >= 1: loai.add(l["loai"])
        if not loai and co_diem:                       # chỉ vượt tau1 sau khi hợp nhất: gán cho nguồn có điểm cao hơn
            loai.add(TIN_GIA if (pF or 0) >= (pT or 0) else DOC_HAI)
    loai_s = CA_HAI if len(loai) == 2 else (next(iter(loai)) if loai else KHONG)
    return {"muc": MUC[m], "loai": loai_s, "p": p, "trang_thai": "chua_day_du" if thieu else "day_du",
            "ma_luat": [l["ma"] for l in luat], "ly_do_thieu": thieu}


# ---------- tư vấn ----------
def nap_mau(path=None):
    path = path or os.path.join(os.path.dirname(os.path.abspath(__file__)), "mau_tu_van.json")
    with open(path, encoding="utf-8") as f:
        return json.load(f)["mau"]

def tu_van(kq, mau):
    """Chọn mẫu theo cặp (loại, mức); thêm lưu ý khi kết quả chưa đầy đủ (mục 3.7). Trả về danh sách {"ma", "noi_dung"}."""
    if kq["trang_thai"] == "chua_the_danh_gia":
        return [{"ma": m["ma"], "noi_dung": m["noi_dung"]} for m in mau if m["loai"] == CHUA_DANH_GIA]
    loai = [TIN_GIA, DOC_HAI] if kq["loai"] == CA_HAI else [kq["loai"]]
    ra = [{"ma": m["ma"], "noi_dung": m["noi_dung"]} for m in mau if m["loai"] in loai and m["muc"] == kq["muc"]]
    if kq["trang_thai"] == "chua_day_du":
        ghi = next(m for m in mau if m["loai"] == "lưu ý")
        ra.append({"ma": ghi["ma"], "noi_dung": ghi["noi_dung"].format(phan_thieu="; ".join(kq["ly_do_thieu"]))})
    return ra


# ---------- nội dung trả về (Bảng 3.7.1) ----------
CANH_BAO = {"Thấp": "Chưa thấy dấu hiệu đáng kể. Không đồng nghĩa với xác nhận nội dung đúng hoặc an toàn.",
            "Trung bình": "Có dấu hiệu đáng ngờ, cần kiểm chứng thêm.",
            "Cao": "Nhiều khả năng là tin giả hoặc nội dung độc hại, cần thận trọng."}

def dung_phan_hoi(kq, mau, doan_nghi_van=None, bang_chung=None):
    """Ghép cảnh báo, giải thích, tư vấn thành nội dung trả về. doan_nghi_van: danh sách đoạn (do 4.8 tạo); bang_chung: kết quả doi_chieu (4.6)."""
    canh_bao = {"muc": kq["muc"], "loai": kq["loai"], "trang_thai": kq["trang_thai"],
                "y_nghia": CANH_BAO.get(kq["muc"]) if kq["muc"] else "Chưa thể đánh giá."}
    giai_thich = {"doan_nghi_van": doan_nghi_van or [], "ma_luat": kq.get("ma_luat", []),
                  "bang_chung": None if bang_chung is None else {"trang_thai": bang_chung.get("trang_thai"),
                                                                 "bang_chung": bang_chung.get("bang_chung", [])}}
    return {"canh_bao": canh_bao, "giai_thich": giai_thich, "tu_van": tu_van(kq, mau)}

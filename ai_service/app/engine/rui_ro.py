"""Xác định mức rủi ro (mục 3.6, 4.7). Sao chép có chọn lọc từ code\\rui_ro.py: Noisy-OR, chia mức, nâng và sàn.
Khác bản gốc ở một điểm: chỉ các nhánh đã đạt tau1 mới góp vào Noisy-OR dùng để chia mức (xem _p_quyet_dinh)."""
import numpy as np

MUC = ["Thấp", "Trung bình", "Cao"]
TIN_GIA, DOC_HAI, CA_HAI, KHONG = "tin giả", "nội dung độc hại", "cả hai", "không phát hiện"
MAU_THUAN, CHUA_DC = "mâu thuẫn", "chưa đối chiếu được"


def _muc_theo_p(p, tau1, tau2):
    return 0 if p < tau1 else (1 if p < tau2 else 2)


def _p_quyet_dinh(diem, tau1):
    """Noisy-OR chỉ trên các nhánh đã tự đạt tau1. tau1 được chọn và đo ở mục 4.7 khi coi điểm của mô-đun kia bằng 0, nên
    mỗi nhánh chỉ "có tín hiệu" khi đạt tau1. Nếu cộng cả điểm dưới tau1 thì hai mức nền nhỏ (khoảng 0,03 đến 0,05 mỗi nhánh)
    cộng lại cũng vượt tau1 và văn bản trung tính bị gắn mức Trung bình. Các nhánh đã đạt tau1 vẫn được gộp như cũ."""
    return 1.0 - float(np.prod([1.0 - x for x in diem if x >= tau1]))


def xac_dinh_muc(pF, pT, doi_chieu, luat, tau1, tau2):
    """pF, pT: điểm đã hiệu chỉnh hoặc None (nhánh lỗi). luat: danh sách {"ma", "loai", "muc_toi_thieu"}."""
    luat = luat or []
    thieu = []
    if pF is None:
        thieu.append("nhánh phát hiện tin giả")
    if pT is None:
        thieu.append("nhánh phát hiện nội dung độc hại")
    if doi_chieu == CHUA_DC:
        thieu.append("đối chiếu bằng chứng")
    co_diem = [p for p in (pF, pT) if p is not None]
    if not co_diem and not luat:
        return {"muc": None, "loai": None, "trang_thai": "chua_the_danh_gia", "ma_luat": [], "ly_do_thieu": thieu}

    p = 1.0 - float(np.prod([1.0 - x for x in co_diem])) if co_diem else 0.0  # điểm gộp đầy đủ, để báo cáo và theo dõi lệch dữ liệu
    m = _muc_theo_p(_p_quyet_dinh(co_diem, tau1), tau1, tau2) if co_diem else 0
    if doi_chieu == MAU_THUAN and m < 2:
        m += 1
    san = max([MUC.index(l["muc_toi_thieu"]) for l in luat], default=0)
    m = max(m, san)

    loai = set()
    if m >= 1:
        if pF is not None and pF >= tau1:
            loai.add(TIN_GIA)
        if pT is not None and pT >= tau1:
            loai.add(DOC_HAI)
        if doi_chieu == MAU_THUAN:
            loai.add(TIN_GIA)
        for l in luat:
            if MUC.index(l["muc_toi_thieu"]) >= 1:
                loai.add(l["loai"])
        if not loai and co_diem:
            loai.add(TIN_GIA if (pF or 0) >= (pT or 0) else DOC_HAI)
    loai_s = CA_HAI if len(loai) == 2 else (next(iter(loai)) if loai else KHONG)
    return {
        "muc": MUC[m],
        "loai": loai_s,
        "p": p,
        "trang_thai": "chua_day_du" if thieu else "day_du",
        "ma_luat": [l["ma"] for l in luat],
        "ly_do_thieu": thieu,
    }

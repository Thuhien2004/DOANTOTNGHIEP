"""Kiểm thử logic mục 4.7 bằng các tình huống dựng tay (ngưỡng thử: tau1 = 0,30; tau2 = 0,70). Mỗi dòng: tên, đầu vào, đầu ra mong đợi."""
import rui_ro as R
T1, T2 = 0.30, 0.70
MAU = R.nap_mau()
L_TB = {"ma": "L1", "loai": R.DOC_HAI, "muc_toi_thieu": "Trung bình"}
L_CAO = {"ma": "L2", "loai": R.TIN_GIA, "muc_toi_thieu": "Cao"}

# (tên, pF, pT, đối chiếu, luật, mức, loại, trạng thái, mã mẫu tư vấn)
CASES = [
 ("Hai điểm thấp",                          0.05, 0.05, None,       [],          "Thấp",       R.KHONG,    "day_du", ["TV05"]),
 ("Tin giả mức Trung bình",                 0.50, 0.05, None,       [],          "Trung bình", R.TIN_GIA,  "day_du", ["TV01"]),
 ("Tin giả mức Cao",                        0.90, 0.05, None,       [],          "Cao",        R.TIN_GIA,  "day_du", ["TV02"]),
 ("Độc hại mức Trung bình",                 0.05, 0.50, None,       [],          "Trung bình", R.DOC_HAI,  "day_du", ["TV03"]),
 ("Độc hại mức Cao",                        0.05, 0.90, None,       [],          "Cao",        R.DOC_HAI,  "day_du", ["TV04"]),
 ("Cả hai loại, mức Trung bình",            0.40, 0.40, None,       [],          "Trung bình", R.CA_HAI,   "day_du", ["TV01", "TV03"]),
 ("Noisy-OR đẩy mức: 0,25 và 0,25 -> 0,4375", 0.25, 0.25, None,     [],          "Trung bình", R.TIN_GIA,  "day_du", ["TV01"]),
 ("Mâu thuẫn nâng Thấp lên Trung bình",     0.05, 0.05, R.MAU_THUAN, [],         "Trung bình", R.TIN_GIA,  "day_du", ["TV01"]),
 ("Mâu thuẫn nâng Trung bình lên Cao",      0.50, 0.05, R.MAU_THUAN, [],         "Cao",        R.TIN_GIA,  "day_du", ["TV02"]),
 ("Mâu thuẫn không vượt Cao",               0.90, 0.05, R.MAU_THUAN, [],         "Cao",        R.TIN_GIA,  "day_du", ["TV02"]),
 ("Phù hợp không hạ mức",                   0.50, 0.05, R.PHU_HOP,  [],          "Trung bình", R.TIN_GIA,  "day_du", ["TV01"]),
 ("Không tìm thấy bằng chứng giữ nguyên",   0.50, 0.05, R.KHONG_THAY, [],        "Trung bình", R.TIN_GIA,  "day_du", ["TV01"]),
 ("Luật khớp, mô hình không phát hiện",     0.05, 0.05, None,       [L_TB],      "Trung bình", R.DOC_HAI,  "day_du", ["TV03"]),
 ("Luật khớp, mô hình cao hơn luật",        0.05, 0.90, None,       [L_TB],      "Cao",        R.DOC_HAI,  "day_du", ["TV04"]),
 ("Luật Cao nâng mức Trung bình",           0.50, 0.05, None,       [L_CAO],     "Cao",        R.TIN_GIA,  "day_du", ["TV02"]),
 ("Hai luật khớp, lấy mức tối thiểu cao nhất", 0.05, 0.05, None,    [L_TB, L_CAO], "Cao",      R.CA_HAI,   "day_du", ["TV02", "TV04"]),
 ("Nhánh độc hại lỗi, tin giả thấp",        0.05, None, None,       [],          "Thấp",       R.KHONG,    "chua_day_du", ["TV05", "TV06"]),
 ("Nhánh tin giả lỗi, độc hại cao",         None, 0.90, None,       [],          "Cao",        R.DOC_HAI,  "chua_day_du", ["TV04", "TV06"]),
 ("Nguồn đối chiếu không phản hồi",         0.50, 0.05, R.CHUA_DC,  [],          "Trung bình", R.TIN_GIA,  "chua_day_du", ["TV01", "TV06"]),
 ("Mọi nhánh không có kết quả",             None, None, None,       [],          None,         None,       "chua_the_danh_gia", ["TV07"]),
 ("Nhánh lỗi nhưng luật khớp vẫn nâng mức", None, None, None,       [L_TB],      "Trung bình", R.DOC_HAI,  "chua_day_du", ["TV03", "TV06"]),
]

def chay():
    dat = 0
    for ten, pF, pT, dc, luat, muc, loai, tt, tv in CASES:
        kq = R.xac_dinh_muc(pF, pT, dc, luat, T1, T2)
        ma = [x["ma"] for x in R.tu_van(kq, MAU)]
        ok = (kq["muc"], kq["loai"], kq["trang_thai"], ma) == (muc, loai, tt, tv)
        dat += ok
        print(("ĐẠT   " if ok else "SAI   ") + ten + ("" if ok else f" -> {kq['muc']}, {kq['loai']}, {kq['trang_thai']}, {ma}"))
    print(f"\nTổng: {dat}/{len(CASES)} tình huống đạt")
    return dat == len(CASES)

if __name__ == "__main__":
    raise SystemExit(0 if chay() else 1)

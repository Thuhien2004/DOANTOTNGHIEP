"""Kiểm thử cổng chấp nhận bằng số dựng tay và dữ liệu giả có đáp án biết trước."""
import numpy as np
import hlt_danh_gia as G

kq = []
def thu(ten, ok): kq.append((ten, bool(ok)))
CP = {"tin_gia": {"macro_f1": 0.02, "recall": 0.05, "ece": 0.02}, "doc_hai": {"macro_f1": 0.01, "recall": 0.05, "ece": 0.02}}
CHAY = {"tin_gia": {"macro_f1": 0.77, "recall": 0.50, "ece": 0.05}, "doc_hai": {"macro_f1": 0.67, "recall": 0.70, "ece": 0.08}}
def bien(**sua):
    ung = {m: dict(v) for m, v in CHAY.items()}
    for khoa, v in sua.items():
        mh, k = khoa.split("__"); ung[mh][k] = v
    return G.chap_nhan(ung, CHAY, CP)

thu("Giữ nguyên: đạt", bien()["dat"])
thu("Cải thiện: đạt", bien(tin_gia__macro_f1=0.80, doc_hai__ece=0.05)["dat"])
thu("Macro-F1 giảm đúng mức cho phép: đạt (biên)", bien(tin_gia__macro_f1=0.77 - 0.02 + 1e-9)["dat"])
thu("Macro-F1 giảm quá mức: không đạt", not bien(tin_gia__macro_f1=0.74)["dat"])
thu("Recall giảm quá mức: không đạt", not bien(doc_hai__recall=0.60)["dat"])
thu("ECE tăng quá mức: không đạt", not bien(doc_hai__ece=0.11)["dat"])
thu("ECE tăng trong mức cho phép: đạt", bien(doc_hai__ece=0.09)["dat"])
r = bien(tin_gia__recall=0.30)
thu("Một tiêu chí hỏng làm cả phiên bản hỏng và chi tiết chỉ ra đúng tiêu chí",
    (not r["dat"]) and (not r["chi_tiet"]["tin_gia"]["recall"]["dat"]) and r["chi_tiet"]["tin_gia"]["macro_f1"]["dat"] and r["chi_tiet"]["doc_hai"]["ece"]["dat"])
thu("Hỏng ở mô hình kia cũng làm hỏng phiên bản", not bien(doc_hai__macro_f1=0.60)["dat"])
cp = G.muc_cho_phep({"macro_f1": [0.777, 0.763, 0.768], "ece": [0.064, 0.048, 0.054]}, he_so=2.0)
sd = lambda v: float(np.std(v, ddof=1))
thu("Mức cho phép = 2 x SD (ddof = 1)", abs(cp["macro_f1"] - 2 * sd([0.777, 0.763, 0.768])) < 1e-12 and abs(cp["ece"] - 2 * sd([0.064, 0.048, 0.054])) < 1e-12)

# Đo mô hình trên dữ liệu giả: dự đoán hoàn hảo cho Macro-F1 = 1, Recall = 1
y = np.array([0, 0, 0, 1, 1, 1, 0, 1]); p = np.where(y == 1, 0.9, 0.1)
m = G.do_mo_hinh(G.TIN_GIA, y, p, y, p)
thu("Tin giả, dự đoán hoàn hảo: Macro-F1 = 1, Recall = 1", abs(m["macro_f1"] - 1) < 1e-9 and abs(m["recall"] - 1) < 1e-9 and 0 <= m["ece"] < 0.15)
y3 = np.array([0, 0, 0, 1, 2, 2, 0, 1, 2, 0]); P = np.eye(3)[y3] * 0.9 + 0.05
m3 = G.do_mo_hinh(G.DOC_HAI, y3, P, y3, P)
thu("Độc hại, dự đoán hoàn hảo: Macro-F1 = 1, Recall độc hại = 1", abs(m3["macro_f1"] - 1) < 1e-9 and abs(m3["recall"] - 1) < 1e-9)
thu("Tin giả nhận cả ma trận hai lớp, cùng kết quả", G.do_mo_hinh(G.TIN_GIA, y, np.stack([1 - p, p], 1), y, np.stack([1 - p, p], 1)) == m)
thu("Ngưỡng chọn trên kiểm định, không phụ thuộc tập đóng băng", G.do_mo_hinh(G.TIN_GIA, y, p, y[::-1], p[::-1])["nguong"] == m["nguong"])
try: G.do_mo_hinh("khac", y, p, y, p); thu("Mô hình không hợp lệ báo lỗi", False)
except ValueError: thu("Mô hình không hợp lệ báo lỗi", True)
for ten, ok in kq: print(("ĐẠT   " if ok else "SAI   ") + ten)
print(f"\nTổng: {sum(ok for _, ok in kq)}/{len(kq)} tình huống đạt")

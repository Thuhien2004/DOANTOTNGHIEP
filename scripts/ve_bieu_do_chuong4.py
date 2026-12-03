"""Vẽ các biểu đồ Chương 4 từ số liệu trong thư mục results.
Chạy: bấm "Run Cell" ở từng ô # %% (Interactive Window hiện hình ngay) hoặc chạy cả tệp; ảnh PNG lưu ở bao_cao_hinh/chuong4."""
import csv
import os
import sys
from pathlib import Path
import matplotlib.pyplot as plt

GOC = Path(__file__).resolve().parent.parent if "__file__" in globals() else Path.cwd()
OUT = str(GOC / "bao_cao_hinh" / "chuong4")
RES = str(GOC / "results")
os.makedirs(OUT, exist_ok=True)
plt.rcParams.update({"font.family": "Arial", "font.size": 10, "axes.spines.top": False, "axes.spines.right": False,
                     "axes.edgecolor": "#888", "axes.grid": True, "grid.color": "#e5e5e5", "grid.linewidth": 0.7,
                     "axes.axisbelow": True, "figure.dpi": 100, "savefig.dpi": 200, "savefig.bbox": "tight"})
XANH, CAM, LUC, XAM, DO = "#2563A8", "#D9822B", "#2A9D8F", "#8A8A8A", "#C0392B"


def luu(fig, ten):
    from matplotlib.ticker import FuncFormatter, ScalarFormatter
    for ax in fig.axes:
        for tr in (ax.xaxis, ax.yaxis):
            if isinstance(tr.get_major_formatter(), ScalarFormatter):
                tr.set_major_formatter(FuncFormatter(lambda v, _: f"{v:g}".replace(".", ",")))
    fig.savefig(os.path.join(OUT, ten + ".png"), facecolor="white")
    if "ipykernel" in sys.modules:
        plt.show()
    plt.close(fig)
    print("ok", ten)


def cham_ktc(ax, ten, gt, lo, hi, mau, ngang=True):
    y = list(range(len(ten)))[::-1]
    for yi, g, l, h, m in zip(y, gt, lo, hi, mau):
        ax.plot([l, h], [yi, yi], color=m, lw=2, solid_capstyle="round")
        ax.plot([g], [yi], "o", color=m, ms=8, mec="white", mew=1.5)
        ax.text(h + 0.012, yi, f"{g:.3f}".replace(".", ","), va="center", fontsize=9)
    ax.set_yticks(y)
    ax.set_yticklabels(ten)
    ax.grid(axis="y", visible=False)


# %% Hình 4.3.1 ReINTEL theo tháng
# Số liệu chép từ kết quả ô Colab thống kê data/processed/reintel_train.csv (tệp này nằm trên Google Drive).
thang = ["Trước\n2020", "01/20", "02/20", "03/20", "04/20", "05/20", "06/20", "07/20", "08/20", "09/20"]
so_bai = [37, 15, 198, 1248, 824, 966, 971, 9, 5, 2]
ti_le = [36 / 37, .867, .652, .112, .158, .153, .100, .889, 1.0, 1.0]
x = list(range(len(thang)))
cua_so = [3 <= i <= 6 for i in x]
mau = [XANH if c else XAM for c in cua_so]
fig, (a1, a2) = plt.subplots(2, 1, figsize=(7.6, 5.2), sharex=True, gridspec_kw={"hspace": .22})
for ax in (a1, a2):
    ax.axvspan(2.5, 6.5, color=XANH, alpha=.07, lw=0)
    ax.grid(axis="x", visible=False)
a1.bar(x, so_bai, .62, color=mau)
for i, v in enumerate(so_bai):
    a1.text(i, v + 25, f"{v:,}".replace(",", "."), ha="center", fontsize=8.5)
a1.set_ylim(0, 1500)
a1.set_ylabel("Số bài")
a1.text(4.5, 1420, "cửa sổ chia tập: tháng 3–6/2020", ha="center", fontsize=8.5, color=XANH)
a2.plot(x, [t * 100 for t in ti_le], color=CAM, lw=2, marker="o", ms=7, mec="white", mew=1.2)
for i, t in enumerate(ti_le):
    a2.text(i, t * 100 + 7, f"{t * 100:.1f}".replace(".", ","), ha="center", fontsize=8.5)
a2.set_ylim(0, 120)
a2.set_ylabel("% nhãn “không đáng tin”")
a2.set_xticks(x)
a2.set_xticklabels(thang, fontsize=9)
luu(fig, "H4_3_1_reintel_theo_thang")

# %% Hình 4.4.1 PR-AUC ReINTEL
ten = ["A. TF-IDF, toàn bộ train", "B. TF-IDF, trong giai đoạn", "C. Chỉ độ dài", "PhoBERT, seed 42", "PhoBERT, seed 43", "PhoBERT, seed 44", "D′ (đầu + cuối), seed 42"]
gt = [.454, .439, .221, .626, .678, .651, .673]
lo = [.326, .310, .151, .493, .553, .532, .550]
hi = [.587, .595, .345, .777, .810, .780, .802]
mau = [XAM, XAM, XAM, XANH, XANH, XANH, CAM]
fig, ax = plt.subplots(figsize=(7.2, 3.6))
cham_ktc(ax, ten, gt, lo, hi, mau)
ax.axvline(.093, color=DO, ls="--", lw=1)
ax.text(.097, 6.45, "mức ngẫu nhiên 0,093", color=DO, fontsize=8.5)
ax.set_xlim(0, .95)
ax.set_xlabel("PR-AUC trên tập đóng băng ReINTEL (điểm và khoảng tin cậy 95%)")
luu(fig, "H4_4_1_pr_auc_reintel")

# %% Hình 4.4.2 tỷ lệ bị gắn cờ
nhom = ["Bình luận ViHSD\n(n = 1.500)", "Bình luận ViCTSD\n(n = 988)", "Tin chính thống test\n(n = 1.281)", "Câu thật thử thách\n(n = 21)"]
goc = [87.9, 80.1, 5.7, 14.3]
lan1 = [98.1, 77.8, 9.7, 9.5]
v2 = [6.1, 7.7, 4.1, 0.0]
fig, ax = plt.subplots(figsize=(7.4, 3.8))
w = .26
for i, (d, m, t) in enumerate(((goc, XAM, "Mô hình gốc"), (lan1, CAM, "Lần chạy đầu (chưa có bình luận đời thường)"), (v2, XANH, "Phiên bản 2"))):
    xs = [k + (i - 1) * (w + .02) for k in range(4)]
    b = ax.bar(xs, d, w, color=m, label=t)
    for x, v in zip(xs, d):
        ax.text(x, v + 1.5, f"{v:.1f}".replace(".", ","), ha="center", fontsize=8.5)
ax.set_xticks(range(4))
ax.set_xticklabels(nhom, fontsize=9)
ax.set_ylabel("% bị gắn cờ từ mức Trung bình (≥ τ1)")
ax.set_ylim(0, 112)
ax.grid(axis="x", visible=False)
ax.legend(frameon=False, fontsize=8.5, loc="upper right")
luu(fig, "H4_4_2_ti_le_gan_co")

# %% Hình 4.5.1 nhánh độc hại
fig, axs = plt.subplots(1, 3, figsize=(10.2, 3.2), gridspec_kw={"wspace": .5})
ten = ["Baseline", "PhoBERT s42", "PhoBERT s43", "PhoBERT s44"]
mau = [XAM, XANH, XANH, XANH]
cac = [("Macro-F1 ba lớp, ViHSD test", [.629, .674, .674, .674], [.609, .655, .655, .655], [.647, .692, .692, .693], None),
       ("PR-AUC của pT, ViHSD test", [.722, .760, .764, .755], [.693, .734, .739, .728], [.749, .785, .789, .782], None),
       ("PR-AUC của pT, ViCTSD (ngoài miền)", [.199, .360, .360, .360], [.151, .274, .268, .271], [.263, .450, .454, .453], .110)]
for ax, (tt, g, l, h, rd) in zip(axs, cac):
    cham_ktc(ax, ten, g, l, h, mau)
    ax.set_title(tt, fontsize=9.5)
    if rd:
        ax.axvline(rd, color=DO, ls="--", lw=1)
        ax.text(rd + .008, 1.5, "ngẫu nhiên 0,110", color=DO, fontsize=8, rotation=90, va="center")
    lim = (max(h) + .13)
    ax.set_xlim(min(l) - .05, lim)
    if ax is not axs[0]:
        ax.set_yticklabels([])
luu(fig, "H4_5_1_nhanh_doc_hai")

# %% Hình 4.6.1 NLI
ten = ["A. Đa số lớp", "B. TF-IDF + LR, chỉ nhận định", "PhoBERT s42, bằng chứng đúng", "PhoBERT s43, bằng chứng đúng", "PhoBERT s44, bằng chứng đúng",
       "PhoBERT s42, bằng chứng truy hồi", "PhoBERT s43, bằng chứng truy hồi", "PhoBERT s44, bằng chứng truy hồi"]
gt = [.173, .434, .857, .855, .861, .732, .730, .762]
lo = [.165, .410, .837, .837, .842, .709, .706, .739]
hi = [.182, .459, .877, .873, .880, .757, .753, .786]
mau = [XAM, XAM, XANH, XANH, XANH, CAM, CAM, CAM]
fig, ax = plt.subplots(figsize=(7.4, 3.9))
cham_ktc(ax, ten, gt, lo, hi, mau)
ax.set_xlim(0, 1.05)
ax.set_xlabel("Macro-F1 trên tập test ViFactCheck (điểm và khoảng tin cậy 95%)")
luu(fig, "H4_6_1_suy_luan_nli")

# %% Hình 4.6.2 TPR/TNR theo tau
tau, tpr, tnr = [], [], []
with open(os.path.join(RES, "vfc_not_found_dev_grid.csv"), encoding="utf-8") as f:
    for r in csv.DictReader(f):
        tau.append(float(r["tau"])); tpr.append(float(r["TPR"])); tnr.append(float(r["TNR"]))
fig, ax = plt.subplots(figsize=(6.4, 3.6))
ax.plot(tau, tpr, color=XANH, lw=2, label="TPR (có bằng chứng được giữ lại)")
ax.plot(tau, tnr, color=CAM, lw=2, label="TNR (không có bằng chứng được nhận ra)")
ax.axvline(.36, color=XAM, ls="--", lw=1)
ax.text(.375, 1.07, "τ = 0,360", color="#444", fontsize=9)
ax.set_xlabel("Ngưỡng điểm truy hồi τ (tập dev)")
ax.set_ylabel("Tỷ lệ")
ax.set_ylim(0, 1.14)
ax.legend(frameon=False, fontsize=8.5, loc="upper center", bbox_to_anchor=(.5, -.18))
luu(fig, "H4_6_2_nguong_khong_tim_thay")

# %% Hình 4.6.3 gộp điểm theo câu
nhom = ["1 câu giả + 2–3 câu thật\n(ra mức Cao)", "2 câu giả + 2 câu thật\n(ra mức Cao)", "Toàn giả\n(ra mức Cao)", "Toàn thật\n(ra mức Thấp)", "Bài báo chính thống\n(ra mức Thấp)"]
D = [60, 97, 100, 83, 99.5]; A1 = [91, 100, 100, 83, 91.5]; A2 = [89, 100, 100, 83, 99.5]
fig, ax = plt.subplots(figsize=(8, 3.8))
w = .26
for i, (d, m, t) in enumerate(((D, XAM, "D: chỉ điểm cả đoạn"), (A1, CAM, "A1: lấy lớn hơn"), (A2, XANH, "A2: chỉ khi cả đoạn ≥ τ1 (được chọn)"))):
    xs = [k + (i - 1) * (w + .02) for k in range(5)]
    ax.bar(xs, d, w, color=m, label=t)
    for x, v in zip(xs, d):
        ax.text(x, v + 1.2, f"{v:g}".replace(".", ","), ha="center", fontsize=8)
ax.set_xticks(range(5)); ax.set_xticklabels(nhom, fontsize=8.5)
ax.set_ylim(0, 118); ax.set_ylabel("% đoạn ra đúng mức")
ax.grid(axis="x", visible=False)
ax.legend(frameon=False, fontsize=8.5, ncol=3, loc="upper center", bbox_to_anchor=(.5, 1.12))
luu(fig, "H4_6_3_gop_diem_tung_cau")

# %% Hình 4.7.1 mức rủi ro
muc = ["Thấp", "Trung bình", "Cao"]
co = [100, 363, 615]; khong = [4106, 919, 188]
fig, (a1, a2) = plt.subplots(1, 2, figsize=(8.2, 3.5), gridspec_kw={"wspace": .35})
a1.bar(muc, khong, .55, color=XAM, label="Không có nguy cơ")
a1.bar(muc, co, .55, bottom=khong, color=XANH, label="Có nguy cơ")
for i, (c, k) in enumerate(zip(co, khong)):
    a1.text(i, c + k + 60, f"{c + k:,}".replace(",", "."), ha="center", fontsize=8.5)
a1.set_ylabel("Số mẫu"); a1.set_title("Số mẫu theo mức", fontsize=9.5); a1.legend(frameon=False, fontsize=8.5)
a1.grid(axis="x", visible=False)
tl = [.024, .283, .766]
a2.bar(muc, [t * 100 for t in tl], .55, color=XANH)
for i, t in enumerate(tl):
    a2.text(i, t * 100 + 2, f"{t:.3f}".replace(".", ","), ha="center", fontsize=9)
a2.set_ylim(0, 100); a2.set_ylabel("% mẫu có nguy cơ trong mức"); a2.set_title("Tỷ lệ có nguy cơ trong từng mức", fontsize=9.5)
a2.grid(axis="x", visible=False)
luu(fig, "H4_7_1_muc_rui_ro")

# %% Hình 4.8.1 giải thích
fig, (a1, a2) = plt.subplots(1, 2, figsize=(9.4, 3.6), gridspec_kw={"width_ratios": [1.3, 1], "wspace": .3})
ks = [1, 3, 5]
lime = [(.301, .265, .342), (.479, .437, .524), (.531, .495, .569)]
rd = [(.129, .113, .147), (.272, .244, .301), (.349, .319, .380)]
w = .32
for j, (dl, m, t) in enumerate(((rd, XAM, "Chọn ngẫu nhiên"), (lime, XANH, "LIME"))):
    xs = [i + (j - .5) * (w + .03) for i in range(3)]
    a1.bar(xs, [d[0] for d in dl], w, color=m, label=t, yerr=[[d[0] - d[1] for d in dl], [d[2] - d[0] for d in dl]], error_kw={"ecolor": "#444", "lw": 1, "capsize": 3})
    for x, d in zip(xs, dl):
        a1.text(x, d[2] + .015, f"{d[0]:.3f}".replace(".", ","), ha="center", fontsize=8.5)
a1.set_xticks(range(3)); a1.set_xticklabels([f"k = {k}" for k in ks])
a1.set_ylabel("F1 mức âm tiết so với ViHOS"); a1.set_ylim(0, .66)
a1.grid(axis="x", visible=False); a1.legend(frameon=False, fontsize=8.5, loc="upper left")
a1.set_title("Đoạn nghi vấn độc hại so với ViHOS", fontsize=9.5)
ten = ["Độc hại\n(âm tiết, 195 văn bản)", "Tin giả\n(câu, 41 văn bản)"]
chon = [(.632, .570, .686), (.169, .098, .238)]
ngn = [(.170, .138, .204), (.002, -.029, .025)]
for j, (dl, m, t) in enumerate(((ngn, XAM, "Xóa đơn vị ngẫu nhiên"), (chon, XANH, "Xóa đoạn được chọn"))):
    xs = [i + (j - .5) * (w + .03) for i in range(2)]
    a2.bar(xs, [d[0] for d in dl], w, color=m, label=t, yerr=[[d[0] - d[1] for d in dl], [d[2] - d[0] for d in dl]], error_kw={"ecolor": "#444", "lw": 1, "capsize": 3})
    for x, d in zip(xs, dl):
        a2.text(x + .0, max(d[2], 0) + .02, f"{d[0]:.3f}".replace(".", ","), ha="center", fontsize=8.5)
a2.set_xticks(range(2)); a2.set_xticklabels(ten, fontsize=8.5)
a2.set_ylabel("Mức giảm điểm của nhánh"); a2.set_ylim(-.06, .8)
a2.axhline(0, color="#888", lw=.8)
a2.grid(axis="x", visible=False); a2.legend(frameon=False, fontsize=8.5, loc="upper right")
a2.set_title("Độ trung thực (giảm điểm khi xóa)", fontsize=9.5)
luu(fig, "H4_8_1_giai_thich")

# %% Hình 4.9.1 mô phỏng các vòng
vers = ["V0", "V1", "V2", "V3", "V4", "V5"]
du = {"tin_gia": {}, "doc_hai": {}}
with open(os.path.join(RES, "hlt_mo_phong_so_do.csv"), encoding="utf-8") as f:
    for r in csv.DictReader(f):
        du[r["Mô hình"]][r["Phiên bản"]] = (float(r["macro_f1"]), float(r["recall"]), float(r["ece"]), r["Quyết định"].startswith("bị chặn"))
fig, axs = plt.subplots(2, 3, figsize=(10, 5.2), sharex=True, gridspec_kw={"hspace": .35, "wspace": .3})
cot = ["Macro-F1", "Recall lớp nguy cơ", "ECE"]
for i, (mh, tm) in enumerate((("tin_gia", "Tin giả"), ("doc_hai", "Nội dung độc hại"))):
    for j in range(3):
        ax = axs[i][j]
        y = [du[mh][v][j] for v in vers]
        ax.plot(range(6), y, color=XAM, lw=1.2, zorder=1)
        for k, v in enumerate(vers):
            chan = du[mh][v][3]
            ax.plot(k, y[k], "X" if chan else "o", color=DO if chan else XANH, ms=9 if chan else 7, mec="white", mew=1, zorder=2)
        ax.set_title(f"{tm}: {cot[j]}", fontsize=9)
        ax.set_xticks(range(6)); ax.set_xticklabels(vers)
from matplotlib.lines import Line2D
fig.legend(handles=[Line2D([], [], marker="o", ls="", color=XANH, label="Được triển khai"), Line2D([], [], marker="X", ls="", color=DO, ms=9, label="Bị chặn (409)")],
           loc="lower center", ncol=2, frameon=False, bbox_to_anchor=(.5, -.02))
luu(fig, "H4_9_1_mo_phong_cac_vong")

# %% Hình 4.9.2 thử mở rộng dữ liệu
nhom = ["Bắt tin giả\ngiọng hành chính", "Câu đời thường thật\nbị báo nhầm", "Tin chính thống test\nbị gắn cờ", ]
v2 = [38, 5, 4.0]; c1 = [94, 50, 8.4]; c2 = [98, 50, 9.8]
fig, ax = plt.subplots(figsize=(7.4, 3.7))
w = .26
for i, (d, m, t) in enumerate(((v2, XANH, "Phiên bản 2 (đang chạy)"), (c1, CAM, "Ứng viên 1"), (c2, DO, "Ứng viên 2"))):
    xs = [k + (i - 1) * (w + .02) for k in range(3)]
    ax.bar(xs, d, w, color=m, label=t)
    for x, v in zip(xs, d):
        ax.text(x, v + 1.5, f"{v:g}%".replace(".", ","), ha="center", fontsize=8.5)
ax.set_xticks(range(3)); ax.set_xticklabels(nhom, fontsize=9)
ax.set_ylim(0, 112); ax.set_ylabel("%")
ax.grid(axis="x", visible=False)
ax.legend(frameon=False, fontsize=8.5, loc="upper right")
luu(fig, "H4_9_2_mo_rong_du_lieu")

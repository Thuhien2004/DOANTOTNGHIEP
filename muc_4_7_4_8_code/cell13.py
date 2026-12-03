# Mục 4.7, Cell 13: hiệu chỉnh điểm (Platt), chọn tau1 và tau2 trên tập kiểm định gộp, đo trên tập đóng băng gộp.
# Dùng xác suất của hai MÔ HÌNH TRIỂN KHAI (Cell 14, PhoBERT seed 42 có checkpoint). Không dùng GPU.
import os, sys, json
import numpy as np, pandas as pd
BASE = globals().get("BASE", "/content/drive/MyDrive/DOANTOTNGHIEP")
CODE, RES, S = f"{BASE}/code", f"{BASE}/results", f"{BASE}/data/split"
sys.path.append(CODE)
import rui_ro as R
from evalutil import ece

SEED = 42
va, go = pd.read_csv(f"{S}/reintel_val.csv"), pd.read_csv(f"{S}/reintel_golden.csv")
dv, te = pd.read_csv(f"{S}/vihsd_dev.csv"), pd.read_csv(f"{S}/vihsd_test.csv")
pF = {k: np.load(f"{RES}/p_deploy_fake_{k}.npy")[:, 1] for k in ["val", "golden"]}                   # pF = P(nghi tin giả)
pT = {k: np.load(f"{RES}/p_deploy_toxic_{k}.npy")[:, 1:].sum(axis=1) for k in ["dev", "test"]}       # pT = P(xúc phạm) + P(thù ghét)
yF = {"val": va.label.values, "golden": go.label.values}
yT = {"dev": (dv.label.values > 0).astype(int), "test": (te.label.values > 0).astype(int)}
assert (len(pF["val"]), len(pF["golden"]), len(pT["dev"]), len(pT["test"])) == (589, 590, 2327, 5701)

# 1) Hiệu chỉnh Platt, khớp trên tập kiểm định của chính mô-đun
abF, abT = R.platt_fit(yF["val"], pF["val"]), R.platt_fit(yT["dev"], pT["dev"])
cF = {k: R.platt_apply(v, abF) for k, v in pF.items()}
cT = {k: R.platt_apply(v, abT) for k, v in pT.items()}
print(f"Platt tin giả: a = {abF[0]:.3f}, b = {abF[1]:.3f} | Platt độc hại: a = {abT[0]:.3f}, b = {abT[1]:.3f}")

def boot(fn, B=1000, seed=0, *arrs):
    rng = np.random.default_rng(seed); n = len(arrs[0]); v = []
    for _ in range(B):
        i = rng.integers(0, n, n)
        if arrs[0][i].sum() == 0: continue
        v.append(fn(*[a[i] for a in arrs]))
    return float(np.percentile(v, 2.5)), float(np.percentile(v, 97.5))

rows = []
for ten, y, p0, p1 in [("Tin giả (ReINTEL đóng băng, 590)", yF["golden"], pF["golden"], cF["golden"]),
                       ("Độc hại (ViHSD test, 5.701)", yT["test"], pT["test"], cT["test"])]:
    e0, e1 = ece(y, p0), ece(y, p1)
    (l0, h0), (l1, h1) = boot(ece, 1000, 0, y, p0), boot(ece, 1000, 0, y, p1)
    rows.append({"Tập": ten, "ECE trước": f"{e0:.3f} [{l0:.3f}–{h0:.3f}]", "ECE sau": f"{e1:.3f} [{l1:.3f}–{h1:.3f}]"})
print(pd.DataFrame(rows).to_string(index=False))

# 2) Chọn tau1, tau2 trên tập kiểm định gộp (ReINTEL val + ViHSD dev); điểm của mô-đun kia coi bằng 0 (Noisy-OR rút gọn)
y_pool = np.concatenate([yF["val"], yT["dev"]]); p_pool = np.concatenate([cF["val"], cT["dev"]])
tau1, tau2 = R.chon_nguong(y_pool, p_pool, recall_min=0.90, precision_min=0.50)
pos, n = int(y_pool.sum()), len(y_pool)
rc = lambda t: ((p_pool >= t) & (y_pool == 1)).sum() / pos
pr = lambda t: ((p_pool >= t) & (y_pool == 1)).sum() / max((p_pool >= t).sum(), 1)
print(f"\nTập kiểm định gộp: {n} mẫu, {pos} có nguy cơ ({pos/n:.3f}). tau1 = {tau1:.2f} (Recall {rc(tau1):.3f}, Precision {pr(tau1):.3f}); "
      f"tau2 = {tau2:.2f} (Recall {rc(tau2):.3f}, Precision {pr(tau2):.3f})")
if tau2 == tau1: print('CẢNH BÁO: tau2 = tau1, mức Trung bình rỗng; cần chọn lại mục tiêu Recall/Precision.')
json.dump({"tau1": tau1, "tau2": tau2, "seed": SEED, "platt_tin_gia": abF, "platt_doc_hai": abT,
           "recall_min": 0.90, "precision_min": 0.50}, open(f"{RES}/risk_thresholds.json", "w"), indent=1)

# 3) Đo trên tập đóng băng gộp: mỗi mẫu dùng điểm của mô-đun tương ứng, đi qua hàm xac_dinh_muc (không đối chiếu, không luật)
items = [(y, p, 0.0) for y, p in zip(yF["golden"], cF["golden"])] + [(y, 0.0, p) for y, p in zip(yT["test"], cT["test"])]
y_fz = np.array([i[0] for i in items])
muc = np.array([R.MUC.index(R.xac_dinh_muc(a, b, None, [], tau1, tau2)["muc"]) for _, a, b in items])
tab = pd.DataFrame({"Mức": R.MUC, "Có nguy cơ": [int(((muc == k) & (y_fz == 1)).sum()) for k in range(3)],
                    "Không có nguy cơ": [int(((muc == k) & (y_fz == 0)).sum()) for k in range(3)]})
tab["Tỷ lệ có nguy cơ trong mức"] = (tab["Có nguy cơ"] / (tab["Có nguy cơ"] + tab["Không có nguy cơ"])).round(3)
print("\nTập đóng băng gộp (590 ReINTEL + 5.701 ViHSD test):"); print(tab.to_string(index=False))
r_tb = lambda y, m: ((m >= 1) & (y == 1)).sum() / max(y.sum(), 1)
p_cao = lambda y, m: ((m == 2) & (y == 1)).sum() / max((m == 2).sum(), 1)
for ten, f in [("Recall từ Trung bình trở lên", r_tb), ("Precision ở mức Cao", p_cao)]:
    lo, hi = boot(f, 1000, 0, y_fz, muc)
    print(f"{ten}: {f(y_fz, muc):.3f} [{lo:.3f}–{hi:.3f}]")

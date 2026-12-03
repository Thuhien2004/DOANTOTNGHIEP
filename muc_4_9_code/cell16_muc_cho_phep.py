# Mục 4.9.2, Cell 16: mức cho phép của ba tiêu chí = 2 x độ lệch chuẩn qua ba seed (4.4 và 4.5). Không cần GPU.
# Cần có trong DOANTOTNGHIEP/code/: evalutil.py, evalutil3.py, hlt_danh_gia.py. Ghi kết quả vào results/hlt_muc_cho_phep.json.
import sys, json
import numpy as np, pandas as pd
BASE = globals().get("BASE", "/content/drive/MyDrive/DOANTOTNGHIEP")
RES, S = f"{BASE}/results", f"{BASE}/data/split"
sys.path.insert(0, f"{BASE}/code")
import hlt_danh_gia as G

SEEDS = (42, 43, 44)
yF = {k: pd.read_csv(f"{S}/reintel_{k}.csv").label.values for k in ["val", "golden"]}
yT = {k: pd.read_csv(f"{S}/vihsd_{k}.csv").label.values for k in ["dev", "test"]}
bang, cho_phep = [], {}
for mh, ten in [(G.TIN_GIA, "Tin giả (ReINTEL đóng băng)"), (G.DOC_HAI, "Độc hại (ViHSD test)")]:
    theo_seed = {k: [] for k in G.CHI_TIEU}
    for s in SEEDS:
        if mh == G.TIN_GIA:
            pv, pf = (np.load(f"{RES}/p_D_phobert_head_s{s}_{k}.npy") for k in ["val", "golden"])
            m = G.do_mo_hinh(mh, yF["val"], pv, yF["golden"], pf)
        else:
            pv, pf = (np.load(f"{RES}/p3_D_phobert_s{s}_{k}.npy") for k in ["dev", "test"])
            m = G.do_mo_hinh(mh, yT["dev"], pv, yT["test"], pf)
        for k in G.CHI_TIEU: theo_seed[k].append(m[k])
        bang.append({"Mô hình": ten, "Seed": s, "Ngưỡng": m["nguong"], **{k: round(m[k], 4) for k in G.CHI_TIEU}})
    cho_phep[mh] = G.muc_cho_phep(theo_seed, he_so=2.0)
print(pd.DataFrame(bang).to_string(index=False))
print("\nĐộ lệch chuẩn (ddof = 1) và mức cho phép = 2 x SD:")
rows = []
for mh in cho_phep:
    for k in G.CHI_TIEU:
        v = [b[k] for b in bang if b["Mô hình"].startswith("Tin" if mh == G.TIN_GIA else "Độc")]
        rows.append({"Mô hình": mh, "Tiêu chí": k, "SD qua 3 seed": round(float(np.std(v, ddof=1)), 5), "Mức cho phép": round(cho_phep[mh][k], 5)})
print(pd.DataFrame(rows).to_string(index=False))
json.dump(cho_phep, open(f"{RES}/hlt_muc_cho_phep.json", "w"), indent=1)
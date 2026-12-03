# Mục 4.8, Cell 15: giải thích bằng LIME mức đơn vị. Toxic: so với đoạn ViHOS và đo độ trung thực; Fake: chỉ độ trung thực (ReINTEL không có đoạn vàng).
# Cần GPU T4 và hai checkpoint từ Cell 14 (models/deploy_toxic, models/deploy_fake).
import os, sys, json, subprocess, time
subprocess.run([sys.executable, "-m", "pip", "-q", "install", "transformers", "pyvi"], check=True)
from google.colab import drive
if not os.path.exists("/content/drive/MyDrive"):
    drive.mount("/content/drive")
import numpy as np, pandas as pd, torch
from pyvi import ViTokenizer
from transformers import AutoTokenizer, AutoModelForSequenceClassification
BASE = "/content/drive/MyDrive/DOANTOTNGHIEP"; RES, S = f"{BASE}/results", f"{BASE}/data/split"
sys.path.append(f"{BASE}/code")
import giai_thich as G, rui_ro as R
TH = json.load(open(f"{RES}/risk_thresholds.json")); TAU1 = TH["tau1"]
calT = lambda p: R.platt_apply(p, TH["platt_doc_hai"]); calF = lambda p: R.platt_apply(p, TH["platt_tin_gia"])   # tau1 tính trên điểm đã hiệu chỉnh
DEV, L, N_VIHOS, N_FAKE, SO_MAU = "cuda", 256, 200, 100, 300
assert torch.cuda.is_available(), "Chưa bật GPU"

def nap(ten):
    ck = f"{BASE}/models/deploy_{ten}"
    return AutoTokenizer.from_pretrained(ck), AutoModelForSequenceClassification.from_pretrained(ck).to(DEV).eval()

def tao_predict(tok, model, nhanh):
    @torch.no_grad()
    def f(texts, bs=150):
        out = []
        for s in range(0, len(texts), bs):
            ids = [[tok.cls_token_id] + tok.encode(ViTokenizer.tokenize(t), add_special_tokens=False)[:L - 2] + [tok.sep_token_id] for t in texts[s:s + bs]]
            m = max(len(x) for x in ids); X = torch.full((len(ids), m), tok.pad_token_id); A = torch.zeros((len(ids), m), dtype=torch.long)
            for i, x in enumerate(ids): X[i, :len(x)] = torch.tensor(x); A[i, :len(x)] = 1
            with torch.autocast(DEV, dtype=torch.float16):
                lo = model(input_ids=X.to(DEV), attention_mask=A.to(DEV)).logits
            p = torch.softmax(lo.float(), -1).cpu().numpy()
            out.append(p[:, 1:].sum(1) if nhanh == "toxic" else p[:, 1])
        return np.concatenate(out)
    return f

def ci(v, B=1000, seed=0):
    v = np.asarray(v, dtype=float); r = np.random.default_rng(seed)
    m = [v[r.integers(0, len(v), len(v))].mean() for _ in range(B)]
    return f"{v.mean():.3f} [{np.percentile(m, 2.5):.3f}–{np.percentile(m, 97.5):.3f}]"

# ---------- 1) Nội dung độc hại: ViHOS test ----------
tk, md = nap("toxic"); f_t = tao_predict(tk, md, "toxic")
h = pd.read_csv(f"{BASE}/data/processed/vihos/test_test.csv")
print("Cột ViHOS:", list(h.columns))
col = "content" if "content" in h.columns else [c for c in h.columns if c != "index_spans"][0]
h = h[h.index_spans.astype(str) != "[]"].reset_index(drop=True)
h = h.sample(n=min(N_VIHOS, len(h)), random_state=0).reset_index(drop=True)
rng = np.random.default_rng(0); KS = [1, 3, 5]
tp = {k: [] for k in KS}; nc = {k: [] for k in KS}; nv = []; tp_r = {k: [] for k in KS}; nc_r = {k: [] for k in KS}
fa = []; goc_scores = []; t0 = time.time()
for i, r in h.iterrows():
    text = str(r[col]); pos = G.don_vi_am_tiet(text); units = [u for u, _, _ in pos]
    if not units: continue
    vang = G.nhan_vang_theo_don_vi(r.index_spans, pos)
    coef, goc = G.lime_don_vi(units, f_t, so_mau=SO_MAU, seed=i); goc_scores.append(goc); nv.append(int(vang.sum()))
    for k in KS:
        chon = G.doan_nghi_van(units, coef, k); a, b, _ = G.prf(chon, vang); tp[k].append(a); nc[k].append(b)
        kk = min(k, len(units)); rr = [G.prf(rng.choice(len(units), kk, replace=False), vang) for _ in range(20)]    # ngẫu nhiên: kỳ vọng
        tp_r[k].append(np.mean([x[0] for x in rr])); nc_r[k].append(kk)
    chon3 = G.doan_nghi_van(units, coef, 3); ft = G.do_trung_thuc(units, chon3, f_t, rng)
    if ft: fa.append(ft)
print(f"ViHOS: {len(nv)} văn bản, {(calT(np.array(goc_scores)) >= TAU1).mean():.3f} có pT >= tau1 ({time.time()-t0:.0f}s)")
rows = []
for k in KS:
    def prf_boot(tpa, nca, B=1000):
        tpa, nca, nva = np.array(tpa), np.array(nca), np.array(nv); r = np.random.default_rng(0); f1s = []
        for _ in range(B):
            j = r.integers(0, len(tpa), len(tpa)); P = tpa[j].sum() / max(nca[j].sum(), 1); R = tpa[j].sum() / max(nva[j].sum(), 1)
            f1s.append(2 * P * R / (P + R) if P + R else 0)
        P = tpa.sum() / nca.sum(); R = tpa.sum() / nva.sum(); F = 2 * P * R / (P + R) if P + R else 0
        return P, R, F, f"[{np.percentile(f1s, 2.5):.3f}–{np.percentile(f1s, 97.5):.3f}]"
    for ten, a, b in [("LIME", tp[k], nc[k]), ("ngẫu nhiên", tp_r[k], nc_r[k])]:
        P, R, F, c = prf_boot(a, b); rows.append({"k": k, "Cách chọn": ten, "Precision": f"{P:.3f}", "Recall": f"{R:.3f}", "F1 [KTC 95%]": f"{F:.3f} {c}"})
print("\nSo với đoạn ViHOS (mức đơn vị, gộp toàn bộ văn bản):"); print(pd.DataFrame(rows).to_string(index=False))
d = lambda key: np.array([x["goc"] - x[key] for x in fa])
print(f"\nĐộ trung thực (k = 3, {len(fa)} văn bản có hơn 3 đơn vị): giảm điểm khi XÓA đoạn chọn {ci(d('xoa_chon'))} | khi xóa 3 đơn vị ngẫu nhiên {ci(d('xoa_ngau'))}")
print(f"Giữ lại chỉ đoạn chọn: điểm còn lại {ci([x['giu_chon'] for x in fa])} | chỉ 3 đơn vị ngẫu nhiên {ci([x['giu_ngau'] for x in fa])} | điểm gốc {ci([x['goc'] for x in fa])}")
del md; torch.cuda.empty_cache()

# ---------- 2) Tin giả: mức câu, chỉ đo độ trung thực trên các bài ReINTEL đóng băng có pF >= tau1 ----------
tk, md = nap("fake"); f_f = tao_predict(tk, md, "fake")
go = pd.read_csv(f"{S}/reintel_golden.csv"); pg = calF(np.load(f"{RES}/p_deploy_fake_golden.npy")[:, 1])
idx = np.where(pg >= TAU1)[0]; print(f"\nReINTEL đóng băng: {len(idx)} bài có pF đã hiệu chỉnh >= tau1 = {TAU1:.2f}")
idx = np.random.default_rng(0).permutation(idx)[:N_FAKE]; faf = []; rng = np.random.default_rng(1)
for i in idx:
    text = str(go.text.iloc[i]); pos = G.don_vi_cau(text); units = [u for u, _, _ in pos]
    if len(units) < 4: continue
    coef, goc = G.lime_don_vi(units, f_f, so_mau=SO_MAU, seed=int(i)); chon = G.doan_nghi_van(units, coef, 2)
    ft = G.do_trung_thuc(units, chon, f_f, rng)
    if ft: faf.append(ft)
d2 = lambda key: np.array([x["goc"] - x[key] for x in faf])
print(f"Độ trung thực mức câu (k = 2, {len(faf)} bài có từ 4 câu): giảm điểm khi xóa câu chọn {ci(d2('xoa_chon'))} | khi xóa 2 câu ngẫu nhiên {ci(d2('xoa_ngau'))}")

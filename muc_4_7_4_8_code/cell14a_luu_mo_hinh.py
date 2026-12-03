# Mục 4.7 và 4.8, Cell 14: huấn luyện lại và LƯU checkpoint PhoBERT (seed 42) cho hai mô-đun, cấu hình đúng như 4.4 và 4.5.
# Đặt cell này vào phiên Colab có GPU T4. Đặt MODULE = "toxic" hoặc "fake" rồi chạy (mỗi lần một mô-đun, khoảng 12 phút).
MODULE = "toxic"          # đổi thành "fake" cho lần chạy thứ hai
import os, sys, math, time, random, subprocess
subprocess.run([sys.executable, "-m", "pip", "-q", "install", "transformers", "pyvi"], check=True)
from google.colab import drive
if not os.path.exists("/content/drive/MyDrive"):
    drive.mount("/content/drive")
import numpy as np, pandas as pd, torch
from torch.utils.data import DataLoader
from pyvi import ViTokenizer
from sklearn.metrics import f1_score, average_precision_score
from transformers import AutoTokenizer, AutoModelForSequenceClassification, get_linear_schedule_with_warmup

BASE = "/content/drive/MyDrive/DOANTOTNGHIEP"; RES, S = f"{BASE}/results", f"{BASE}/data/split"
DEV, SEED, L, MODEL = "cuda", 42, 256, "vinai/phobert-base-v2"
assert torch.cuda.is_available(), "Chưa bật GPU: Runtime > Change runtime type > T4 GPU"
CK = f"{BASE}/models/deploy_{MODULE}"
assert not os.path.exists(f"{CK}/config.json"), f"{CK} đã có checkpoint: không huấn luyện lại"
os.makedirs(CK, exist_ok=True)
tok = AutoTokenizer.from_pretrained(MODEL)

if MODULE == "toxic":      # 4.5: ViHSD 3 lớp, dừng sớm theo Macro-F1 dev (patience 2)
    tr, ev = pd.read_csv(f"{S}/vihsd_train.csv"), {"dev": pd.read_csv(f"{S}/vihsd_dev.csv"), "test": pd.read_csv(f"{S}/vihsd_test.csv")}
    NC, SEL = 3, "dev"
else:                      # 4.4: ReINTEL 2 lớp, dừng sớm theo PR-AUC validation (patience 2)
    tr, ev = pd.read_csv(f"{S}/reintel_train.csv"), {"val": pd.read_csv(f"{S}/reintel_val.csv"), "golden": pd.read_csv(f"{S}/reintel_golden.csv")}
    NC, SEL = 2, "val"
enc = lambda texts: [[tok.cls_token_id] + tok.encode(ViTokenizer.tokenize(str(s)), add_special_tokens=False)[:L - 2] + [tok.sep_token_id] for s in texts]
X = {"train": enc(tr.text)}; X.update({k: enc(d.text) for k, d in ev.items()})

def pad(b):
    m = max(len(x) for x in b); ids = torch.full((len(b), m), tok.pad_token_id, dtype=torch.long); att = torch.zeros((len(b), m), dtype=torch.long)
    for i, x in enumerate(b): ids[i, :len(x)] = torch.tensor(x); att[i, :len(x)] = 1
    return ids, att
def collate(batch):
    ids, att = pad([b[0] for b in batch]); return ids, att, torch.tensor([b[1] for b in batch])
@torch.no_grad()
def predict(model, ids_list, bs=128):
    model.eval(); order = np.argsort([len(x) for x in ids_list]); out = np.zeros((len(ids_list), NC), dtype=np.float32)
    for s in range(0, len(order), bs):
        idx = order[s:s + bs]; ids, att = pad([ids_list[i] for i in idx])
        with torch.autocast(DEV, dtype=torch.float16):
            lo = model(input_ids=ids.to(DEV), attention_mask=att.to(DEV)).logits
        out[idx] = torch.softmax(lo.float(), dim=-1).cpu().numpy()
    return out
def crit(P):               # tiêu chí dừng sớm như 4.4 và 4.5
    y = ev[SEL].label.values
    return f1_score(y, P.argmax(1), average="macro") if MODULE == "toxic" else average_precision_score(y, P[:, 1])

random.seed(SEED); np.random.seed(SEED); torch.manual_seed(SEED); torch.cuda.manual_seed_all(SEED)
model = AutoModelForSequenceClassification.from_pretrained(MODEL, num_labels=NC).to(DEV)
ytr = tr.label.values; cnt = np.bincount(ytr, minlength=NC)
lossf = torch.nn.CrossEntropyLoss(weight=torch.tensor(len(ytr) / (NC * cnt), dtype=torch.float).to(DEV))
opt = torch.optim.AdamW(model.parameters(), lr=2e-5, weight_decay=0.01)
EPOCHS, BS = 5, 16; steps = EPOCHS * math.ceil(len(ytr) / BS)
sch = get_linear_schedule_with_warmup(opt, int(0.1 * steps), steps); scaler = torch.amp.GradScaler("cuda")
g = torch.Generator(); g.manual_seed(SEED)
dl = DataLoader(list(zip(X["train"], ytr.tolist())), batch_size=BS, shuffle=True, collate_fn=collate, generator=g)
best, best_state, bad, best_ep = -1.0, None, 0, 0
for ep in range(EPOCHS):
    model.train(); t0 = time.time(); tot = 0.0
    for ids, att, y in dl:
        opt.zero_grad()
        with torch.autocast(DEV, dtype=torch.float16):
            lo = model(input_ids=ids.to(DEV), attention_mask=att.to(DEV)).logits
        loss = lossf(lo.float(), y.to(DEV)); scaler.scale(loss).backward(); scaler.unscale_(opt)
        torch.nn.utils.clip_grad_norm_(model.parameters(), 1.0); scaler.step(opt); scaler.update(); sch.step(); tot += loss.item()
    c = crit(predict(model, X[SEL])); print(f"epoch {ep+1}: loss={tot/len(dl):.3f} | tiêu chí dừng sớm ({SEL}) = {c:.3f} ({time.time()-t0:.0f}s)")
    if c > best: best, bad, best_ep = c, 0, ep + 1; best_state = {k: v.detach().cpu().clone() for k, v in model.state_dict().items()}
    else:
        bad += 1
        if bad >= 2: break
model.load_state_dict(best_state); model.save_pretrained(CK); tok.save_pretrained(CK)
for k in ev: np.save(f"{RES}/p_deploy_{MODULE}_{k}.npy", predict(model, X[k]))
print(f"\nEpoch được chọn: {best_ep}. Đã lưu checkpoint {CK} và xác suất p_deploy_{MODULE}_*.npy")
if MODULE == "toxic":
    P = np.load(f"{RES}/p_deploy_toxic_test.npy"); yb = (ev["test"].label.values > 0).astype(int)
    print(f"Kiểm tra: ViHSD test Macro-F1 (3 lớp) = {f1_score(ev['test'].label.values, P.argmax(1), average='macro'):.3f}; PR-AUC(pT) = {average_precision_score(yb, P[:, 1:].sum(1)):.3f}")
else:
    P = np.load(f"{RES}/p_deploy_fake_golden.npy"); y = ev["golden"].label.values
    print(f"Kiểm tra: ReINTEL đóng băng PR-AUC = {average_precision_score(y, P[:, 1]):.3f}")

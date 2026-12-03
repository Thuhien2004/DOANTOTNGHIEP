"""Huấn luyện lại nhánh độc hại (mục 4.5) có thêm mẫu "không độc hại" từ nguồn chính thống đã thu thập.

Lý do: mô hình gốc huấn luyện trên bình luận mạng xã hội (ViHSD) nên điểm nền của văn bản báo chí trang trọng nằm sát
ngưỡng tau1, khiến khoảng 40 đến 50% tin chính thống bị gắn mức Trung bình. Cách làm: giữ nguyên công thức mục 4.5
(vinai/phobert-base-v2, 3 lớp, trọng số lớp, AdamW 2e-5, tối đa 5 epoch, dừng sớm theo Macro-F1 dev, patience 2) và chỉ
thêm dữ liệu nhãn 0 lấy từ data/nguon_ngoai/corpus.jsonl. Chia theo BÀI (băm địa chỉ) để bài ở tập kiểm tra không bao
giờ xuất hiện trong huấn luyện. Giữ nguyên tau1, tau2 (dùng chung với nhánh tin giả), chỉ khớp lại Platt cho nhánh này.

Chạy (trong thư mục ai_service, nên dừng Dịch vụ AI trước để giải phóng GPU):
    python scripts/huan_luyen_doc_hai_v2.py            dựng dữ liệu, đo mô hình gốc, huấn luyện, hiệu chỉnh, đo lại, ghi báo cáo
    python scripts/huan_luyen_doc_hai_v2.py --chi-do   chỉ đo mô hình gốc (không huấn luyện)

Kết quả: models/deploy_toxic_v2/ (kèm hieu_chuan.json), results/doc_hai_v2_bao_cao.json, data/split_v2/*.csv.
Không ghi đè mô hình gốc deploy_toxic.
"""
import argparse
import hashlib
import json
import math
import random
import re
import sys
import time
import unicodedata
from pathlib import Path

import numpy as np
import pandas as pd

GOC = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(GOC / "ai_service"))
sys.path.insert(0, str(GOC / "code"))

KHO_BAI = GOC / "data" / "nguon_ngoai" / "corpus.jsonl"
THU_MUC_CHIA = GOC / "data" / "split_v2"
THU_MUC_KQ = GOC / "results"
THU_MUC_MH = GOC / "models"
MODEL, L, SEED = "vinai/phobert-base-v2", 256, 42
DO_DAI_DAU_BAI, SO_CAU_MAU, SO_CUA_SO, TU_TOI_THIEU = 900, 8, 3, 6


def chuan(s: str) -> str:
    return " ".join(unicodedata.normalize("NFC", str(s)).lower().split())


# ---------- dữ liệu ----------
def dung_vihsd(df: pd.DataFrame) -> dict[str, pd.DataFrame]:
    """Từ bản ViHSD gốc (cột type, free_text, label_id): bỏ mẫu rỗng và trùng (chuẩn hóa NFC, chữ thường, khoảng trắng),
    trùng giữa các tập thì giữ ở tập ưu tiên train > dev > test. Cho 2.328 dev và 5.701 test, sát số liệu báo cáo mục 4.5."""
    d = df.assign(text=df.free_text.astype(str), label=df.label_id.astype(int), k=df.free_text.map(chuan))
    d = d[d.k != ""].assign(o=lambda x: x["type"].map({"train": 0, "dev": 1, "test": 2}))
    d = d.sort_values("o", kind="stable").drop_duplicates("k")
    return {t: d[d["type"] == t][["text", "label"]].reset_index(drop=True) for t in ("train", "dev", "test")}


def tap_cua_bai(url: str) -> str:
    """Chia theo bài: 70% train, 15% dev, 15% test, ổn định khi kho bài lớn dần."""
    h = int(hashlib.sha1(url.encode("utf-8")).hexdigest(), 16) % 100
    return "train" if h < 70 else "dev" if h < 85 else "test"


def tach_cau(van_ban: str) -> list[str]:
    cau = re.split(r"(?<=[.!?])\s+|\n+", van_ban)
    return [c.strip() for c in cau if len(c.split()) >= TU_TOI_THIEU]


def cat_dau_bai(van_ban: str, gioi_han: int = DO_DAI_DAU_BAI) -> str:
    """Đoạn đầu bài như người dùng dán vào: cắt ở ranh giới câu gần nhất không vượt giới hạn."""
    van_ban = re.sub(r"\s+", " ", van_ban).strip()
    if len(van_ban) <= gioi_han:
        return van_ban
    cat = van_ban[:gioi_han]
    m = list(re.finditer(r"[.!?]\s", cat))
    return cat[: m[-1].end()].strip() if m and m[-1].end() > gioi_han // 3 else cat.rsplit(" ", 1)[0]


def don_vi_tu_bai(bai: dict, tat_ca: bool) -> list[tuple[str, str]]:
    """[(loại đơn vị, văn bản)]: đoạn đầu bài, câu lẻ và cửa sổ 3 câu. tat_ca=False chỉ lấy mẫu (để huấn luyện)."""
    rng = random.Random(bai["url"])
    cau = tach_cau(bai["text"])
    mau = cau if tat_ca else rng.sample(cau, min(len(cau), SO_CAU_MAU))
    cua_so = [" ".join(cau[i:i + 3]) for i in range(0, max(len(cau) - 2, 0), 3)]
    cua_so = cua_so if tat_ca else rng.sample(cua_so, min(len(cua_so), SO_CUA_SO))
    return ([("dau_bai", cat_dau_bai(bai["text"]))] + [("cau", c) for c in mau] + [("cua_so", c) for c in cua_so])


def dung_tin_chinh_thong(duong_dan: Path = KHO_BAI) -> dict[str, pd.DataFrame]:
    """Toàn bộ bài (chính thống và kiểm chứng) đều là nội dung không độc hại: nhãn 0."""
    dong = {"train": [], "dev": [], "test": []}
    for d in duong_dan.read_text(encoding="utf-8").splitlines():
        try:
            b = json.loads(d)
            tap = tap_cua_bai(b["url"])
            for loai, vb in don_vi_tu_bai(b, tat_ca=(tap != "train")):
                if len(vb.split()) >= TU_TOI_THIEU:
                    dong[tap].append({"text": vb, "label": 0, "don_vi": loai, "nguon": b.get("source_id", "?"), "url": b["url"]})
        except (ValueError, KeyError):
            continue
    return {k: pd.DataFrame(v, columns=["text", "label", "don_vi", "nguon", "url"]) for k, v in dong.items()}


# ---------- mô hình ----------
def mo_hinh_va_ma_hoa():
    import torch
    from pyvi import ViTokenizer
    from transformers import AutoTokenizer

    tok = AutoTokenizer.from_pretrained(MODEL)

    def enc(texts):
        return [[tok.cls_token_id] + tok.encode(ViTokenizer.tokenize(str(s)), add_special_tokens=False)[:L - 2] + [tok.sep_token_id]
                for s in texts]

    return torch, tok, enc


def pad(b, tok, torch):
    m = max(len(x) for x in b)
    ids = torch.full((len(b), m), tok.pad_token_id, dtype=torch.long)
    att = torch.zeros((len(b), m), dtype=torch.long)
    for i, x in enumerate(b):
        ids[i, :len(x)] = torch.tensor(x)
        att[i, :len(x)] = 1
    return ids, att


def du_doan(model, ids_list, tok, torch, dev, bs=64):
    model.eval()
    thu_tu = np.argsort([len(x) for x in ids_list])
    out = np.zeros((len(ids_list), 3), dtype=np.float32)
    with torch.no_grad():
        for s in range(0, len(thu_tu), bs):
            idx = thu_tu[s:s + bs]
            ids, att = pad([ids_list[i] for i in idx], tok, torch)
            with torch.autocast(dev, dtype=torch.float16):
                lo = model(input_ids=ids.to(dev), attention_mask=att.to(dev)).logits
            out[idx] = torch.softmax(lo.float(), dim=-1).cpu().numpy()
    return out


# ---------- đo ----------
def do_vihsd(P, y3, platt_ab, tau1, tau2):
    from rui_ro import platt_apply
    from sklearn.metrics import average_precision_score, f1_score

    pT = P[:, 1:].sum(1)
    c = platt_apply(pT, platt_ab)
    y = (np.asarray(y3) > 0).astype(int)
    kq = {"macro_f1": float(f1_score(y3, P.argmax(1), average="macro")), "pr_auc": float(average_precision_score(y, pT))}
    for ten, t in (("tau1", tau1), ("tau2", tau2)):
        dk = c >= t
        kq[f"recall_{ten}"] = float((dk & (y == 1)).sum() / max(y.sum(), 1))
        kq[f"precision_{ten}"] = float((dk & (y == 1)).sum() / max(dk.sum(), 1))
    return kq


def do_tin(P, df, platt_ab, tau1, tau2):
    from rui_ro import platt_apply

    c = platt_apply(P[:, 1:].sum(1), platt_ab)
    kq = {}
    for ten, mask in (("tat_ca", np.ones(len(df), bool)), ("dau_bai", (df.don_vi == "dau_bai").values),
                      ("cau_le", (df.don_vi != "dau_bai").values)):
        if mask.sum():
            kq[ten] = {"n": int(mask.sum()), "tu_trung_binh_tro_len": float(np.mean(c[mask] >= tau1)),
                       "cao": float(np.mean(c[mask] >= tau2)), "trung_vi": float(np.median(c[mask]))}
    kq["theo_nguon"] = {n: float(np.mean(c[(df.nguon == n).values] >= tau1)) for n in sorted(df.nguon.unique())}
    return kq


def main() -> None:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--chi-do", action="store_true", help="chỉ đo mô hình gốc")
    ap.add_argument("--epochs", type=int, default=5)
    ap.add_argument("--bs", type=int, default=8, help="kích thước lô thực; tích lũy gradient để đủ 16")
    a = ap.parse_args()

    from datasets import load_dataset
    from rui_ro import platt_fit
    from sklearn.metrics import f1_score

    nguong = json.loads((THU_MUC_KQ / "risk_thresholds.json").read_text(encoding="utf-8"))
    tau1, tau2, platt_goc = nguong["tau1"], nguong["tau2"], tuple(nguong["platt_doc_hai"])

    vihsd = dung_vihsd(load_dataset("visolex/ViHSD")["train"].to_pandas())
    tin = dung_tin_chinh_thong()
    THU_MUC_CHIA.mkdir(parents=True, exist_ok=True)
    for k, d in vihsd.items():
        d.to_csv(THU_MUC_CHIA / f"vihsd_{k}.csv", index=False)
    for k, d in tin.items():
        d.to_csv(THU_MUC_CHIA / f"tin_{k}.csv", index=False)
    print("ViHSD:", {k: len(d) for k, d in vihsd.items()}, "| Tin chính thống (đơn vị):", {k: len(d) for k, d in tin.items()},
          "| số bài:", {k: d.url.nunique() for k, d in tin.items()}, flush=True)

    torch, tok, enc = mo_hinh_va_ma_hoa()
    dev = "cuda" if torch.cuda.is_available() else "cpu"
    from transformers import AutoModelForSequenceClassification, get_linear_schedule_with_warmup

    X = {"vihsd_dev": enc(vihsd["dev"].text), "vihsd_test": enc(vihsd["test"].text),
         "tin_dev": enc(tin["dev"].text), "tin_test": enc(tin["test"].text)}

    def do_het(model, platt_ab, ten):
        P = {k: du_doan(model, v, tok, torch, dev) for k, v in X.items()}
        return P, {"vihsd_test": do_vihsd(P["vihsd_test"], vihsd["test"].label.values, platt_ab, tau1, tau2),
                   "vihsd_dev": do_vihsd(P["vihsd_dev"], vihsd["dev"].label.values, platt_ab, tau1, tau2),
                   "tin_test": do_tin(P["tin_test"], tin["test"], platt_ab, tau1, tau2),
                   "tin_dev": do_tin(P["tin_dev"], tin["dev"], platt_ab, tau1, tau2)}

    print("\n== Đo mô hình gốc deploy_toxic (Platt gốc) trên dữ liệu dựng lại", flush=True)
    goc = AutoModelForSequenceClassification.from_pretrained(str(THU_MUC_MH / "deploy_toxic")).to(dev)
    _, kq_goc = do_het(goc, platt_goc, "goc")
    del goc
    torch.cuda.empty_cache()
    print(json.dumps(kq_goc, ensure_ascii=False, indent=1), flush=True)
    if a.chi_do:
        return

    # ---- huấn luyện ----
    tr = pd.concat([vihsd["train"][["text", "label"]], tin["train"][["text", "label"]]], ignore_index=True)
    xtr, ytr = enc(tr.text), tr.label.values
    cnt = np.bincount(ytr, minlength=3)
    print(f"\n== Huấn luyện: {len(tr)} mẫu (ViHSD {len(vihsd['train'])} + tin chính thống {len(tin['train'])}), phân bố lớp {cnt.tolist()}", flush=True)
    random.seed(SEED)
    np.random.seed(SEED)
    torch.manual_seed(SEED)
    torch.cuda.manual_seed_all(SEED)
    model = AutoModelForSequenceClassification.from_pretrained(MODEL, num_labels=3).to(dev)
    lossf = torch.nn.CrossEntropyLoss(weight=torch.tensor(len(ytr) / (3 * cnt), dtype=torch.float).to(dev))
    opt = torch.optim.AdamW(model.parameters(), lr=2e-5, weight_decay=0.01)
    tich_luy = max(16 // a.bs, 1)
    buoc = a.epochs * math.ceil(len(ytr) / (a.bs * tich_luy))
    sch = get_linear_schedule_with_warmup(opt, int(0.1 * buoc), buoc)
    scaler = torch.amp.GradScaler("cuda")
    g = torch.Generator()
    g.manual_seed(SEED)

    def collate(batch):
        ids, att = pad([b[0] for b in batch], tok, torch)
        return ids, att, torch.tensor([b[1] for b in batch])

    dl = torch.utils.data.DataLoader(list(zip(xtr, ytr.tolist())), batch_size=a.bs, shuffle=True, collate_fn=collate, generator=g)
    y_dev = np.concatenate([vihsd["dev"].label.values, tin["dev"].label.values])
    X_dev = X["vihsd_dev"] + X["tin_dev"]
    best, best_state, xau, best_ep = -1.0, None, 0, 0
    for ep in range(a.epochs):
        model.train()
        t0, tong = time.time(), 0.0
        opt.zero_grad()
        for i, (ids, att, y) in enumerate(dl):
            with torch.autocast(dev, dtype=torch.float16):
                lo = model(input_ids=ids.to(dev), attention_mask=att.to(dev)).logits
            loss = lossf(lo.float(), y.to(dev)) / tich_luy
            scaler.scale(loss).backward()
            tong += loss.item() * tich_luy
            if (i + 1) % tich_luy == 0 or i + 1 == len(dl):
                scaler.unscale_(opt)
                torch.nn.utils.clip_grad_norm_(model.parameters(), 1.0)
                scaler.step(opt)
                scaler.update()
                sch.step()
                opt.zero_grad()
            if (i + 1) % 500 == 0:
                print(f"  epoch {ep + 1} lô {i + 1}/{len(dl)} loss={tong / (i + 1):.3f} ({time.time() - t0:.0f}s)", flush=True)
        c = float(f1_score(y_dev, du_doan(model, X_dev, tok, torch, dev).argmax(1), average="macro"))
        print(f"epoch {ep + 1}: loss={tong / len(dl):.3f} | Macro-F1 dev (ViHSD dev + tin dev) = {c:.4f} ({time.time() - t0:.0f}s)", flush=True)
        if c > best:
            best, xau, best_ep = c, 0, ep + 1
            best_state = {k: v.detach().cpu().clone() for k, v in model.state_dict().items()}
        else:
            xau += 1
            if xau >= 2:
                break
    model.load_state_dict(best_state)

    # ---- hiệu chỉnh Platt trên dev (ViHSD dev + tin dev), giữ tau1, tau2 ----
    P, _ = do_het(model, platt_goc, "tam")
    pT_dev = np.concatenate([P["vihsd_dev"][:, 1:].sum(1), P["tin_dev"][:, 1:].sum(1)])
    platt_moi = platt_fit((y_dev > 0).astype(int), pT_dev)
    _, kq_moi = do_het(model, platt_moi, "moi")
    print("\n== Mô hình mới deploy_toxic_v2 (Platt mới), epoch được chọn:", best_ep, "| Platt mới:", platt_moi, flush=True)
    print(json.dumps(kq_moi, ensure_ascii=False, indent=1), flush=True)

    # ---- tiêu chí chấp nhận (đặt trước khi chạy) ----
    tm = kq_moi["tin_test"]
    vg, vm = kq_goc["vihsd_test"], kq_moi["vihsd_test"]
    tieu_chi = {
        "dau_bai_trung_binh_tro_len_<=10%": tm["dau_bai"]["tu_trung_binh_tro_len"] <= 0.10,
        "cau_le_trung_binh_tro_len_<=15%": tm["cau_le"]["tu_trung_binh_tro_len"] <= 0.15,
        "macro_f1_vihsd_test_khong_giam_qua_0.01": vm["macro_f1"] >= vg["macro_f1"] - 0.01,
        "recall_tau1_vihsd_test_khong_giam_qua_0.03": vm["recall_tau1"] >= vg["recall_tau1"] - 0.03,
    }
    print("\n== Tiêu chí:", json.dumps(tieu_chi, ensure_ascii=False, indent=1), flush=True)
    print("KẾT LUẬN:", "ĐẠT" if all(tieu_chi.values()) else "CHƯA ĐẠT", flush=True)

    dich = THU_MUC_MH / "deploy_toxic_v2"
    dich.mkdir(parents=True, exist_ok=True)
    model.save_pretrained(dich)
    tok.save_pretrained(dich)
    (dich / "hieu_chuan.json").write_text(json.dumps({"platt_doc_hai": list(platt_moi), "tau1_khi_do": tau1, "tau2_khi_do": tau2},
                                                      indent=1), encoding="utf-8")
    (THU_MUC_KQ / "doc_hai_v2_bao_cao.json").write_text(json.dumps(
        {"goc": kq_goc, "moi": kq_moi, "tieu_chi": tieu_chi, "epoch": best_ep, "platt_goc": list(platt_goc),
         "platt_moi": list(platt_moi), "so_mau_huan_luyen": {"vihsd": len(vihsd["train"]), "tin_chinh_thong": len(tin["train"])}},
        ensure_ascii=False, indent=1), encoding="utf-8")
    print(f"Đã lưu {dich} và results/doc_hai_v2_bao_cao.json", flush=True)


if __name__ == "__main__":
    main()

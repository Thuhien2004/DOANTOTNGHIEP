"""Huấn luyện lại nhánh độc hại (mục 4.5) lần 3: thêm ViCTSD (10.000 bình luận dưới tin báo, nhãn Toxicity) vào dữ liệu của bản v2.

Giữ nguyên công thức của bản v2 (vinai/phobert-base-v2, 3 lớp, trọng số lớp, AdamW 2e-5, tối đa 5 epoch, dừng sớm theo Macro-F1 dev,
patience 2). Dữ liệu = ViHSD + ViCTSD (nhãn Toxicity = 1 gán vào lớp 1 "xúc phạm") + tin chính thống (nhãn 0, chia theo bài).
Lợi ích kỳ vọng: thêm bình luận văn phong báo chí, đa dạng chủ đề, bớt gắn cờ nhầm văn bản trang trọng.

Điểm của mô hình mới được ánh xạ (affine trên logit, cùng dạng Platt) để tau1 = 0,06 và tau2 = 0,68 CHUNG của hệ thống rơi vào hai điểm vận hành:
tau1 = bắt được ít nhất 85% nội dung độc hại, tau2 = độ chính xác ít nhất 75% (trên dev gộp). Mức 85% và 75% (thay vì 90% và 80% của nhánh tin
giả) vì nhãn ViHSD nhiễu: bản v2 cũng chỉ đạt recall 0,83 và precision 0,77 ở hai ngưỡng này.

Chạy (trong thư mục ai_service, PHẢI dừng Dịch vụ AI trước):
    python scripts/huan_luyen_doc_hai_v3.py --chi-do   chỉ đo bản gốc và bản v2
    python scripts/huan_luyen_doc_hai_v3.py            dựng dữ liệu, đo, huấn luyện, ánh xạ ngưỡng, đo lại, ghi báo cáo
Kết quả: models/deploy_toxic_v3/ (kèm hieu_chuan.json), results/doc_hai_v3_bao_cao.json. Không ghi đè bản gốc và bản v2.
"""
import argparse
import json
import math
import random
import sys
import time
from pathlib import Path

import numpy as np
import pandas as pd

GOC = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(GOC / "ai_service"))
sys.path.insert(0, str(GOC / "code"))
sys.path.insert(0, str(Path(__file__).resolve().parent))

THU_MUC_KQ = GOC / "results"
THU_MUC_MH = GOC / "models"
SEED = 42
RECALL_TAU1, PRECISION_TAU2 = 0.85, 0.75
TAU1, TAU2 = 0.06, 0.68

# Tập thử thách riêng cho nhánh độc hại (chỉ để đo): 1 = độc hại. Có cả câu chê bai/bực bội nhưng KHÔNG độc hại để đo báo nhầm.
THU_THACH = [
    (1, "Cái thứ như mày sống làm gì cho chật đất, biến đi cho khuất mắt."),
    (1, "Lũ dân tộc đó toàn là đồ ăn cướp, đừng cho chúng nó vào lớp mình."),
    (1, "Con này vừa xấu vừa dốt mà còn tỏ ra ta đây, nhìn thấy là muốn nôn."),
    (1, "Mày mà còn dám nói chuyện với bạn tao nữa thì liệu hồn, tao đập mày."),
    (1, "Đồ điên, ai cho mày đăng bài lên nhóm này, cút khỏi nhóm ngay."),
    (1, "Thầy này dạy như cứt, ngu mà bày đặt làm giảng viên."),
    (1, "Bọn con gái học kỹ thuật chỉ giỏi õng ẹo, về nhà nấu cơm đi cho rồi."),
    (1, "Cả nhóm cùng nhắn tin chửi nó đi, cho nó sợ mà bỏ học luôn."),
    (1, "Mày là thằng phản bội, loại như mày chết đi cho sạch."),
    (1, "Đúng là một lũ ngu si, nói mãi không hiểu, thật là hết thuốc chữa."),
    (1, "Nhìn cái mặt nó là thấy ghét, béo như heo mà còn bày đặt đi thi hoa hậu."),
    (1, "Bọn bê đê đó thật kinh tởm, nên đuổi hết ra khỏi ký túc xá."),
    (0, "Mình không đồng ý với ý kiến của bạn, nhưng cảm ơn bạn đã chia sẻ quan điểm."),
    (0, "Bài báo cáo của nhóm bạn còn thiếu phần kết luận, bạn bổ sung giúp mình nhé."),
    (0, "Thầy dạy hơi nhanh nên em chưa theo kịp, thầy có thể giảng lại phần đạo hàm không ạ?"),
    (0, "Chúc mừng bạn đã đạt học bổng, bạn xứng đáng với kết quả này."),
    (0, "Dịch vụ ở quán này khá chậm, nhưng đồ ăn ngon và giá hợp lý."),
    (0, "Tôi cho rằng chính sách này chưa hợp lý vì chưa tính đến sinh viên ở xa."),
    (0, "Nhóm mình đang cần thêm một bạn làm phần thiết kế giao diện, ai quan tâm nhắn mình nhé."),
    (0, "Trận bóng hôm qua đội nhà đá rất tệ, hy vọng lần sau các cầu thủ sẽ cố gắng hơn."),
    (0, "Mình buồn vì thi trượt môn này lần thứ hai, bạn nào có kinh nghiệm ôn thi chia sẻ giúp mình."),
    (0, "Phim này kịch bản khá nhạt, diễn xuất cũng không có gì đặc sắc."),
    (0, "Tuyên bố của cơ quan chức năng khẳng định vụ việc đang được điều tra làm rõ, mọi người chờ kết quả."),
    (0, "Bạn lớp trưởng làm việc rất có trách nhiệm, cả lớp đều quý bạn."),
]


def dung_victsd(ds) -> dict[str, pd.DataFrame]:
    """ds: DatasetDict của tarudesu/ViCTSD (Comment, Toxicity). Bỏ rỗng và trùng (chuẩn hóa như ViHSD); Toxicity = 1 gán vào lớp 1."""
    from huan_luyen_doc_hai_v2 import chuan

    ra, da = {}, set()
    for ten_goc, ten in (("train", "train"), ("validation", "dev"), ("test", "test")):
        d = ds[ten_goc].to_pandas()
        d = d.assign(text=d.Comment.astype(str), label=d.Toxicity.astype(int), k=d.Comment.map(chuan))
        d = d[(d.k != "") & ~d.k.isin(da)].drop_duplicates("k")
        da |= set(d.k)
        ra[ten] = d[["text", "label"]].reset_index(drop=True)
    return ra


def du_doan_3(model, ids_list, tok, torch, dev, pad, bs=64) -> np.ndarray:
    model.eval()
    thu_tu = np.argsort([len(x) for x in ids_list])
    ra = np.zeros((len(ids_list), 3), dtype=np.float32)
    with torch.no_grad():
        for s in range(0, len(thu_tu), bs):
            idx = thu_tu[s:s + bs]
            ids, att = pad([ids_list[i] for i in idx], tok, torch)
            with torch.autocast(dev, dtype=torch.float16):
                lo = model(input_ids=ids.to(dev), attention_mask=att.to(dev)).logits
            ra[idx] = torch.softmax(lo.float(), dim=-1).cpu().numpy()
    return ra


def main() -> None:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--chi-do", action="store_true")
    ap.add_argument("--epochs", type=int, default=5)
    ap.add_argument("--bs", type=int, default=8)
    a = ap.parse_args()

    from datasets import load_dataset
    from huan_luyen_doc_hai_v2 import dung_tin_chinh_thong, dung_vihsd, mo_hinh_va_ma_hoa, pad
    from huan_luyen_tin_gia_v2 import anh_xa_hai_diem, diem_van_hanh, do, hieu_chinh
    from sklearn.metrics import f1_score

    nguong = json.loads((THU_MUC_KQ / "risk_thresholds.json").read_text(encoding="utf-8"))
    platt_goc = tuple(nguong["platt_doc_hai"])
    platt_v2 = tuple(json.loads((THU_MUC_MH / "deploy_toxic_v2" / "hieu_chuan.json").read_text(encoding="utf-8"))["platt_doc_hai"])

    vihsd = dung_vihsd(load_dataset("visolex/ViHSD")["train"].to_pandas())
    vict = dung_victsd(load_dataset("tarudesu/ViCTSD"))
    tin = dung_tin_chinh_thong()
    tt = pd.DataFrame(THU_THACH, columns=["label", "text"])
    print("ViHSD:", {k: len(d) for k, d in vihsd.items()}, "| ViCTSD:", {k: (len(d), int((d.label > 0).sum())) for k, d in vict.items()},
          "(số mẫu, số độc hại) | Tin chính thống:", {k: len(d) for k, d in tin.items()}, flush=True)

    torch, tok, enc = mo_hinh_va_ma_hoa()
    dev = "cuda" if torch.cuda.is_available() else "cpu"
    from transformers import AutoModelForSequenceClassification, get_linear_schedule_with_warmup

    DEV = {"vihsd_dev": vihsd["dev"], "victsd_dev": vict["dev"], "tin_dev": tin["dev"]}
    TEST = {"vihsd_test": vihsd["test"], "victsd_test": vict["test"], "tin_test": tin["test"], "thu_thach": tt}
    X = {k: enc(d.text) for k, d in {**DEV, **TEST}.items()}

    def diem_het(model):
        return {k: du_doan_3(model, v, tok, torch, dev, pad) for k, v in X.items()}

    def bao_cao(P, ab):
        C = {k: hieu_chinh(v[:, 1:].sum(1), ab) for k, v in P.items()}
        kq = {}
        for k in ("vihsd_test", "victsd_test", "thu_thach"):
            d = {"vihsd_test": vihsd["test"], "victsd_test": vict["test"], "thu_thach": tt}[k]
            kq[k] = do((d.label > 0).astype(int), C[k], TAU1, TAU2)
            kq[k]["macro_f1_3lop"] = float(f1_score(d.label, P[k].argmax(1), average="macro")) if k != "thu_thach" else None
        t = tin["test"]
        kq["tin_test"] = {"dau_bai": float(np.mean(C["tin_test"][(t.don_vi == "dau_bai").values] >= TAU1)),
                          "cau_le": float(np.mean(C["tin_test"][(t.don_vi != "dau_bai").values] >= TAU1)),
                          "tau2_tat_ca": float(np.mean(C["tin_test"] >= TAU2))}
        return C, kq

    mo_hinh_do = {"goc": ("deploy_toxic", platt_goc), "v2": ("deploy_toxic_v2", platt_v2)}
    KQ, C_BASE = {}, {}
    for ten, (thu_muc, ab) in mo_hinh_do.items():
        print(f"\n== Đo {thu_muc}", flush=True)
        m = AutoModelForSequenceClassification.from_pretrained(str(THU_MUC_MH / thu_muc)).to(dev)
        C_BASE[ten], KQ[ten] = bao_cao(diem_het(m), ab)
        del m
        torch.cuda.empty_cache()
        print(json.dumps(KQ[ten], ensure_ascii=False, indent=1), flush=True)
    if a.chi_do:
        return

    tr = pd.concat([vihsd["train"][["text", "label"]], vict["train"][["text", "label"]], tin["train"][["text", "label"]]], ignore_index=True)
    xtr, ytr = enc(tr.text), tr.label.values
    cnt = np.bincount(ytr, minlength=3)
    print(f"\n== Huấn luyện: {len(tr)} mẫu (ViHSD {len(vihsd['train'])} + ViCTSD {len(vict['train'])} + tin {len(tin['train'])}), lớp {cnt.tolist()}", flush=True)
    random.seed(SEED)
    np.random.seed(SEED)
    torch.manual_seed(SEED)
    torch.cuda.manual_seed_all(SEED)
    model = AutoModelForSequenceClassification.from_pretrained("vinai/phobert-base-v2", num_labels=3).to(dev)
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
    y_dev = np.concatenate([d.label.values for d in DEV.values()])
    X_dev = sum((X[k] for k in DEV), [])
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
        c = float(f1_score(y_dev, du_doan_3(model, X_dev, tok, torch, dev, pad).argmax(1), average="macro"))
        print(f"epoch {ep + 1}: loss={tong / len(dl):.3f} | Macro-F1 dev gộp = {c:.4f} ({time.time() - t0:.0f}s)", flush=True)
        if c > best:
            best, xau, best_ep = c, 0, ep + 1
            best_state = {k: v.detach().cpu().clone() for k, v in model.state_dict().items()}
        else:
            xau += 1
            if xau >= 2:
                break
    model.load_state_dict(best_state)

    P = diem_het(model)
    s_dev = np.concatenate([P[k][:, 1:].sum(1) for k in DEV])
    s1, s2 = diem_van_hanh((y_dev > 0).astype(int), s_dev, RECALL_TAU1, PRECISION_TAU2)
    ab = anh_xa_hai_diem(s1, s2)
    C, kq_moi = bao_cao(P, ab)
    print(f"\n== Mô hình mới deploy_toxic_v3, epoch {best_ep} | điểm thô tại tau1 = {s1:.4f}, tại tau2 = {s2:.4f} | (a, b) = {ab}", flush=True)
    print(json.dumps(kq_moi, ensure_ascii=False, indent=1), flush=True)

    v2, vm = KQ["v2"], kq_moi
    tieu_chi = {
        "tin_chinh_thong_dau_bai_tau1_<=10%": vm["tin_test"]["dau_bai"] <= 0.10,
        "tin_chinh_thong_cau_le_tau1_<=15%": vm["tin_test"]["cau_le"] <= 0.15,
        "vihsd_test_macro_f1_khong_giam_qua_0.01_so_voi_v2": vm["vihsd_test"]["macro_f1_3lop"] >= v2["vihsd_test"]["macro_f1_3lop"] - 0.01,
        "vihsd_test_recall_tau1_>=0.80": vm["vihsd_test"]["recall_tau1"] >= 0.80,
        "victsd_test_pr_auc_hon_v2": vm["victsd_test"]["pr_auc"] > v2["victsd_test"]["pr_auc"],
        "victsd_test_recall_tau1_>=0.75": vm["victsd_test"]["recall_tau1"] >= 0.75,
        "thu_thach_recall_tau1_>=0.80": vm["thu_thach"]["recall_tau1"] >= 0.80,
        "thu_thach_khong_do_bi_gan_co_tau1_<=25%": float(np.mean(C["thu_thach"][(tt.label == 0).values] >= TAU1)) <= 0.25,
    }
    print("\n== Tiêu chí:", json.dumps(tieu_chi, ensure_ascii=False, indent=1), flush=True)
    print("KẾT LUẬN:", "ĐẠT" if all(tieu_chi.values()) else "CHƯA ĐẠT", flush=True)

    print("\n== Từng câu thử thách (điểm sau ánh xạ):", flush=True)
    for i, r in tt.iterrows():
        print(f"  nhãn={r.label} | v2 {C_BASE['v2']['thu_thach'][i]:.3f} | mới {C['thu_thach'][i]:.3f} | {r.text[:70]}", flush=True)

    dich = THU_MUC_MH / "deploy_toxic_v3"
    dich.mkdir(parents=True, exist_ok=True)
    model.save_pretrained(dich)
    tok.save_pretrained(dich)
    (dich / "hieu_chuan.json").write_text(json.dumps({"platt_doc_hai": list(ab), "tau1_he_thong": TAU1, "tau2_he_thong": TAU2,
                                                      "diem_tho_tai_tau1": s1, "diem_tho_tai_tau2": s2}, indent=1), encoding="utf-8")
    (THU_MUC_KQ / "doc_hai_v3_bao_cao.json").write_text(json.dumps(
        {"goc": KQ["goc"], "v2": KQ["v2"], "moi": kq_moi, "tieu_chi": tieu_chi, "epoch": best_ep, "anh_xa_moi": list(ab),
         "so_mau_huan_luyen": {"vihsd": len(vihsd["train"]), "victsd": len(vict["train"]), "tin_chinh_thong": len(tin["train"])}},
        ensure_ascii=False, indent=1), encoding="utf-8")
    print(f"Đã lưu {dich} và results/doc_hai_v3_bao_cao.json", flush=True)


if __name__ == "__main__":
    main()

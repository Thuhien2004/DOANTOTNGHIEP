"""Hậu trường huấn luyện cho vòng học liên tục có kiểm duyệt (mục 5.4.4).

Backend gọi:  <python> hau_truong_huan_luyen.py --du-lieu <thư mục vào> --dau-ra <thư mục ra> --dang-chay <mã bản đang chạy>
  vào:  du_lieu.jsonl, mỗi dòng {id, text, label, type}; label là FAKE_NEWS, TOXIC, BOTH hoặc NONE (đóng góp đã được kiểm duyệt)
  ra:   ket_qua.json {model_path, evaluation, passed}; mô hình ứng viên nằm ở models/<tên> (để Dịch vụ AI nạp được khi triển khai)

Phạm vi: huấn luyện lại MÔ HÌNH TIN GIẢ (nhị phân). Mẫu có nhãn TOXIC hoặc NONE là mẫu "không phải tin giả"; FAKE_NEWS và BOTH là "tin giả".
Mô hình độc hại không được huấn luyện lại ở đây (nhãn đóng góp không phân biệt xúc phạm với thù ghét).

Cách làm để mẫu mới không làm hỏng điều đã học (quên kiến thức cũ) và vừa với GPU 4 GB đang chạy cùng Dịch vụ AI:
  - Bắt đầu từ mô hình ĐANG PHỤC VỤ (bản đã chọn ở trang quản trị, nếu chưa có thì FAKE_MODEL_NAME trong ai_service/.env).
  - Chỉ tinh chỉnh bốn tầng cuối và đầu phân loại, tốc độ học nhỏ (1e-5), tối đa 2 epoch.
  - Trộn "mẫu ôn lại" từ dữ liệu huấn luyện gốc (cả tin giả lẫn tin thật) với mẫu mới (lặp 3 lần để không bị chìm).
  - Hiệu chỉnh điểm của ứng viên trên tập dev ReINTEL theo cùng cách của bản v2 (hai điểm vận hành cho tau1, tau2 dùng chung của hệ thống).
Đánh giá trên tập ĐÓNG BĂNG (không dùng để huấn luyện hay hiệu chỉnh): ReINTEL test, tin chính thống test, tập thử thách 38 câu;
đo luôn bản đang chạy bằng cùng mã để so sánh công bằng. Ứng viên "đạt" chỉ khi KHÔNG tệ hơn bản đang chạy quá dung sai (TIEU_CHI bên dưới,
đặt trước khi chạy, không chỉnh theo kết quả) và có đủ mẫu hợp lệ. Backend chỉ cho triển khai phiên bản đạt."""
import argparse
import hashlib
import json
import random
import re
import sys
import time
from datetime import datetime
from pathlib import Path

import numpy as np
import pandas as pd

GOC = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(GOC / "ai_service"))
sys.path.insert(0, str(Path(__file__).resolve().parent))

SEED = 42
DO_DAI_TOI_DA = 256
TAU1, TAU2 = 0.06, 0.68
SO_TANG_HUAN_LUYEN = 4
TOC_DO_HOC = 1e-5
SO_LAN_LAP_MAU_MOI = 3
TOI_THIEU_MAU_HOP_LE = 10
DO_DAI_VAN_BAN_TOI_DA = 5000
# Tiêu chí đạt, đặt trước khi chạy: dung sai so với bản đang chạy trên cùng tập đóng băng
TIEU_CHI = {
    "reintel_test_recall_tau1_khong_giam_qua": 0.03,
    "reintel_test_pr_auc_khong_giam_qua": 0.02,
    "tin_chinh_thong_bi_gan_co_tau1_khong_tang_qua": 0.02,
    "tin_chinh_thong_bi_gan_co_tau1_toi_da": 0.12,
    "thu_thach_recall_tau1_khong_giam_qua": 0.06,
}
NHAN_TIN_GIA = {"FAKE_NEWS": 1, "BOTH": 1, "NONE": 0, "TOXIC": 0}


# ---------------------------------------------------------------- dữ liệu
def nhan_cho_tin_gia(nhan: str) -> int | None:
    return NHAN_TIN_GIA.get(str(nhan).strip().upper())


def doc_dong_gop(tep: Path) -> tuple[list[dict], dict]:
    """Mẫu hợp lệ [{id, text, y}] và thống kê lý do loại. Trùng văn bản chỉ giữ một mẫu; mẫu rỗng, quá dài hoặc sai nhãn bị loại."""
    thong_ke = {"tong": 0, "hop_le": 0, "loai_nhan": 0, "loai_rong": 0, "loai_dai": 0, "loai_trung": 0, "loi_dinh_dang": 0}
    mau, da_thay = [], set()
    for dong in tep.read_text(encoding="utf-8").splitlines():
        if not dong.strip():
            continue
        thong_ke["tong"] += 1
        try:
            d = json.loads(dong)
            van_ban, nhan = str(d["text"]).strip(), d["label"]
        except (ValueError, KeyError, TypeError):
            thong_ke["loi_dinh_dang"] += 1
            continue
        y = nhan_cho_tin_gia(nhan)
        if y is None:
            thong_ke["loai_nhan"] += 1
        elif not van_ban:
            thong_ke["loai_rong"] += 1
        elif len(van_ban) > DO_DAI_VAN_BAN_TOI_DA:
            thong_ke["loai_dai"] += 1
        else:
            khoa = hashlib.sha256(re.sub(r"\s+", " ", van_ban).lower().encode()).hexdigest()
            if khoa in da_thay:
                thong_ke["loai_trung"] += 1
                continue
            da_thay.add(khoa)
            mau.append({"id": d.get("id"), "text": van_ban, "y": y})
            thong_ke["hop_le"] += 1
    return mau, thong_ke


def lay_mau_on_lai(so_reintel: int, so_tin: int, so_binh_luan: int = 800, seed: int = SEED) -> list[dict]:
    """Mẫu từ dữ liệu huấn luyện gốc: giữ TẤT CẢ tin giả của ReINTEL train, bổ sung tin thật cho đủ số lượng; thêm tin chính thống, tập tổng hợp
    và bình luận đời thường (nhãn không phải tin giả). Thiếu nhóm bình bình luận thì mô hình quên rằng văn bản thường ngày là thật (đã gặp khi thử)."""
    rng = np.random.RandomState(seed)
    ri = pd.read_csv(GOC / "data" / "split_tin_gia_v2" / "reintel_train.csv")
    gia, that = ri[ri.label == 1], ri[ri.label == 0]
    that = that.sample(n=max(0, min(len(that), so_reintel - len(gia))), random_state=rng)
    tin = pd.read_csv(GOC / "data" / "split_v2" / "tin_train.csv")
    tin = tin.sample(n=min(len(tin), so_tin), random_state=rng)
    th = pd.read_csv(GOC / "data" / "tong_hop" / "tin_gia_tong_hop.csv")
    th = th[th.tap == "train"]
    bl = pd.read_csv(GOC / "data" / "split_v2" / "vihsd_train.csv")
    bl = bl[bl.label == 0]
    bl = bl.sample(n=min(len(bl), so_binh_luan), random_state=rng) if so_binh_luan > 0 else bl.iloc[0:0]
    ra = []
    for d in (gia, that, tin, th, bl):
        ra += [{"id": None, "text": str(t), "y": int(y)} for t, y in zip(d.text, d.label, strict=True)]
    return ra


def doc_tap_dong_bang() -> dict[str, tuple[list[str], np.ndarray]]:
    reintel_test = pd.read_csv(GOC / "data" / "split_tin_gia_v2" / "reintel_test.csv")
    tin_test = pd.read_csv(GOC / "data" / "split_v2" / "tin_test.csv")
    thu_thach = pd.read_csv(GOC / "data" / "tong_hop" / "tap_thu_thach_tin_gia.csv")
    return {k: (d.text.astype(str).tolist(), d.label.values.astype(int))
            for k, d in (("reintel_test", reintel_test), ("tin_chinh_thong_test", tin_test), ("thu_thach", thu_thach))}


# ---------------------------------------------------------------- mô hình
def ten_mo_hinh_dang_phuc_vu() -> str:
    from app.engine import mo_hinh_chon

    ten = mo_hinh_chon.doc()
    if ten:
        return ten
    env = GOC / "ai_service" / ".env"
    if env.exists():
        for dong in env.read_text(encoding="utf-8").splitlines():
            if dong.startswith("FAKE_MODEL_NAME="):
                return dong.split("=", 1)[1].strip()
    return "deploy_fake"


def doc_hieu_chuan(thu_muc: Path) -> tuple[float, float]:
    tep = thu_muc / "hieu_chuan.json"
    if tep.exists():
        a, b = json.loads(tep.read_text(encoding="utf-8"))["platt_tin_gia"]
    else:
        a, b = json.loads((GOC / "results" / "risk_thresholds.json").read_text(encoding="utf-8"))["platt_tin_gia"]
    return float(a), float(b)


class Bo:
    """Mô hình + bộ tách từ; mã hóa giống lúc phục vụ (PhoBERTClassifier.ma_hoa)."""

    def __init__(self, thu_muc: Path, thiet_bi: str) -> None:
        import torch
        from transformers import AutoModelForSequenceClassification, AutoTokenizer

        self.torch, self.thiet_bi = torch, thiet_bi
        self.tok = AutoTokenizer.from_pretrained(str(thu_muc))
        self.model = AutoModelForSequenceClassification.from_pretrained(str(thu_muc), dtype=torch.float32).to(thiet_bi)

    def ma_hoa(self, van_ban: str) -> list[int]:
        from pyvi import ViTokenizer

        t = self.tok
        ids = t.encode(ViTokenizer.tokenize(str(van_ban)), add_special_tokens=False)[: DO_DAI_TOI_DA - 2]
        return [t.cls_token_id] + ids + [t.sep_token_id]

    def lo(self, cac_ids: list[list[int]]):
        torch = self.torch
        dai = max(len(x) for x in cac_ids)
        ids = torch.full((len(cac_ids), dai), self.tok.pad_token_id, dtype=torch.long)
        att = torch.zeros((len(cac_ids), dai), dtype=torch.long)
        for i, x in enumerate(cac_ids):
            ids[i, : len(x)] = torch.tensor(x)
            att[i, : len(x)] = 1
        return ids.to(self.thiet_bi), att.to(self.thiet_bi)

    def du_doan(self, van_ban: list[str], bs: int = 32) -> np.ndarray:
        """Xác suất lớp 1 (tin giả) THÔ, chưa hiệu chỉnh."""
        torch = self.torch
        self.model.eval()
        cac_ids = [self.ma_hoa(v) for v in van_ban]
        thu_tu = np.argsort([len(x) for x in cac_ids])
        ra = np.zeros(len(cac_ids), dtype=np.float32)
        with torch.no_grad():
            for s in range(0, len(thu_tu), bs):
                idx = thu_tu[s:s + bs]
                ids, att = self.lo([cac_ids[i] for i in idx])
                with torch.autocast(self.thiet_bi.split(":")[0], dtype=torch.float16, enabled=self.thiet_bi != "cpu"):
                    lg = self.model(input_ids=ids, attention_mask=att).logits
                ra[idx] = torch.softmax(lg.float(), dim=-1)[:, 1].cpu().numpy()
        return ra


def huan_luyen(bo: Bo, mau: list[dict], so_epoch: int, bs: int = 8, tich_luy: int = 2, seed: int = SEED) -> dict:
    torch = bo.torch
    random.seed(seed)
    torch.manual_seed(seed)
    so_tang = bo.model.config.num_hidden_layers
    cho_hoc = []
    for ten, p in bo.model.named_parameters():
        hoc = ten.startswith("classifier") or any(f"encoder.layer.{i}." in ten for i in range(so_tang - SO_TANG_HUAN_LUYEN, so_tang))
        p.requires_grad = hoc
        if hoc:
            cho_hoc.append(p)
    opt = torch.optim.AdamW(cho_hoc, lr=TOC_DO_HOC, weight_decay=0.01)
    cac_ids = [bo.ma_hoa(m["text"]) for m in mau]
    y = np.array([m["y"] for m in mau])
    tong_buoc = max(1, (len(mau) * so_epoch) // (bs * tich_luy))
    sched = torch.optim.lr_scheduler.LambdaLR(opt, lambda s: min(1.0, (s + 1) / max(1, tong_buoc // 10)) * max(0.0, 1 - s / tong_buoc))
    trong_so = torch.tensor([1.0, 2.0], device=bo.thiet_bi)  # tin giả hiếm hơn nên tính nặng hơn
    dung_amp = bo.thiet_bi != "cpu"
    scaler = torch.amp.GradScaler(enabled=dung_amp)
    mat_mat, so_buoc, t0 = [], 0, time.time()
    for ep in range(so_epoch):
        bo.model.train()
        thu_tu = list(range(len(mau)))
        random.shuffle(thu_tu)
        for b in range(0, len(thu_tu), bs):
            idx = thu_tu[b:b + bs]
            ids, att = bo.lo([cac_ids[i] for i in idx])
            nhan = torch.tensor(y[idx], dtype=torch.long, device=bo.thiet_bi)
            with torch.autocast(bo.thiet_bi.split(":")[0], dtype=torch.float16, enabled=dung_amp):
                lg = bo.model(input_ids=ids, attention_mask=att).logits
            mat = torch.nn.functional.cross_entropy(lg.float(), nhan, weight=trong_so) / tich_luy
            scaler.scale(mat).backward()
            mat_mat.append(float(mat) * tich_luy)
            if (b // bs + 1) % tich_luy == 0:
                scaler.unscale_(opt)
                torch.nn.utils.clip_grad_norm_(cho_hoc, 1.0)
                scaler.step(opt)
                scaler.update()
                opt.zero_grad(set_to_none=True)
                sched.step()
                so_buoc += 1
        print(f"  epoch {ep + 1}/{so_epoch}: mất mát trung bình {np.mean(mat_mat[-max(1, len(thu_tu) // bs):]):.4f}, {time.time() - t0:.0f}s", flush=True)
    return {"so_epoch": so_epoch, "so_buoc": so_buoc, "mat_mat_cuoi": float(np.mean(mat_mat[-20:])), "giay": round(time.time() - t0)}


# ---------------------------------------------------------------- hiệu chỉnh và đo
def logit(p):
    p = np.clip(np.asarray(p, dtype=float), 1e-6, 1 - 1e-6)
    return np.log(p / (1 - p))


def hieu_chinh(p, ab):
    return 1.0 / (1.0 + np.exp(-(ab[0] * logit(p) + ab[1])))


def hieu_chuan_ung_vien(bo: Bo) -> dict:
    """Hai điểm vận hành trên dev ReINTEL (recall >= 0,90 tại tau1; precision >= 0,80 tại tau2) rồi ánh xạ sang tau1, tau2 của hệ thống."""
    from huan_luyen_tin_gia_v2 import anh_xa_hai_diem, diem_van_hanh

    dev = pd.read_csv(GOC / "data" / "split_tin_gia_v2" / "reintel_dev.csv")
    s = bo.du_doan(dev.text.astype(str).tolist())
    s1, s2 = diem_van_hanh(dev.label.values.astype(int), s)
    a, b = anh_xa_hai_diem(s1, s2)
    return {"platt_tin_gia": [a, b], "tau1_he_thong": TAU1, "tau2_he_thong": TAU2, "diem_tho_tai_tau1": s1, "diem_tho_tai_tau2": s2}


def ece(y, c, so_ngan: int = 10) -> float:
    y, c = np.asarray(y).astype(int), np.asarray(c, dtype=float)
    ngan = np.minimum((c * so_ngan).astype(int), so_ngan - 1)
    return float(sum(abs(c[ngan == k].mean() - y[ngan == k].mean()) * (ngan == k).mean() for k in range(so_ngan) if (ngan == k).any()))


def do_tap(y, c) -> dict:
    from huan_luyen_tin_gia_v2 import do
    from sklearn.metrics import f1_score

    kq = do(y, c, TAU1, TAU2)
    kq["macro_f1_tau1"] = float(f1_score(np.asarray(y).astype(int), (np.asarray(c) >= TAU1).astype(int), average="macro", zero_division=0))
    kq["ece"] = ece(y, c)
    return kq


def danh_gia(bo: Bo, hieu_chuan: tuple[float, float], tap: dict) -> dict:
    return {ten: do_tap(y, hieu_chinh(bo.du_doan(vb), hieu_chuan)) for ten, (vb, y) in tap.items()}


def xet_dat(ung_vien: dict, dang_chay: dict, so_mau_hop_le: int) -> tuple[dict, bool]:
    u, d, t = ung_vien, dang_chay, TIEU_CHI
    c = {
        f"co_it_nhat_{TOI_THIEU_MAU_HOP_LE}_mau_hop_le": so_mau_hop_le >= TOI_THIEU_MAU_HOP_LE,
        "reintel_test_recall_tau1": u["reintel_test"]["recall_tau1"] >= d["reintel_test"]["recall_tau1"] - t["reintel_test_recall_tau1_khong_giam_qua"],
        "reintel_test_pr_auc": u["reintel_test"]["pr_auc"] >= d["reintel_test"]["pr_auc"] - t["reintel_test_pr_auc_khong_giam_qua"],
        "tin_chinh_thong_bi_gan_co_tau1": (u["tin_chinh_thong_test"]["bi_gan_co_tau1"]
                                           <= min(d["tin_chinh_thong_test"]["bi_gan_co_tau1"] + t["tin_chinh_thong_bi_gan_co_tau1_khong_tang_qua"],
                                                  t["tin_chinh_thong_bi_gan_co_tau1_toi_da"])),
        "thu_thach_recall_tau1": u["thu_thach"]["recall_tau1"] >= d["thu_thach"]["recall_tau1"] - t["thu_thach_recall_tau1_khong_giam_qua"],
    }
    return c, all(c.values())


# ---------------------------------------------------------------- chương trình chính
def chay(args) -> dict:
    import torch

    thiet_bi = "cuda" if torch.cuda.is_available() else "cpu"
    vao, ra = Path(args.du_lieu), Path(args.dau_ra)
    mau_moi, thong_ke = doc_dong_gop(vao / "du_lieu.jsonl")
    print(f"Đóng góp: {thong_ke}", flush=True)
    ten_goc = args.model_goc or ten_mo_hinh_dang_phuc_vu()
    thu_muc_goc = GOC / "models" / ten_goc
    if not thu_muc_goc.exists():
        raise SystemExit(f"Không thấy mô hình gốc: {thu_muc_goc}")
    ma = datetime.now().strftime("%Y%m%d%H%M%S")
    ten_ung_vien = f"deploy_fake_hlt_{ma}"
    thu_muc_ung_vien = GOC / "models" / ten_ung_vien
    tap = doc_tap_dong_bang()

    print(f"Thiết bị {thiet_bi}; mô hình gốc {ten_goc}; đánh giá bản đang chạy...", flush=True)
    dang_chay = Bo(thu_muc_goc, thiet_bi)
    hc_goc = doc_hieu_chuan(thu_muc_goc)
    kq_dang_chay = danh_gia(dang_chay, hc_goc, tap)
    del dang_chay
    if thiet_bi != "cpu":
        torch.cuda.empty_cache()

    mau_on = lay_mau_on_lai(args.so_reintel, args.so_tin, args.so_binh_luan)
    mau = mau_on + mau_moi * SO_LAN_LAP_MAU_MOI
    print(f"Huấn luyện: {len(mau_on)} mẫu ôn lại + {len(mau_moi)} mẫu mới x{SO_LAN_LAP_MAU_MOI}", flush=True)
    bo = Bo(thu_muc_goc, thiet_bi)
    tt = huan_luyen(bo, mau, args.epochs)
    hc = hieu_chuan_ung_vien(bo)
    kq_ung_vien = danh_gia(bo, tuple(hc["platt_tin_gia"]), tap)
    tieu_chi, dat = xet_dat(kq_ung_vien, kq_dang_chay, len(mau_moi))

    thu_muc_ung_vien.mkdir(parents=True, exist_ok=True)
    bo.model.save_pretrained(str(thu_muc_ung_vien), safe_serialization=True)
    bo.tok.save_pretrained(str(thu_muc_ung_vien))
    (thu_muc_ung_vien / "hieu_chuan.json").write_text(json.dumps(hc, indent=1), encoding="utf-8")

    rv, ru = kq_dang_chay["reintel_test"], kq_ung_vien["reintel_test"]
    ket_qua = {
        "model_path": f"models/{ten_ung_vien}",
        "passed": bool(dat),
        "evaluation": {
            "macro_f1": ru["macro_f1_tau1"], "recall_risk": ru["recall_tau1"], "ece": ru["ece"],
            "so_sanh_ban_dang_chay": {"macro_f1": rv["macro_f1_tau1"], "recall_risk": rv["recall_tau1"], "ece": rv["ece"]},
            "tap_danh_gia": "ReINTEL test (711), tin chính thống test (1.281), tập thử thách (38), đóng băng; hiệu chỉnh trên ReINTEL dev",
            "ung_vien": kq_ung_vien, "dang_chay": kq_dang_chay,
            "tieu_chi": tieu_chi, "dung_sai": TIEU_CHI,
            "mo_hinh_goc": ten_goc, "mau_dong_gop": thong_ke, "huan_luyen": tt, "mau_on_lai": len(mau_on),
            "pham_vi": "chỉ mô hình tin giả; mô hình độc hại không được huấn luyện lại",
        },
    }
    (ra / "ket_qua.json").write_text(json.dumps(ket_qua, ensure_ascii=False, indent=1), encoding="utf-8")
    return ket_qua


def main() -> None:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--du-lieu", required=True)
    ap.add_argument("--dau-ra", required=True)
    ap.add_argument("--dang-chay", default="", help="mã phiên bản đang chạy (chỉ để ghi nhật ký)")
    ap.add_argument("--model-goc", default=None, help="tên thư mục trong models (mặc định: mô hình đang phục vụ)")
    ap.add_argument("--epochs", type=int, default=2)
    ap.add_argument("--so-reintel", type=int, default=1200, help="số mẫu ReINTEL ôn lại (giữ toàn bộ tin giả)")
    ap.add_argument("--so-tin", type=int, default=300, help="số mẫu tin chính thống ôn lại")
    ap.add_argument("--so-binh-luan", type=int, default=800, help="số bình luận đời thường (không phải tin giả) ôn lại")
    args = ap.parse_args()
    Path(args.dau_ra).mkdir(parents=True, exist_ok=True)
    t0 = time.time()
    kq = chay(args)
    print(f"Xong sau {time.time() - t0:.0f}s: đạt={kq['passed']}; macro_f1={kq['evaluation']['macro_f1']:.3f}; "
          f"recall={kq['evaluation']['recall_risk']:.3f}; ứng viên {kq['model_path']}", flush=True)


if __name__ == "__main__":
    main()

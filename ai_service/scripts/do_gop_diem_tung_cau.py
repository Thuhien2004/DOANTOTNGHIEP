"""Đo các cách gộp điểm tin giả theo TỪNG CÂU cho văn bản nửa thật nửa giả (và báo nhầm trên bài báo chính thống dài).

Vấn đề: mô hình chấm cả đoạn một lần nên câu bịa bị pha loãng bởi các câu thật xung quanh (đoạn thử nghiệm nửa thật nửa giả chỉ ra mức Trung bình).
Cách gộp so sánh (p = điểm sau ánh xạ, cùng ngưỡng tau1, tau2 của hệ thống):
  D   chỉ điểm cả đoạn (hiện tại)
  A1  max(điểm đoạn, điểm câu cao nhất)
  A2  như A1 nhưng chỉ khi điểm đoạn đã đạt tau1 (câu lẻ không tự nâng một đoạn sạch)
  A3  như A1 nhưng chỉ khi có ít nhất một câu đạt tau2 và ít nhất hai câu đạt tau1 (đoạn sạch có một câu nhiễu thì không nâng)
Bộ đo: đoạn nửa thật nửa giả, toàn thật và toàn giả ghép từ tập thử thách 38 câu (câu viết tay, KHÔNG nằm trong huấn luyện), và bài báo chính thống thật
đã thu thập (đo nguy cơ báo nhầm khi nhiều câu).

Chạy (trong ai_service; dùng GPU nếu có, nên chạy khi không huấn luyện): python scripts/do_gop_diem_tung_cau.py [--ten deploy_fake_v2]
"""
import argparse
import json
import random
import sys
from pathlib import Path

import numpy as np
import pandas as pd

GOC = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(GOC / "ai_service"))
TAU1, TAU2 = 0.06, 0.68
TU_TOI_THIEU = 5


def sigmoid_logit(p, a, b):
    p = np.clip(np.asarray(p, dtype=float), 1e-6, 1 - 1e-6)
    return 1.0 / (1.0 + np.exp(-(a * np.log(p / (1 - p)) + b)))


def gop_diem(diem_doan: float, diem_cau: list[float], cach: str, tau1: float = TAU1, tau2: float = TAU2) -> float:
    """Điểm tin giả sau khi gộp theo `cach` (D, A1, A2, A3)."""
    if not diem_cau or cach == "D":
        return diem_doan
    cao_nhat = max(diem_cau)
    if cach == "A1":
        return max(diem_doan, cao_nhat)
    if cach == "A2":
        return max(diem_doan, cao_nhat) if diem_doan >= tau1 else diem_doan
    if cach == "A3":
        co = sum(d >= tau1 for d in diem_cau) >= 2 and sum(d >= tau2 for d in diem_cau) >= 1
        return max(diem_doan, cao_nhat) if co else diem_doan
    raise ValueError(cach)


def muc(p: float, tau1: float = TAU1, tau2: float = TAU2) -> str:
    return "LOW" if p < tau1 else ("MEDIUM" if p < tau2 else "HIGH")


def main() -> None:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--ten", default="deploy_fake_v2")
    ap.add_argument("--so-bai", type=int, default=915)
    a = ap.parse_args()

    from app.engine.bang_chung import _tach_cau
    from app.engine.phobert import PhoBERTClassifier

    thu_muc = GOC / "models" / a.ten
    ab = json.loads((thu_muc / "hieu_chuan.json").read_text(encoding="utf-8"))["platt_tin_gia"]
    import torch
    mo_hinh = PhoBERTClassifier(str(thu_muc), "cuda" if torch.cuda.is_available() else "cpu")
    cache: dict[str, float] = {}

    def diem(van_ban: str) -> float:
        if van_ban not in cache:
            cache[van_ban] = float(sigmoid_logit(mo_hinh.xac_suat(van_ban)[1], *ab))
        return cache[van_ban]

    def cac_cau(van_ban: str) -> list[str]:
        return [c for c in _tach_cau(van_ban) if len(c.split()) >= TU_TOI_THIEU]

    tt = pd.read_csv(GOC / "data" / "tong_hop" / "tap_thu_thach_tin_gia.csv")
    that = tt[(tt.label == 0) & ~tt.ma.isin(["C4", "C5"])].text.tolist()  # bỏ hai câu chửi bới (việc của nhánh độc hại)
    gia = tt[tt.label == 1].text.tolist()
    rng = random.Random(11)

    def ghep(n_that: int, n_gia: int) -> str:
        cau = rng.sample(that, n_that) + rng.sample(gia, n_gia)
        rng.shuffle(cau)
        return " ".join(cau)

    bo = {"nua_that_nua_gia (1 giả + 2 đến 3 thật)": [ghep(rng.randint(2, 3), 1) for _ in range(75)],
          "nua_that_nua_gia (2 giả + 2 thật)": [ghep(2, 2) for _ in range(75)],
          "toan_that (3 đến 4 câu)": [ghep(rng.randint(3, 4), 0) for _ in range(100)],
          "toan_gia (2 câu)": [ghep(0, 2) for _ in range(50)]}
    kho = [json.loads(d) for d in (GOC / "data" / "nguon_ngoai" / "corpus.jsonl").read_text(encoding="utf-8").splitlines() if d.strip()]
    bai = [b["text"][:4000] for b in kho if b.get("loai") == "CHINH_THONG"][:a.so_bai]
    bo[f"bai_bao_chinh_thong_that (n={len(bai)})"] = bai

    cach = ["D", "A1", "A2", "A3"]
    ket_qua = {}
    print(f"{'bộ đo':46s} {'n':>5s} | " + " | ".join(f"{c}: LOW/MED/HIGH %" for c in cach))
    for ten, ds in bo.items():
        ra = {c: {"LOW": 0, "MEDIUM": 0, "HIGH": 0} for c in cach}
        so_cau = []
        for van_ban in ds:
            cau = cac_cau(van_ban)
            so_cau.append(len(cau))
            d, dc = diem(van_ban), [diem(c) for c in cau]
            for c in cach:
                ra[c][muc(gop_diem(d, dc, c))] += 1
        n = len(ds)
        ket_qua[ten] = {c: {k: v / n for k, v in r.items()} for c, r in ra.items()} | {"so_cau_trung_binh": float(np.mean(so_cau))}
        print(f"{ten:46s} {n:5d} | " + " | ".join(f"{c}: {100 * ra[c]['LOW'] / n:3.0f}/{100 * ra[c]['MEDIUM'] / n:3.0f}/{100 * ra[c]['HIGH'] / n:3.0f}  "
                                                    for c in cach) + f" | câu/đoạn {np.mean(so_cau):.1f}", flush=True)
    (GOC / "results" / "gop_diem_tung_cau.json").write_text(json.dumps(ket_qua, ensure_ascii=False, indent=1), encoding="utf-8")


if __name__ == "__main__":
    main()

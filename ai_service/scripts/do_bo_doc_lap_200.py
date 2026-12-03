"""Dựng và đo bộ 200 mẫu ĐỘC LẬP (100 giả, 100 thật) để so sánh các mô hình tin giả trên dữ liệu chưa ai từng thấy.

Cách dựng (data/doc_lap_200/):
  - 100 mẫu THẬT: 80 đoạn mở đầu của bài báo/thông báo thật từ các nguồn MỚI thu thập sau khi huấn luyện (Báo Thái Nguyên, Nhân Dân, ĐHQGHN, ĐH Nông Lâm, ICTU,
    ĐH Khoa học: không nằm trong dữ liệu huấn luyện của bản cũ lẫn v2) và 20 câu đời thường viết tay.
  - 100 mẫu GIẢ: viết tay mới, 50 giọng giật gân và 50 giọng hành chính (đúng điểm yếu đã biết: câu bịa viết trung tính vẫn bị chấm thấp).
  - Mọi mẫu được kiểm tra KHÔNG trùng với dữ liệu huấn luyện, dev, test và tập thử thách (độ trùng cụm 6 từ).
Giới hạn: 100 mẫu giả do một người viết (không phải tin giả thu từ mạng) nên chỉ mô phỏng; 80 mẫu thật là văn phong báo chí/trường học, dễ với mọi mô hình học "giọng trang trọng là thật".

Chạy (trong ai_service; dùng GPU, mỗi lần nạp một mô hình ~1 GB):
    python scripts/do_bo_doc_lap_200.py --dung      dựng bộ dữ liệu (một lần, rồi đóng băng)
    python scripts/do_bo_doc_lap_200.py --do        đo các mô hình (mặc định: bản cũ deploy_fake và v2 deploy_fake_v2)"""
import argparse
import hashlib
import json
import math
import random
import re
import sys
from pathlib import Path

import numpy as np
import pandas as pd

GOC = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(GOC / "ai_service"))
sys.path.insert(0, str(Path(__file__).resolve().parent))

THU_MUC = GOC / "data" / "doc_lap_200"
TEP_BO = THU_MUC / "bo_200_doc_lap.csv"
SEED = 2026
SO_BAI_THAT = {"baothainguyen": 28, "nhandan": 14, "vnu": 12, "tuaf": 12, "ictu": 8, "tnus": 6}
TU_TOI_THIEU, TU_TOI_DA = 25, 90
CUM = 6
NGUONG_TRUNG = 0.5  # độ bao hàm cụm 6 từ tối đa so với dữ liệu đã dùng


def chuan(s: str) -> list[str]:
    return re.findall(r"\w+", s.lower())


def cum_tu(s: str) -> set[int]:
    t = chuan(s)
    return {int(hashlib.md5(" ".join(t[i:i + CUM]).encode()).hexdigest()[:12], 16) for i in range(max(0, len(t) - CUM + 1))}


def do_dai_tu(s: str) -> int:
    return len(s.split())


def doan_dau(van_ban: str) -> str | None:
    """Đoạn mở đầu 25-90 từ: ghép các dòng liên tiếp cho đủ dài, cắt ở ranh giới câu nếu quá dài."""
    dong = [d.strip() for d in van_ban.split("\n") if d.strip()]
    for i in range(len(dong)):
        gop, j = [], i
        while j < len(dong) and do_dai_tu(" ".join(gop)) < TU_TOI_THIEU:
            gop.append(dong[j])
            j += 1
        s = " ".join(gop)
        if do_dai_tu(s) < TU_TOI_THIEU:
            return None
        if do_dai_tu(s) > TU_TOI_DA:
            cac_cau = re.split(r"(?<=[.!?])\s+", s)
            cat = ""
            for c in cac_cau:
                if do_dai_tu(cat + " " + c) > TU_TOI_DA:
                    break
                cat = (cat + " " + c).strip()
            s = cat
        if TU_TOI_THIEU <= do_dai_tu(s) <= TU_TOI_DA and not s.isupper():
            return s
    return None


def doc_du_lieu_da_dung() -> set[int]:
    cum: set[int] = set()
    for tep in list((GOC / "data" / "split_tin_gia_v2").glob("*.csv")) + list((GOC / "data" / "split_v2").glob("*.csv")) + list((GOC / "data" / "tong_hop").glob("*.csv")):
        d = pd.read_csv(tep)
        for t in d["text"].dropna().tolist():
            cum |= cum_tu(t)
    return cum


def dung() -> None:
    rng = random.Random(SEED)
    da_dung = doc_du_lieu_da_dung()
    hang = []
    for tep, label, nguon in ((THU_MUC / "tin_gia_viet_tay.txt", 1, "viet_tay_gia"), (THU_MUC / "tin_that_doi_thuong.txt", 0, "viet_tay_that")):
        for dong in tep.read_text(encoding="utf-8").splitlines():
            if dong.strip():
                kieu, van_ban = dong.split("|", 1)
                hang.append({"text": van_ban.strip(), "label": label, "kieu": kieu, "nguon": nguon})
    bai = {}
    for dong in (GOC / "data" / "nguon_ngoai" / "corpus.jsonl").read_text(encoding="utf-8").splitlines():
        b = json.loads(dong)
        if b.get("source_id") in SO_BAI_THAT and b["loai"] == "CHINH_THONG":
            bai.setdefault(b["source_id"], []).append(b)
    for sid, so in SO_BAI_THAT.items():
        ds = bai.get(sid, [])
        rng.shuffle(ds)
        lay = 0
        for b in ds:
            d = doan_dau(b["text"])
            if d and lay < so:
                hang.append({"text": d, "label": 0, "kieu": "bai_bao_truong" if sid in ("vnu", "tuaf", "ictu", "tnus") else "bai_bao", "nguon": sid})
                lay += 1
        if lay < so:
            print(f"  ! {sid}: chỉ lấy được {lay}/{so}")
    df = pd.DataFrame(hang)
    # kiểm tra trùng với dữ liệu đã dùng và trùng nội bộ
    df["trung_du_lieu_cu"] = [len(cum_tu(t) & da_dung) / max(1, len(cum_tu(t))) for t in df.text]
    loai = df[df.trung_du_lieu_cu >= NGUONG_TRUNG]
    if len(loai):
        print("Loại vì trùng dữ liệu đã dùng:", len(loai))
    df = df[df.trung_du_lieu_cu < NGUONG_TRUNG].drop_duplicates("text").reset_index(drop=True)
    df.insert(0, "id", [f"D{i + 1:03d}" for i in range(len(df))])
    df.to_csv(TEP_BO, index=False, encoding="utf-8")
    print(df.groupby(["label", "kieu"]).size().to_string())
    print(f"Đã ghi {len(df)} mẫu vào {TEP_BO}; độ trùng cụm {CUM} từ lớn nhất với dữ liệu đã dùng: {df.trung_du_lieu_cu.max():.2f}")


def wilson(k: int, n: int, z: float = 1.96) -> tuple[float, float]:
    if n == 0:
        return 0.0, 0.0
    p = k / n
    mau = 1 + z * z / n
    tam = (p + z * z / (2 * n)) / mau
    bien = z * math.sqrt(p * (1 - p) / n + z * z / (4 * n * n)) / mau
    return tam - bien, tam + bien


def do_mo_hinh(ten: str, df: pd.DataFrame) -> dict:
    import hau_truong_huan_luyen as hlt
    import torch
    from sklearn.metrics import average_precision_score, roc_auc_score

    thu_muc = GOC / "models" / ten
    bo = hlt.Bo(thu_muc, "cuda" if torch.cuda.is_available() else "cpu")
    c = hlt.hieu_chinh(bo.du_doan(df.text.tolist()), hlt.doc_hieu_chuan(thu_muc))
    y = df.label.values
    kq = {"auc": float(roc_auc_score(y, c)), "pr_auc": float(average_precision_score(y, c)), "diem": c.tolist()}
    for ten_nguong, t in (("tau1", hlt.TAU1), ("tau2", hlt.TAU2)):
        co = c >= t
        kq[f"gia_bi_bat_{ten_nguong}"] = {"k": int((co & (y == 1)).sum()), "n": int((y == 1).sum())}
        kq[f"that_bi_bao_nham_{ten_nguong}"] = {"k": int((co & (y == 0)).sum()), "n": int((y == 0).sum())}
        for nhom, loc in df.groupby("kieu").groups.items():
            idx = np.array(list(loc))
            ten_khoa = f"{nhom}_{ten_nguong}"
            kq[ten_khoa] = {"k": int(co[idx].sum()), "n": int(len(idx))}
    return kq


def do(cac_mo_hinh: list[str]) -> None:
    df = pd.read_csv(TEP_BO)
    ket_qua = {m: do_mo_hinh(m, df) for m in cac_mo_hinh}
    ra = {"so_mau": int(len(df)), "mo_hinh": {m: {k: v for k, v in r.items() if k != "diem"} for m, r in ket_qua.items()}}
    (GOC / "results" / "doc_lap_200_bao_cao.json").write_text(json.dumps(ra, ensure_ascii=False, indent=1), encoding="utf-8")
    pd.DataFrame({"id": df.id, "label": df.label, "kieu": df.kieu, **{f"p_{m}": r["diem"] for m, r in ket_qua.items()}}).to_csv(
        GOC / "results" / "doc_lap_200_diem.csv", index=False, encoding="utf-8")

    def dong(k):
        a, b = wilson(k["k"], k["n"])
        return f"{k['k']:3}/{k['n']:<3} = {100 * k['k'] / max(1, k['n']):5.1f}%  (95%: {100 * a:4.1f}-{100 * b:4.1f}%)"

    print(f"{len(df)} mẫu: {int((df.label == 1).sum())} giả, {int((df.label == 0).sum())} thật\n")
    for m, r in ket_qua.items():
        print(f"== {m}: AUC {r['auc']:.3f}, PR-AUC {r['pr_auc']:.3f}")
        for t in ("tau1", "tau2"):
            print(f"  [{t}] tin giả bị bắt      : {dong(r[f'gia_bi_bat_{t}'])}")
            for kieu in ("giat_gan", "hanh_chinh"):
                print(f"        - {kieu:14}: {dong(r[f'{kieu}_{t}'])}")
            print(f"  [{t}] tin thật báo nhầm    : {dong(r[f'that_bi_bao_nham_{t}'])}")
            for kieu in ("bai_bao", "bai_bao_truong", "doi_thuong"):
                print(f"        - {kieu:14}: {dong(r[f'{kieu}_{t}'])}")


def main() -> None:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--dung", action="store_true")
    ap.add_argument("--do", action="store_true")
    ap.add_argument("--mo-hinh", nargs="+", default=["deploy_fake", "deploy_fake_v2"])
    a = ap.parse_args()
    if a.dung:
        dung()
    if a.do:
        do(a.mo_hinh)


if __name__ == "__main__":
    main()

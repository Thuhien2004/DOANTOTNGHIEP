"""Dựng từ điển khôi phục dấu từ ViFactCheck (cột Statement, Context).

Chạy (trong thư mục backend):
    python scripts/xay_tu_dien_dau.py            ghi app/resources/phuc_hoi_dau.json (train + dev + test)
    python scripts/xay_tu_dien_dau.py --danh-gia dựng từ train, đo độ chính xác trên dev (không ghi tệp)
"""
import argparse
import json
import re
import sys
import unicodedata
from collections import Counter, defaultdict
from pathlib import Path

import pandas as pd

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from app.services.phuc_hoi_dau import DUONG_DAN_MAC_DINH, TU, TuDien, bo_dau, khoi_phuc  # noqa: E402

DU_LIEU = Path(__file__).resolve().parents[2] / "data" / "raw" / "vifactcheck_data"
TAN_SUAT_TOI_THIEU = 2
TACH_CAU = re.compile(r"(?<=[.!?])\s+|\n")


def doc_cau(tep: list[str]):
    for t in tep:
        d = pd.read_csv(DU_LIEU / f"{t}.csv", usecols=["Statement", "Context"])
        for cot in ("Statement", "Context"):
            for van_ban in d[cot].dropna().unique():
                chuan = unicodedata.normalize("NFC", str(van_ban)).lower()
                yield from (c for c in TACH_CAU.split(chuan) if c)


def dung(tep: list[str]) -> dict:
    don, doi = Counter(), Counter()
    for cau in doc_cau(tep):
        tu = TU.findall(cau)
        don.update(tu)
        doi.update(f"{a} {b}" for a, b in zip(tu, tu[1:], strict=False))
    dang: dict[str, dict[str, int]] = defaultdict(dict)
    for t, c in don.items():
        if c >= TAN_SUAT_TOI_THIEU:
            dang[bo_dau(t)][t] = c
    nhap_nhang = {k for k, v in dang.items() if len(v) > 1}
    giu = {p: c for p, c in doi.items()
           if c >= TAN_SUAT_TOI_THIEU and any(bo_dau(w) in nhap_nhang for w in p.split())}
    return {"forms": dang, "bi": giu, "total": sum(don.values())}


def danh_gia(tu_dien: TuDien, so_cau: int = 3000) -> None:
    dung_tu = tong_tu = dung_cau = 0
    cac_cau = [c for c in doc_cau(["dev"]) if 6 <= len(TU.findall(c)) <= 40][:so_cau]
    for cau in cac_cau:
        ra, _ = khoi_phuc(bo_dau(cau), tu_dien)
        a, b = TU.findall(cau), TU.findall(ra)
        dung_tu += sum(x == y for x, y in zip(a, b, strict=False))
        tong_tu += len(a)
        dung_cau += a == b
    print(f"Đánh giá trên {len(cac_cau)} câu của tập dev: đúng {dung_tu / tong_tu:.2%} số từ, "
          f"{dung_cau / len(cac_cau):.2%} số câu")


if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("--danh-gia", action="store_true")
    if ap.parse_args().danh_gia:
        danh_gia(TuDien(dung(["train"])))
    else:
        dl = dung(["train", "dev", "test"])
        DUONG_DAN_MAC_DINH.parent.mkdir(parents=True, exist_ok=True)
        DUONG_DAN_MAC_DINH.write_text(json.dumps(dl, ensure_ascii=False, separators=(",", ":")), encoding="utf-8")
        print(f"Đã ghi {DUONG_DAN_MAC_DINH} ({DUONG_DAN_MAC_DINH.stat().st_size / 1e6:.1f} MB), "
              f"{len(dl['forms'])} từ gốc, {len(dl['bi'])} bigram")

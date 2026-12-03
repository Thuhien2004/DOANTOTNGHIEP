"""Tìm nguyên nhân văn bản không phải tin giả bị xếp mức Trung bình/Cao.

Dùng lại ba loại mẫu thật của scripts/do_thoi_gian_phan_hoi.py, gọi thẳng Dịch vụ AI (cổng 8001, không ghi CSDL)
để lấy điểm từng nhánh. Kết quả: results/phan_tich_muc_trung_binh.json
"""
import json
import sys
import urllib.request
from collections import Counter
from pathlib import Path
from urllib.parse import urlparse

GOC = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(GOC / "scripts"))
sys.stdout.reconfigure(encoding="utf-8")
from do_thoi_gian_phan_hoi import tao_mau  # noqa: E402


def gui(vb):
    yc = urllib.request.Request("http://127.0.0.1:8001/ai/analyze", data=json.dumps({"text": vb}).encode(),
                                headers={"Content-Type": "application/json"})
    with urllib.request.urlopen(yc, timeout=180) as r:
        return json.load(r)


def nguyen_nhan(kq):
    d = kq["details"]
    t1 = d["tau1"]
    ds = []
    if d["p_toxic"] is not None and d["p_toxic"] >= t1:
        ds.append("nhánh độc hại")
    if d["p_fake"] is not None and d["p_fake"] >= t1:
        ds.append("điểm tin giả cả đoạn" if (d["p_fake_doan"] or 0) >= t1 else "điểm câu")
    if d["doi_chieu"]["trang_thai"] == "mâu thuẫn":
        ds.append("bằng chứng mâu thuẫn")
    if d["cau_chen_them"]:
        ds.append("luật câu chèn thêm")
    if kq["matched_rules"]:
        ds.append("luật mẫu")
    return " + ".join(ds) or "khác"


if __name__ == "__main__":
    hang = []
    for nhom, vb in tao_mau():
        if nhom.startswith("Đoạn bốn câu"):
            continue  # nhóm này có câu giả
        kq = gui(vb[:5000])
        d = kq["details"]
        hang.append({"loai": nhom, "text": vb, "muc": kq["risk_level"], "loai_nd": kq["content_type"],
                     "p_fake_raw": d["p_fake_raw"], "p_fake_doan": d["p_fake_doan"], "p_fake": d["p_fake"],
                     "p_cau_max": d["p_fake_cau_cao_nhat"], "p_toxic": d["p_toxic"],
                     "doi_chieu": d["doi_chieu"]["trang_thai"], "chen": d["cau_chen_them"],
                     "luat": [r["code"] for r in kq["matched_rules"]], "tau1": d["tau1"], "tau2": d["tau2"],
                     "nguyen_nhan": None if kq["risk_level"] == "LOW" else nguyen_nhan(kq),
                     "bang_chung": [urlparse(e["source"]).netloc for e in kq["evidence"]]})
    (GOC / "results" / "phan_tich_muc_trung_binh.json").write_text(json.dumps(hang, ensure_ascii=False, indent=1), encoding="utf-8")
    for n in dict.fromkeys(h["loai"] for h in hang):
        con = [h for h in hang if h["loai"] == n]
        co = [h for h in con if h["muc"] != "LOW"]
        print(f"\n== {n}: {len(co)}/{len(con)} khác mức Thấp; mức {dict(Counter(h['muc'] for h in con))}")
        print("  nguyên nhân:", dict(Counter(h["nguyen_nhan"] for h in co)))
        print("  đối chiếu (nhóm bị gắn cờ):", dict(Counter(h["doi_chieu"] for h in co)))
        for k in ("p_fake_doan", "p_toxic"):
            s = sorted(h[k] for h in con if h[k] is not None)
            print(f"  {k}: trung vị {s[len(s)//2]:.3f}, min {s[0]:.3f}, max {s[-1]:.3f}")
        for h in sorted(co, key=lambda h: -(h["p_fake"] or 0))[:5]:
            print(f"   [{h['muc']}] pF={h['p_fake']:.3f} (đoạn {h['p_fake_doan']:.3f}, câu max {h['p_cau_max']}) pT={h['p_toxic']:.3f} {h['doi_chieu']} {h['nguyen_nhan']} | {h['text'][:150]}")

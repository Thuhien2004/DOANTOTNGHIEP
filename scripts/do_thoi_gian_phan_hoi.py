"""Đo thời gian phản hồi của POST /api/analyze/text tại Backend: trung bình, trung vị, P95.

Chạy khi ba dịch vụ đang bật:  .venv\\Scripts\\python.exe scripts\\do_thoi_gian_phan_hoi.py
Gửi yêu cầu dạng khách (không đăng nhập) nên không lưu lịch sử vào CSDL. Gửi tuần tự, cách nhau 6,2 giây
vì Backend giới hạn 10 yêu cầu mỗi phút cho một địa chỉ IP. Kết quả: results/thoi_gian_phan_hoi.csv và .json
"""
import csv
import json
import random
import re
import sys
import time
import urllib.request
from datetime import datetime
from pathlib import Path

GOC = Path(__file__).resolve().parent.parent
URL = "http://127.0.0.1:8000/api/analyze/text"
MOI_NHOM = 30
GIAN_CACH = 6.2
sys.stdout.reconfigure(encoding="utf-8")
sys.path.insert(0, str(GOC / "ai_service" / "scripts"))
from tap_thu_thach_tin_gia import CAU  # noqa: E402  (bộ 38 câu thử thách)


def tao_mau():
    rd = random.Random(42)
    that = [t for ma, nhan, loai, t in CAU if nhan == 0 and "độc hại" not in loai]
    gia = [t for ma, nhan, loai, t in CAU if nhan == 1]
    with open(GOC / "data" / "doc_lap_200" / "bo_200_doc_lap.csv", encoding="utf-8-sig") as f:
        them = [r["text"] for r in csv.DictReader(f) if r["label"] == "0" and 40 <= len(r["text"]) <= 160]
    ngan = rd.sample(that + rd.sample(them, 20), MOI_NHOM)
    ba_cau = [" ".join(rd.sample(that, 3)) for _ in range(MOI_NHOM)]
    nua = []
    for _ in range(MOI_NHOM):
        a, b = rd.sample(that, 2)
        c, d = rd.sample(gia, 2)
        nua.append(" ".join([a, c, b, d]))
    bai = []
    with open(GOC / "data" / "nguon_ngoai" / "corpus.jsonl", encoding="utf-8") as f:
        for dong in f:
            r = json.loads(dong)
            if "tingia" not in r["url"] and "gia-that" not in r["url"] and len(r.get("text", "")) >= 1900:
                bai.append(r["text"])
    bai = [v[:1800][: max(v[:1800].rfind(". ") + 1, 1200)] for v in rd.sample(bai, MOI_NHOM)]
    mau = [(n, t) for n, ds in (("Một câu ngắn", ngan), ("Ba câu đời thường", ba_cau),
                                ("Đoạn bốn câu nửa thật nửa giả", nua), ("Bài báo khoảng 1.800 ký tự", bai)) for t in ds]
    rd.shuffle(mau)  # xen kẽ các loại để điều kiện máy ảnh hưởng đều
    return mau


def gui(van_ban):
    yc = urllib.request.Request(URL, data=json.dumps({"text": van_ban}).encode(), headers={"Content-Type": "application/json"})
    t0 = time.perf_counter()
    with urllib.request.urlopen(yc, timeout=120) as r:
        kq = json.load(r)
    return time.perf_counter() - t0, kq


def phan_vi(ds, p):
    s = sorted(ds)
    k = (len(s) - 1) * p
    i = int(k)
    return s[i] + (s[min(i + 1, len(s) - 1)] - s[i]) * (k - i)


def tom_tat(ds):
    return {"n": len(ds), "trung_binh": round(sum(ds) / len(ds), 2), "trung_vi": round(phan_vi(ds, .5), 2),
            "p95": round(phan_vi(ds, .95), 2), "nho_nhat": round(min(ds), 2), "lon_nhat": round(max(ds), 2)}


if __name__ == "__main__":
    mau = tao_mau()
    for t in (mau[0][1], mau[1][1]):  # làm nóng, không tính
        gui(t)
        time.sleep(GIAN_CACH)
    hang, loi, vi_du = [], 0, None
    for i, (nhom, vb) in enumerate(mau, 1):
        t0 = time.monotonic()
        try:
            giay, kq = gui(vb)
            hang.append({"thu_tu": i, "loai": nhom, "so_ky_tu": len(vb), "giay": round(giay, 3),
                         "muc": kq["risk_level"], "trang_thai": kq["result_status"]})
        except Exception as e:  # noqa: BLE001
            loi += 1
            print("lỗi", i, nhom, e, flush=True)
        if i % 20 == 0:
            print(f"{i}/{len(mau)}", flush=True)
        time.sleep(max(0, GIAN_CACH - (time.monotonic() - t0)))
    with open(GOC / "results" / "thoi_gian_phan_hoi.csv", "w", encoding="utf-8-sig", newline="") as f:
        w = csv.DictWriter(f, fieldnames=list(hang[0]))
        w.writeheader()
        w.writerows(hang)
    bc = {"ngay_do": datetime.now().isoformat(timespec="minutes"), "so_loi": loi, "tat_ca": tom_tat([h["giay"] for h in hang]), "theo_loai": {}}
    for n in dict.fromkeys(["Một câu ngắn", "Ba câu đời thường", "Đoạn bốn câu nửa thật nửa giả", "Bài báo khoảng 1.800 ký tự"]):
        con = [h for h in hang if h["loai"] == n]
        bc["theo_loai"][n] = {**tom_tat([h["giay"] for h in con]),
                              "muc": {m: sum(h["muc"] == m for h in con) for m in {h["muc"] for h in con}}}
    (GOC / "results" / "thoi_gian_phan_hoi.json").write_text(json.dumps(bc, ensure_ascii=False, indent=1), encoding="utf-8")
    print(json.dumps(bc, ensure_ascii=False, indent=1))

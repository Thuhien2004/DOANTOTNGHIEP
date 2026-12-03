"""Dựng 200 mẫu bổ sung cho mô hình tin giả (H03): 100 tin giả viết tay và 100 tin thật lấy từ nguồn chính thống.

Tin thật: đoạn mở đầu của bài đã thu thập từ các nguồn CHƯA dùng để huấn luyện (Báo Thái Nguyên, Nhân Dân, ĐHQGHN, ĐH Nông Lâm, ICTU, ĐH Khoa học,
ĐH Kỹ thuật Công nghiệp và trang tuyển sinh). Ưu tiên "mẫu khó": đoạn thật có chứa từ về học phí, quyết định, toàn bộ, tất cả, tăng, giảm... để mô hình
không học lối tắt "từ ngữ hành chính là tin giả" khi học 70 tin giả giọng hành chính.
Mọi mẫu đều được kiểm tra KHÔNG trùng dữ liệu huấn luyện, dev, test, tập thử thách và bộ đo độc lập 200 mẫu (bộ đo phải giữ nguyên để so sánh công bằng).

Chạy (trong ai_service):  python scripts/dung_mau_mo_rong_h03.py"""
import json
import random
import re
import sys
from pathlib import Path

import pandas as pd

GOC = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(Path(__file__).resolve().parent))
from do_bo_doc_lap_200 import cum_tu, doan_dau, doc_du_lieu_da_dung  # noqa: E402

THU_MUC = GOC / "data" / "mo_rong_h03"
SEED = 2027
NGUON_THAT = ("baothainguyen", "nhandan", "vnu", "tuaf", "ictu", "tnus", "tnut", "tnut_tuyensinh")
HO_SO = {"tnut": 25, "baothainguyen": 20, "tnut_tuyensinh": 10, "nhandan": 10, "vnu": 10, "tuaf": 10, "tnus": 6, "ictu": 5}  # chỉ tiêu mềm
SO_THAT = 100
SO_MAU_KHO = 50
TU_KHO = re.compile(r"học phí|quyết định|toàn bộ|tất cả|\bmọi\b|\btăng\b|\bgiảm\b|miễn|thu hồi|bắt buộc|\bcấm\b|phạt|nghỉ học|thôi học|học bổng|thông báo", re.I)
NGUONG_TRUNG_DU_LIEU = 0.5
NGUONG_TRUNG_BO_DO = 0.3


def doc_bo_do() -> list[set[int]]:
    d = pd.read_csv(GOC / "data" / "doc_lap_200" / "bo_200_doc_lap.csv")
    return [cum_tu(t) for t in d.text]


def tuong_dong(cum: set[int], kho: list[set[int]], nguong: float) -> bool:
    return bool(cum) and any(len(cum & k) / len(cum) >= nguong for k in kho)


def main() -> None:
    rng = random.Random(SEED)
    da_dung = doc_du_lieu_da_dung()
    bo_do = doc_bo_do()
    gia = []
    for dong in (THU_MUC / "tin_gia_moi.txt").read_text(encoding="utf-8").splitlines():
        if dong.strip():
            kieu, van_ban = dong.split("|", 1)
            gia.append({"text": van_ban.strip(), "label": 1, "kieu": kieu, "nguon": "viet_tay_gia"})
    gia_hop_le = []
    for g in gia:
        c = cum_tu(g["text"])
        if len(c & da_dung) / max(1, len(c)) >= NGUONG_TRUNG_DU_LIEU or tuong_dong(c, bo_do, NGUONG_TRUNG_BO_DO):
            print("  loại tin giả trùng:", g["text"][:70])
            continue
        gia_hop_le.append(g)
    cum_gia = [cum_tu(g["text"]) for g in gia_hop_le]

    ung_vien = {s: [] for s in NGUON_THAT}
    for dong in (GOC / "data" / "nguon_ngoai" / "corpus.jsonl").read_text(encoding="utf-8").splitlines():
        b = json.loads(dong)
        if b.get("source_id") in ung_vien and b["loai"] == "CHINH_THONG":
            d = doan_dau(b["text"])
            if d:
                c = cum_tu(d)
                if len(c & da_dung) / max(1, len(c)) < NGUONG_TRUNG_DU_LIEU and not tuong_dong(c, bo_do, NGUONG_TRUNG_BO_DO) and not tuong_dong(c, cum_gia, 0.3):
                    ung_vien[b["source_id"]].append({"text": d, "label": 0, "kieu": "that_kho" if TU_KHO.search(d) else "that_thuong", "nguon": b["source_id"]})
    for ds in ung_vien.values():
        rng.shuffle(ds)
    # chọn theo chỉ tiêu từng nguồn, ưu tiên mẫu khó trong mỗi nguồn; thiếu thì bù từ nguồn còn dư
    that, da_lay = [], set()
    for s, so in HO_SO.items():
        ds = sorted(ung_vien[s], key=lambda m: m["kieu"] != "that_kho")
        for m in ds[:so]:
            that.append(m)
            da_lay.add(m["text"])
    con_lai = [m for ds in ung_vien.values() for m in ds if m["text"] not in da_lay]
    rng.shuffle(con_lai)
    con_lai.sort(key=lambda m: m["kieu"] != "that_kho")
    for m in con_lai:
        if len(that) >= SO_THAT:
            break
        that.append(m)
    thay = set()
    that = [m for m in that if not (m["text"] in thay or thay.add(m["text"]))]  # bỏ đoạn trùng giữa các bài (vài trang dùng chung một thông báo)
    if len(that) < SO_THAT:  # nguồn nhỏ đã hết bài: lấy thêm đoạn THỨ HAI của các bài chưa dùng đoạn đầu (vẫn kiểm tra trùng)
        da_lay |= {m["text"] for m in that}
        them = []
        for dong in (GOC / "data" / "nguon_ngoai" / "corpus.jsonl").read_text(encoding="utf-8").splitlines():
            b = json.loads(dong)
            if b.get("source_id") in ung_vien and b["loai"] == "CHINH_THONG":
                dd = [x for x in b["text"].split(chr(10)) if x.strip()]
                d = doan_dau(chr(10).join(dd[2:])) if len(dd) > 3 else None
                if d and d not in da_lay:
                    c = cum_tu(d)
                    if len(c & da_dung) / max(1, len(c)) < NGUONG_TRUNG_DU_LIEU and not tuong_dong(c, bo_do, NGUONG_TRUNG_BO_DO) and not tuong_dong(c, cum_gia, 0.3):
                        them.append({"text": d, "label": 0, "kieu": "that_kho" if TU_KHO.search(d) else "that_thuong", "nguon": b["source_id"]})
        rng.shuffle(them)
        them.sort(key=lambda m: m["kieu"] != "that_kho")
        that += them[: SO_THAT - len(that)]
    that = that[:SO_THAT]
    df = pd.DataFrame(gia_hop_le + that).drop_duplicates("text").reset_index(drop=True)
    df.insert(0, "id", [f"M{i + 1:03d}" for i in range(len(df))])
    df.to_csv(THU_MUC / "mau_mo_rong_h03.csv", index=False, encoding="utf-8")
    with open(THU_MUC / "du_lieu.jsonl", "w", encoding="utf-8") as f:
        for _, r in df.iterrows():
            f.write(json.dumps({"id": r.id, "text": r.text, "label": "FAKE_NEWS" if r.label == 1 else "NONE", "type": "NEW_SAMPLE"}, ensure_ascii=False) + "\n")
    print(df.groupby(["label", "kieu"]).size().to_string())
    print(df[df.label == 0].groupby("nguon").size().to_string())
    print(f"Tổng {len(df)} mẫu ({int((df.label == 1).sum())} giả, {int((df.label == 0).sum())} thật) -> {THU_MUC / 'du_lieu.jsonl'}")


if __name__ == "__main__":
    main()

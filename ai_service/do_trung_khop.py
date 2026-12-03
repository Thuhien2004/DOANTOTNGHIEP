"""Đo độ trùng từ giữa nhận định và đoạn bằng chứng để chọn ngưỡng. Chạy tay, KHÔNG phải kết quả đánh giá."""
import re
from pathlib import Path

import pandas as pd
from app.config import get_settings
from app.engine.bang_chung import KhoBangChung

DUNG = {"là", "của", "và", "có", "các", "những", "một", "được", "trong", "với", "cho", "đã", "này", "để",
        "ở", "tại", "không", "khi", "từ", "theo", "như", "cũng", "người", "năm", "đó", "ra", "vào", "nhiều",
        "sẽ", "bị", "đang", "rằng", "thì", "mà", "hay", "hoặc"}


def tu(s):
    return {t for t in re.findall(r"\w+", s.lower()) if t not in DUNG}


def do_phu(cau, doan):
    a = tu(cau)
    return len(a & tu(doan)) / len(a) if a else 0.0


st = get_settings()
kho = KhoBangChung()
kho.nap(st)


def chay(cau):
    kq = kho.doi_chieu(cau)
    co = [b for b in kq["bang_chung"] if b.get("url")]
    phu = max((do_phu(b.get("don_vi", cau), b["doan"]) for b in co), default=None)
    return kq["trang_thai"], phu


print("=== Câu thử ===")
for c in ("Việt Nam là quốc gia nằm ở Đông Nam Á.",
          "Thủ đô của Việt Nam là thành phố Hồ Chí Minh.",
          "Hà Nội là thủ đô của Việt Nam.",
          "Trái đất quay quanh Mặt Trời."):
    tt, phu = chay(c)
    print(f"{c} -> {tt} | trùng từ: {None if phu is None else round(phu, 2)}")

print("\n=== Mẫu dev.csv (60 câu mỗi nhãn) ===")
df = pd.read_csv(Path(st.thu_muc_du_lieu_vfc()) / "dev.csv")
mau = pd.concat([g.sample(min(60, len(g)), random_state=0) for _, g in df.groupby("labels")])
hang = []
for _, r in mau.iterrows():
    tt, phu = chay(str(r["Statement"]))
    hang.append((int(r["labels"]), tt, phu))
b = pd.DataFrame(hang, columns=["nhan", "tt", "phu"])
print(b.groupby(["nhan", "tt"])["phu"].describe()[["count", "min", "25%", "50%", "75%"]].round(2))

print("\nTỷ lệ câu còn được đưa vào NLI (đã qua tau VÀ trùng từ >= ngưỡng), theo nhãn:")
print("ngưỡng | nhãn0 | nhãn1 | nhãn2")
for ng in (0.0, 0.3, 0.4, 0.5, 0.6, 0.7):
    dong = []
    for nhan in (0, 1, 2):
        g = b[b.nhan == nhan]
        giu = ((g.tt.isin(["phù hợp", "mâu thuẫn"])) & (g.phu.fillna(0) >= ng)).mean()
        dong.append(f"{giu:.2f}")
    print(f"{ng:>6} | " + " | ".join(dong))

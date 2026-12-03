"""Chẩn đoán bộ đối chiếu bằng chứng. Chạy tay; KHÔNG phải kết quả đánh giá để đưa vào báo cáo."""
import time
from pathlib import Path

import pandas as pd
from app.config import get_settings
from app.engine.bang_chung import KhoBangChung

st = get_settings()
kho = KhoBangChung()
kho.nap(st)


def in_chi_tiet(cau):
    t = time.time()
    kq = kho.doi_chieu(cau)
    print("\n>>", cau, f"({time.time() - t:.2f}s)")
    print("  trang_thai:", kq["trang_thai"], "| tau:", kq.get("tau"))
    for b in kq["bang_chung"]:
        print("  -", b["nhan"], "| ket_luan_nli:", b.get("ket_luan_nli"),
              "| diem BM25:", b.get("diem"), "| xac_suat:", b.get("xac_suat"))
        print("    ", b["doan"][:160].replace("\n", " "))


print("=== Phần 1: hai câu vừa thử ===")
in_chi_tiet("Việt Nam là quốc gia nằm ở Đông Nam Á.")
in_chi_tiet("Thủ đô của Việt Nam là thành phố Hồ Chí Minh.")

print("\n=== Phần 2: mẫu có nhãn từ dev.csv (chỉ kiểm tra chiều nhãn, có thể trùng chỉ mục) ===")
df = pd.read_csv(Path(st.thu_muc_du_lieu_vfc()) / "dev.csv")
print("Các cột:", list(df.columns))
cot_cau = next(c for c in df.columns if "statement" in c.lower())
cot_nhan = next(c for c in df.columns if c.lower() in ("label", "labels"))
print(df[cot_nhan].value_counts().to_dict())
mau = pd.concat([g.sample(min(10, len(g)), random_state=0) for _, g in df.groupby(cot_nhan)])
dong = []
for _, r in mau.iterrows():
    dong.append((r[cot_nhan], kho.doi_chieu(str(r[cot_cau]))["trang_thai"]))
print(pd.crosstab(pd.Series([d[0] for d in dong], name="nhãn dữ liệu"),
                  pd.Series([d[1] for d in dong], name="kết quả đối chiếu")))

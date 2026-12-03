# Mục 4.9.4, Cell 17: mô phỏng các vòng cập nhật có kiểm duyệt (V0 gốc, R1 đến R3 dữ liệu sạch, R4 dữ liệu nhiễu bị chặn, R5 dữ liệu sạch, hoàn tác).
# Cần GPU T4 và Cell 16 đã chạy (results/hlt_muc_cho_phep.json). Cần trong DOANTOTNGHIEP/code/: evalutil.py, evalutil3.py, hlt_du_lieu.py,
# hlt_phien_ban.py, hlt_danh_gia.py, hlt_mo_hinh.py, hlt_mo_phong.py. Ước tính 40 đến 60 phút; mỗi lần chạy phải dùng thư mục mô phỏng mới.
import os, sys, json, shutil, subprocess
subprocess.run([sys.executable, "-m", "pip", "-q", "install", "transformers", "pyvi"], check=True)
from google.colab import drive
if not os.path.exists("/content/drive/MyDrive"):
    drive.mount("/content/drive")
import numpy as np, pandas as pd, torch
BASE = "/content/drive/MyDrive/DOANTOTNGHIEP"; RES, S, CODE = f"{BASE}/results", f"{BASE}/data/split", f"{BASE}/code"
sys.path.append(CODE)
assert torch.cuda.is_available(), "Chưa bật GPU: Runtime > Change runtime type > T4 GPU"
import hlt_du_lieu as DL, hlt_phien_ban as PB, hlt_mo_hinh as MH, hlt_mo_phong as MP

SEED, TI_LE_NHIEU, SO_DOT = 42, 0.30, 4
THU_MUC = f"{BASE}/models/hlt_mo_phong"
assert not os.path.exists(THU_MUC), f"{THU_MUC} đã tồn tại: xóa hoặc đổi tên trước khi chạy lại"
CHO_PHEP = json.load(open(f"{RES}/hlt_muc_cho_phep.json"))
assert all(v > 0 for m in CHO_PHEP.values() for v in m.values()), "Có mức cho phép bằng 0: dừng và xem lại Cell 16"

# ---- 1) Dữ liệu: tập gốc 50% và bốn đợt 12,5% từ tập huấn luyện của 4.4 và 4.5; kiểm định và đóng băng giữ nguyên ----
DU_LIEU = {DL.TIN_GIA: ("reintel_train", "reintel_val", "reintel_golden"), DL.DOC_HAI: ("vihsd_train", "vihsd_dev", "vihsd_test")}
goc, dot, kd, db = {}, {}, {}, {}
for m, (a, b, c) in DU_LIEU.items():
    tr = pd.read_csv(f"{S}/{a}.csv")
    # Tin giả: theo thứ tự thời gian đăng (bài không có thời gian xếp trước), như cách chia thời gian ở 4.4; độc hại: xáo ngẫu nhiên.
    tr = tr.sort_values("timestamp_post", na_position="first", kind="stable") if "timestamp_post" in tr else tr.sample(frac=1, random_state=0)
    tr = tr[["text", "label"]].reset_index(drop=True)
    n0 = len(tr) // 2
    goc[m] = tr.iloc[:n0].reset_index(drop=True)
    cat = np.array_split(np.arange(n0, len(tr)), SO_DOT)
    dot[m] = [tr.iloc[i].reset_index(drop=True) for i in cat]
    kd[m], db[m] = pd.read_csv(f"{S}/{b}.csv")[["text", "label"]], pd.read_csv(f"{S}/{c}.csv")[["text", "label"]]
    print(m, "gốc", len(goc[m]), "| các đợt", [len(x) for x in dot[m]], "| kiểm định", len(kd[m]), "| đóng băng", len(db[m]))
assert len(db[DL.TIN_GIA]) == 590 and len(db[DL.DOC_HAI]) == 5701

NHAN = {DL.TIN_GIA: {1: "FAKE_NEWS", 0: "NOT_FAKE"}, DL.DOC_HAI: {0: "NOT_TOXIC", 1: "OFFENSIVE", 2: "HATE"}}
NUM_LOP = {DL.TIN_GIA: 2, DL.DOC_HAI: 3}
rng = np.random.default_rng(SEED)

def lat_nhan(y, so_lop, ti_le):
    """Đổi nhãn của một tỷ lệ mẫu sang một nhãn KHÁC (mô phỏng người đóng góp sai hoặc phá hoại)."""
    y = np.array(y).copy(); i = rng.choice(len(y), int(round(ti_le * len(y))), replace=False)
    y[i] = (y[i] + rng.integers(1, so_lop, len(i))) % so_lop
    return y

def dong_gop_dot(kho, d, nhieu=False):
    """Gửi và duyệt (chấp nhận) các mẫu của đợt `d` ({mô hình: DataFrame}). Trả về số nhãn bị lật."""
    so_lat = 0
    for m, df in d.items():
        y = lat_nhan(df.label.values, NUM_LOP[m], TI_LE_NHIEU) if nhieu else df.label.values
        so_lat += int((y != df.label.values).sum())
        for t, nh in zip(df.text, y):
            kho.duyet_dong_gop(kho.them_dong_gop(2, "NEW_SAMPLE", t, NHAN[m][int(nh)]), True, QT)
    return so_lat
QT = MP.QUAN_TRI

# ---- 2) Khởi tạo và phiên bản gốc V0 ----
DB_TAM = "/content/hlt_kho.sqlite"
if os.path.exists(DB_TAM): os.remove(DB_TAM)
kho = PB.KhoPhienBan(DB_TAM)
ht = MH.HauTruongPhoBERT(so_epoch_goc=5, so_epoch_tiep=2)
mp = MP.MoPhong(kho, ht, THU_MUC, kd, db, CHO_PHEP, seed=SEED, ti_le_replay=1.0)
do0 = mp.khoi_tao_phien_ban_goc(goc)
print("V0:", json.dumps({m: {k: round(v, 4) for k, v in d.items()} for m, d in do0.items()}))

# ---- 3) Các vòng ----
ket_qua, bang_loc, bang_cong = [], [], []
def chay(ten, ma, dot_idx, nhieu=False, them=None):
    so_lat = dong_gop_dot(kho, {m: dot[m][dot_idx] for m in dot}, nhieu)
    if them: them()
    r = mp.vong(ten, ma)
    ket_qua.append(r)
    for m in MP.MO_HINH:
        bang_loc.append({"Vòng": ten, "Mô hình": m, "Số mẫu giữ": r.so_mau_moi[m], **dict(r.loc[m])})
    ct = (r.danh_gia or {}).get("chi_tiet", {})
    for m in ct:
        for k, v in ct[m].items():
            bang_cong.append({"Vòng": ten, "Mô hình": m, "Tiêu chí": k, "Ứng viên": round(v["ung_vien"], 4), "Đang chạy": round(v["dang_chay"], 4),
                              "Chênh": round(v["chenh_lech"], 4), "Cho phép": round(v["cho_phep"], 4), "Đạt": v["dat"]})
    print(f"\n{ten} → {ma}: nhãn lật {so_lat} | huấn luyện lại {r.mo_hinh_huan_luyen} | đạt = {r.dat} | {r.ket_qua_trien_khai} | "
          f"email/số điện thoại bị loại {r.so_email_sdt}")
    return r

def them_tinh_huong():
    """Các đóng góp đặc biệt của vòng R1: trùng tập huấn luyện, trùng tập đóng băng, đề xuất luật, đang chờ, bị từ chối, có email và số điện thoại."""
    t_tg, t_dh = goc[DL.TIN_GIA].text[0], goc[DL.DOC_HAI].text[0]
    kho.duyet_dong_gop(kho.them_dong_gop(2, "NEW_SAMPLE", t_tg, "FAKE_NEWS"), True, QT)
    kho.duyet_dong_gop(kho.them_dong_gop(2, "NEW_SAMPLE", db[DL.TIN_GIA].text[0], "FAKE_NEWS"), True, QT)
    kho.duyet_dong_gop(kho.them_dong_gop(2, "NEW_SAMPLE", db[DL.DOC_HAI].text[0], "HATE"), True, QT)
    kho.duyet_dong_gop(kho.them_dong_gop(2, "NEW_SAMPLE", t_dh, "OFFENSIVE"), True, QT)
    kho.duyet_dong_gop(kho.them_dong_gop(2, "RULE_PROPOSAL", "bổ sung luật nhận diện mẫu câu", "FAKE_NEWS"), True, QT)
    kho.duyet_dong_gop(kho.them_dong_gop(2, "NEW_SAMPLE", "Liên hệ ngay 0912 345 678 hoặc abc@example.com để nhận hàng", "NOT_FAKE"), True, QT)
    kho.them_dong_gop(3, "NEW_SAMPLE", "đóng góp đang chờ duyệt", "NOT_FAKE")
    kho.duyet_dong_gop(kho.them_dong_gop(3, "NEW_SAMPLE", "đóng góp bị từ chối", "NOT_FAKE"), False, QT, "nhãn không đúng")

chay("R1", "V1", 0, them=them_tinh_huong)
chay("R2", "V2", 1)
chay("R3", "V3", 2)
chay("R4 (nhiễu)", "V4", 3, nhieu=True)
chay("R5", "V5", 3)            # cùng văn bản của đợt 4 nhưng nhãn đúng; V4 bị chặn nên các mẫu này chưa nằm trong tập huấn luyện

# ---- 4) Hoàn tác ----
truoc = kho.phien_ban_dang_chay()["version_code"]
h = mp.hoan_tac()
print(f"\nHoàn tác: {truoc} → {h['phien_ban']}")
khop = all(abs(h["do_da_luu"][m][k] - h["do_do_lai"][m][k]) < 1e-3 for m in h["do_da_luu"] for k in ("macro_f1", "recall", "ece"))
print("Số đo nạp lại khớp số đã lưu (sai lệch < 0,001):", khop)

# ---- 5) Bảng kết quả ----
pd.set_option("display.width", 220, "display.max_columns", 30)
print("\n== Lọc đóng góp theo vòng =="); bl = pd.DataFrame(bang_loc).fillna(0); print(bl.to_string(index=False))
print("\n== Tiêu chí chấp nhận theo vòng =="); bc = pd.DataFrame(bang_cong); print(bc.to_string(index=False))
bm = []
for r in ket_qua:
    for m, d in r.do.items():
        bm.append({"Vòng": r.ten, "Phiên bản": r.ma_phien_ban, "Mô hình": m, **{k: round(d[k], 4) for k in ("macro_f1", "recall", "ece")}, "Quyết định": r.ket_qua_trien_khai})
bm = pd.DataFrame([{"Vòng": "V0", "Phiên bản": "V0", "Mô hình": m, **{k: round(d[k], 4) for k in ("macro_f1", "recall", "ece")}, "Quyết định": "đã triển khai"} for m, d in do0.items()] + bm)
print("\n== Số đo trên tập đóng băng theo phiên bản =="); print(bm.to_string(index=False))
print("\n== Phiên bản =="); print(kho.danh_sach_phien_ban().to_string(index=False))
print("\n== Lịch sử triển khai =="); print(kho.lich_su_trien_khai().to_string(index=False))
bl.to_csv(f"{RES}/hlt_mo_phong_loc.csv", index=False); bc.to_csv(f"{RES}/hlt_mo_phong_tieu_chi.csv", index=False); bm.to_csv(f"{RES}/hlt_mo_phong_so_do.csv", index=False)
kho.db.commit(); shutil.copy(DB_TAM, f"{RES}/hlt_kho.sqlite")
print("\nĐã lưu bảng vào results/hlt_mo_phong_*.csv và cơ sở dữ liệu vào results/hlt_kho.sqlite")

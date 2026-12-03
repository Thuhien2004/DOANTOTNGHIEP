"""Kiểm thử luồng một vòng cập nhật với hậu trường giả (TF-IDF + hồi quy logistic), chạy trên CPU."""
import os, pickle, shutil, tempfile
import numpy as np, pandas as pd
from sklearn.feature_extraction.text import TfidfVectorizer
from sklearn.linear_model import LogisticRegression
from hlt_phien_ban import KhoPhienBan
from hlt_mo_phong import MoPhong, MO_HINH

SO_LOP = {"tin_gia": 2, "doc_hai": 3}
class HauTruongGia:
    def ma_hoa(self, v): return list(map(str, v))
    def huan_luyen(self, mh, nguon, ma, nhan, ma_kd, y_kd, seed, dich):
        os.makedirs(dich, exist_ok=True)
        ma, nhan = list(ma), list(nhan)
        if nguon:                                   # "huấn luyện tiếp": gộp thêm tập huấn luyện cũ đã lưu
            c = pickle.load(open(f"{nguon}/m.pkl", "rb")); ma, nhan = c["ma"] + ma, c["nhan"] + nhan
        vec = TfidfVectorizer().fit(ma); clf = LogisticRegression(max_iter=300).fit(vec.transform(ma), nhan)
        pickle.dump({"vec": vec, "clf": clf, "ma": ma, "nhan": nhan}, open(f"{dich}/m.pkl", "wb")); return {}
    def du_doan(self, thu_muc, ma):
        c = pickle.load(open(f"{thu_muc}/m.pkl", "rb")); p = c["clf"].predict_proba(c["vec"].transform(ma))
        out = np.zeros((len(ma), int(max(c["clf"].classes_)) + 1)); out[:, c["clf"].classes_] = p; return out

def tao(n, mh, rng, tien_to):
    k = SO_LOP[mh]; y = rng.integers(0, k, n)
    t = [f"{tien_to}{i} " + " ".join(rng.choice([f"w{c}{j}" for j in range(6)], 6)) + " chung" for i, c in enumerate(y)]
    return pd.DataFrame({"text": t, "label": y})

def main():
    rng = np.random.default_rng(0); tmp = tempfile.mkdtemp()
    try:
        tap = {m: tao(300, m, rng, f"a{m[0]}") for m in MO_HINH}
        kd = {m: tao(100, m, rng, f"k{m[0]}") for m in MO_HINH}
        db = {m: tao(100, m, rng, f"d{m[0]}") for m in MO_HINH}
        cp = {m: {"macro_f1": 0.5, "recall": 0.5, "ece": 0.5} for m in MO_HINH}
        kho = KhoPhienBan(); mp = MoPhong(kho, HauTruongGia(), tmp, kd, db, cp)
        mp.khoi_tao_phien_ban_goc(tap)
        assert kho.phien_ban_dang_chay()["version_code"] == "V0"
        # vòng 1: 20 mẫu tin giả sạch + 1 đóng góp trùng tập đóng băng; mô hình độc hại không có dữ liệu mới
        moi = tao(20, "tin_gia", rng, "n1")
        for t, y in zip(moi.text, moi.label):
            kho.duyet_dong_gop(kho.them_dong_gop(2, "NEW_SAMPLE", t, "FAKE_NEWS" if y else "NOT_FAKE"), True, 1)
        kho.duyet_dong_gop(kho.them_dong_gop(2, "NEW_SAMPLE", db["tin_gia"].text[0], "FAKE_NEWS"), True, 1)
        r1 = mp.vong("R1", "V1")
        assert r1.mo_hinh_huan_luyen == ["tin_gia"] and r1.so_mau_moi == {"tin_gia": 20, "doc_hai": 0}
        assert r1.loc["tin_gia"]["trùng tập đóng băng"] == 1
        assert r1.dat is False or kho.phien_ban_dang_chay()["version_code"] == "V1"
        # mô hình độc hại giữ nguyên thư mục của phiên bản trước
        m0, m1 = mp._doc_kham(mp._kham("V0")), mp._doc_kham(mp._kham("V1"))
        assert m1["mo_hinh"]["doc_hai"] == m0["mo_hinh"]["doc_hai"] != m1["mo_hinh"]["tin_gia"]
        # đóng góp đã dùng không dùng lại
        assert len(kho.dong_gop_da_duyet_chua_dung()) == 1      # chỉ còn đóng góp trùng tập đóng băng (bị loại, không đánh dấu đã dùng)
        # chặn: hạ ngưỡng cho phép xuống rất chặt và đưa nhiễu
        mp.cho_phep = {m: {"macro_f1": -1.0, "recall": -1.0, "ece": -1.0} for m in MO_HINH}   # mức âm: luôn chặn
        bad = tao(20, "tin_gia", rng, "n2")
        for t, y in zip(bad.text, bad.label):
            kho.duyet_dong_gop(kho.them_dong_gop(2, "NEW_SAMPLE", t, "FAKE_NEWS" if y else "NOT_FAKE"), True, 1)
        truoc = kho.phien_ban_dang_chay()["version_code"]
        r2 = mp.vong("R2", "V2")
        assert r2.dat is False and r2.ket_qua_trien_khai.startswith("bị chặn")
        assert kho.phien_ban_dang_chay()["version_code"] == truoc
        # hoàn tác về phiên bản trước và đo lại khớp số đã lưu
        mp.cho_phep = cp
        if truoc == "V1":
            h = mp.hoan_tac(); assert h["phien_ban"] == "V0"
            for m in MO_HINH:
                for k in ("macro_f1", "recall", "ece"):
                    assert abs(h["do_da_luu"][m][k] - h["do_do_lai"][m][k]) < 1e-12
        print("test_hlt_mo_phong: đạt")
    finally:
        shutil.rmtree(tmp, ignore_errors=True)
main()

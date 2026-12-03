"""Dữ liệu và phép ánh xạ ngưỡng của nhánh tin giả v2, dữ liệu tổng hợp, tập thử thách và ViCTSD cho nhánh độc hại v3."""
import importlib.util
import sys
from pathlib import Path

import numpy as np
import pandas as pd
import pytest

_thu_muc = Path(__file__).resolve().parents[1] / "scripts"
sys.path.insert(0, str(_thu_muc))
sys.path.insert(0, str(Path(__file__).resolve().parents[2] / "code"))


def _nap(ten):
    spec = importlib.util.spec_from_file_location(ten, _thu_muc / f"{ten}.py")
    m = importlib.util.module_from_spec(spec)
    sys.modules[ten] = m
    spec.loader.exec_module(m)
    return m


tg = _nap("huan_luyen_tin_gia_v2")
th = _nap("du_lieu_tong_hop_tin_gia")
tc = _nap("tap_thu_thach_tin_gia")
dh3 = _nap("huan_luyen_doc_hai_v3")


# ---------- ReINTEL ----------
def test_dung_reintel_gop_bo_trung_va_bo_mau_thuan():
    a = pd.DataFrame({"post_message": ["Bài viết số một về lũ lụt ở miền Trung", "Bài hai  bị trùng", "Bài ba bị gán nhãn khác nhau", "ngắn", None],
                      "label": [0, 1, 0, 0, 0]})
    b = pd.DataFrame({"text": ["bài hai bị trùng", "Bài ba bị gán nhãn khác nhau", "Bài mới chỉ có ở nguồn thứ hai"], "labels": ["1", "1", "0"]})
    kq = tg.dung_reintel(a, b)
    assert set(kq.text) == {"Bài viết số một về lũ lụt ở miền Trung", "Bài hai bị trùng", "Bài mới chỉ có ở nguồn thứ hai"}
    assert not any("gán nhãn khác nhau" in t for t in kq.text)  # cùng khóa nhưng hai nhãn: bỏ cả hai
    assert kq.loc[kq.text == "Bài hai bị trùng", "label"].item() == 1  # bản của nguồn thứ nhất được ưu tiên


def test_chia_phan_tang_giu_ti_le_va_khong_giao_nhau():
    x = pd.DataFrame({"text": [f"mau {i}" for i in range(1000)], "label": [1] * 150 + [0] * 850, "k": [str(i) for i in range(1000)]})
    c = tg.chia_phan_tang(x)
    assert sum(len(d) for d in c.values()) == 1000
    assert {k: round(d.label.mean(), 2) for k, d in c.items()} == {"train": 0.15, "dev": 0.15, "test": 0.15}
    ma = [set(d.k) for d in c.values()]
    assert not (ma[0] & ma[1]) and not (ma[0] & ma[2]) and not (ma[1] & ma[2])
    assert tg.chia_phan_tang(x)["test"].k.tolist() == c["test"].k.tolist()  # cùng seed: cùng kết quả


# ---------- ánh xạ hai điểm vận hành ----------
def test_anh_xa_dua_hai_diem_van_hanh_ve_dung_hai_nguong():
    a, b = tg.anh_xa_hai_diem(0.004, 0.2)
    assert tg.hieu_chinh(np.array([0.004]), (a, b))[0] == pytest.approx(0.06, abs=1e-6)
    assert tg.hieu_chinh(np.array([0.2]), (a, b))[0] == pytest.approx(0.68, abs=1e-6)
    assert a > 0  # giữ nguyên thứ tự điểm


def test_diem_van_hanh_dat_recall_va_precision():
    rng = np.random.default_rng(0)
    y = np.array([1] * 100 + [0] * 400)
    s = np.concatenate([rng.beta(5, 1.5, 100), rng.beta(1.2, 6, 400)])
    s1, s2 = tg.diem_van_hanh(y, s)
    assert ((s >= s1) & (y == 1)).sum() / 100 >= 0.90
    assert s2 >= s1
    dk = s >= s2
    assert (dk & (y == 1)).sum() / dk.sum() >= 0.80


def test_diem_van_hanh_khong_dat_precision_thi_lay_diem_cao_nhat():
    y = np.array([1, 0, 1, 0, 1, 0, 1, 0, 1, 0])
    s = np.linspace(0.1, 0.9, 10)  # hai lớp xen kẽ: không có ngưỡng nào đạt precision 0,8
    s1, s2 = tg.diem_van_hanh(y, s, 0.9, 0.99)
    assert s2 == pytest.approx(s.max()) and s1 <= s2


def test_do_tinh_dung_cac_so():
    y = np.array([1, 1, 0, 0])
    c = np.array([0.9, 0.05, 0.5, 0.01])
    kq = tg.do(y, c, 0.06, 0.68)
    assert kq["recall_tau1"] == 0.5 and kq["precision_tau1"] == 0.5 and kq["bi_gan_co_tau1"] == 0.5
    assert kq["recall_tau2"] == 0.5 and kq["precision_tau2"] == 1.0 and "pr_auc" in kq
    assert "pr_auc" not in tg.do(np.zeros(3), np.array([0.1, 0.2, 0.3]))  # chỉ một lớp: không có PR-AUC


# ---------- dữ liệu tổng hợp và tập thử thách ----------
def test_du_lieu_tong_hop_chia_theo_mau_cau_va_du_hai_lop():
    d = th.dung()
    assert set(d.label) == {0, 1} and set(d.tap) == {"train", "dev"}
    assert d.text.is_unique
    assert not (set(d[d.tap == "train"].mau) & set(d[d.tap == "dev"].mau))  # một mẫu câu không nằm ở cả hai tập
    assert d.groupby("tap").label.nunique().eq(2).all()
    assert "{" not in "".join(d.text)  # không sót chỗ trống chưa điền


def test_du_lieu_tong_hop_on_dinh_giua_cac_lan_chay():
    assert th.dung().text.tolist() == th.dung().text.tolist()


def test_tap_thu_thach_khong_bi_lo_vao_du_lieu_huan_luyen():
    t = tc.dung()
    assert len(t) == 38 and set(t.label) == {0, 1} and t.ma.is_unique
    assert t[t.ma.isin(["C4", "C5"])].label.eq(0).all()  # câu chửi bới là việc của nhánh độc hại
    assert tc.trung_lap_voi(th.dung().text) == []
    assert tc.trung_lap_voi([t.text.iloc[0]]) == [(t.ma.iloc[0], 1.0)]  # chính câu đó thì phải bị phát hiện


# ---------- ViCTSD cho nhánh độc hại v3 ----------
def test_dung_victsd_bo_rong_bo_trung_va_gan_lop_1():
    class Gia:
        def __init__(self, d):
            self.d = d

        def to_pandas(self):
            return self.d

    ds = {"train": Gia(pd.DataFrame({"Comment": ["Bình luận một", "bình luận  một", "Rất tệ", ""], "Toxicity": [0, 0, 1, 0]})),
          "validation": Gia(pd.DataFrame({"Comment": ["Bình luận một", "Ý kiến khác"], "Toxicity": [0, 1]})),
          "test": Gia(pd.DataFrame({"Comment": ["Thử nghiệm"], "Toxicity": [0]}))}
    kq = dh3.dung_victsd(ds)
    assert list(kq["train"].text) == ["Bình luận một", "Rất tệ"] and list(kq["train"].label) == [0, 1]
    assert list(kq["dev"].text) == ["Ý kiến khác"]  # trùng với train thì bỏ khỏi dev
    assert list(kq["test"].label) == [0]

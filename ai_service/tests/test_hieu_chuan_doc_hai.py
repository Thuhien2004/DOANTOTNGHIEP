"""Platt của nhánh độc hại đi kèm thư mục mô hình (hieu_chuan.json) và ghi đè giá trị chung trong risk_thresholds.json."""
import json

import pytest
from app.config import Settings
from app.engine import kho as kho_mod


class _Gia:
    def __init__(self, thu_muc, thiet_bi):
        self.thu_muc = thu_muc


@pytest.fixture
def moi_truong(tmp_path, monkeypatch):
    mh, kq = tmp_path / "models", tmp_path / "results"
    for ten in ("deploy_fake", "deploy_toxic", "deploy_toxic_v2"):
        (mh / ten).mkdir(parents=True)
    kq.mkdir()
    (kq / "risk_thresholds.json").write_text(json.dumps(
        {"tau1": 0.06, "tau2": 0.68, "platt_tin_gia": [0.7, -1.7], "platt_doc_hai": [0.52, -1.06]}), encoding="utf-8")
    monkeypatch.setattr(kho_mod, "PhoBERTClassifier", _Gia)
    # tên mô hình đặt rõ để test không phụ thuộc FAKE_MODEL_NAME, TOXIC_MODEL_NAME trong ai_service/.env
    return lambda **kw: Settings(model_dir=str(mh), result_dir=str(kq), device="cpu",
                                 **{"fake_model_name": "deploy_fake", "toxic_model_name": "deploy_toxic", **kw}), mh


def test_khong_co_hieu_chuan_thi_dung_platt_chung(moi_truong):
    cfg, _ = moi_truong
    k = kho_mod.KhoMoHinh()
    k.nap(cfg())
    assert k.platt_doc_hai == (0.52, -1.06) and k.platt_tin_gia == (0.7, -1.7)


def test_hieu_chuan_cua_mo_hinh_ghi_de_chi_nhanh_doc_hai(moi_truong):
    cfg, mh = moi_truong
    (mh / "deploy_toxic_v2" / "hieu_chuan.json").write_text(json.dumps({"platt_doc_hai": [0.9, -2.5]}), encoding="utf-8")
    k = kho_mod.KhoMoHinh()
    k.nap(cfg(toxic_model_name="deploy_toxic_v2"))
    assert k.platt_doc_hai == (0.9, -2.5) and k.platt_tin_gia == (0.7, -1.7)
    assert (k.tau1, k.tau2) == (0.06, 0.68)  # ngưỡng dùng chung với nhánh tin giả: không đổi
    k.nap(cfg())  # đổi lại mô hình gốc thì quay về Platt chung (hoàn tác chỉ cần đổi tên mô hình)
    assert k.platt_doc_hai == (0.52, -1.06)


def test_hieu_chuan_cua_mo_hinh_tin_gia_ghi_de_chi_nhanh_tin_gia(moi_truong):
    cfg, mh = moi_truong
    (mh / "deploy_fake_v2").mkdir()
    (mh / "deploy_fake_v2" / "hieu_chuan.json").write_text(json.dumps({"platt_tin_gia": [4.1, 20.4]}), encoding="utf-8")
    k = kho_mod.KhoMoHinh()
    k.nap(cfg(fake_model_name="deploy_fake_v2"))
    assert k.platt_tin_gia == (4.1, 20.4) and k.platt_doc_hai == (0.52, -1.06)
    assert (k.tau1, k.tau2) == (0.06, 0.68)  # ngưỡng chung: không đổi
    k.nap(cfg())  # đổi lại tên mô hình gốc: quay về Platt chung
    assert k.platt_tin_gia == (0.7, -1.7)

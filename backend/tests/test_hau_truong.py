"""Kiểm tra hậu trường chạy tiến trình riêng (mục 5.4.4)."""
import sys

import pytest
from app.services.hau_truong import HauTruongTienTrinh, LoiHuanLuyen

MA_TOT = '''
import argparse, json, pathlib
p = argparse.ArgumentParser()
p.add_argument("--du-lieu"); p.add_argument("--dau-ra"); p.add_argument("--dang-chay")
a = p.parse_args()
ket_qua = {"model_path": "models/x", "evaluation": {"macro_f1": 0.8, "dang_chay": a.dang_chay}, "passed": True}
pathlib.Path(a.dau_ra, "ket_qua.json").write_text(json.dumps(ket_qua), encoding="utf-8")
'''
MA_THOAT_LOI = "import sys; sys.exit(3)"
MA_THIEU_KHOA = '''
import argparse, json, pathlib
p = argparse.ArgumentParser()
p.add_argument("--du-lieu"); p.add_argument("--dau-ra"); p.add_argument("--dang-chay")
a = p.parse_args()
pathlib.Path(a.dau_ra, "ket_qua.json").write_text(json.dumps({"model_path": "x"}), encoding="utf-8")
'''


def _hau_truong(tmp_path, ma_nguon):
    tep = tmp_path / "gia.py"
    tep.write_text(ma_nguon, encoding="utf-8")
    return HauTruongTienTrinh([sys.executable, str(tep)], 60)


def test_tien_trinh_thanh_cong_tra_ket_qua(tmp_path):
    kq = _hau_truong(tmp_path, MA_TOT).chay(tmp_path / "vao", tmp_path / "ra", "V-1")
    assert kq.model_path == "models/x"
    assert kq.passed is True
    assert kq.evaluation["dang_chay"] == "V-1"


def test_tien_trinh_thoat_loi_bi_bao_loi(tmp_path):
    with pytest.raises(LoiHuanLuyen, match="3"):
        _hau_truong(tmp_path, MA_THOAT_LOI).chay(tmp_path / "vao", tmp_path / "ra", None)


def test_ket_qua_thieu_khoa_bi_bao_loi(tmp_path):
    with pytest.raises(LoiHuanLuyen, match="ket_qua.json"):
        _hau_truong(tmp_path, MA_THIEU_KHOA).chay(tmp_path / "vao", tmp_path / "ra", None)

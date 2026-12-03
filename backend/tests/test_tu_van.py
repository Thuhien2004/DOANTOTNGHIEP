"""Kiểm tra chọn khuyến nghị theo bộ mẫu (mục 3.7, 5.4.3)."""
import json

from app.services import tu_van


def test_file_mau_du_7_ma():
    du_lieu = json.loads(tu_van.DUONG_DAN.read_text(encoding="utf-8"))
    assert [m["ma"] for m in du_lieu["mau"]] == [f"TV0{i}" for i in range(1, 8)]


def test_chon_ma_tin_gia():
    assert tu_van.chon_ma("FAKE_NEWS", "MEDIUM", "COMPLETE") == ["TV01"]
    assert tu_van.chon_ma("FAKE_NEWS", "HIGH", "COMPLETE") == ["TV02"]


def test_chon_ma_doc_hai():
    assert tu_van.chon_ma("TOXIC", "MEDIUM", "COMPLETE") == ["TV03"]
    assert tu_van.chon_ma("TOXIC", "HIGH", "COMPLETE") == ["TV04"]


def test_ca_hai_ghep_hai_mau_cung_muc():
    assert tu_van.chon_ma("BOTH", "HIGH", "COMPLETE") == ["TV02", "TV04"]


def test_khong_phat_hien():
    assert tu_van.chon_ma("NONE", "LOW", "COMPLETE") == ["TV05"]


def test_chua_day_du_them_tv06_va_thay_phan_thieu():
    ket_qua = tu_van.khuyen_nghi("FAKE_NEWS", "MEDIUM", "INCOMPLETE", "đối chiếu bằng chứng và luật mẫu")
    assert len(ket_qua) == 2
    assert "đối chiếu bằng chứng và luật mẫu" in ket_qua[-1]
    assert "{phan_thieu}" not in ket_qua[-1]


def test_chua_the_danh_gia():
    assert tu_van.chon_ma("NONE", None, "UNASSESSED") == ["TV07"]

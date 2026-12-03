"""Kiểm thử phần logic thuần của hậu trường huấn luyện (không cần GPU) và việc Dịch vụ AI nhớ mô hình được chọn."""
import json
import sys
from pathlib import Path

import pytest
from app.engine import mo_hinh_chon

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "scripts"))
import hau_truong_huan_luyen as hlt  # noqa: E402


def _ghi(tmp_path, dong):
    tep = tmp_path / "du_lieu.jsonl"
    tep.write_text("\n".join(dong), encoding="utf-8")
    return tep


def test_nhan_cho_tin_gia():
    assert [hlt.nhan_cho_tin_gia(x) for x in ("FAKE_NEWS", "BOTH", "NONE", "TOXIC", "toxic", "KHAC")] == [1, 1, 0, 0, 0, None]


def test_doc_dong_gop_loc_va_thong_ke(tmp_path):
    tep = _ghi(tmp_path, [
        json.dumps({"id": 1, "text": "Tin giả mẫu số một", "label": "FAKE_NEWS"}),
        json.dumps({"id": 2, "text": "  tin   GIẢ mẫu số  một ", "label": "FAKE_NEWS"}),  # trùng sau khi chuẩn hóa
        json.dumps({"id": 3, "text": "Tin thật mẫu", "label": "NONE"}),
        json.dumps({"id": 4, "text": "Nhãn lạ", "label": "XYZ"}),
        json.dumps({"id": 5, "text": "   ", "label": "NONE"}),
        json.dumps({"id": 6, "text": "x" * (hlt.DO_DAI_VAN_BAN_TOI_DA + 1), "label": "NONE"}),
        "không phải json",
        "",
    ])
    mau, tk = hlt.doc_dong_gop(tep)
    assert [(m["id"], m["y"]) for m in mau] == [(1, 1), (3, 0)]
    assert tk == {"tong": 7, "hop_le": 2, "loai_nhan": 1, "loai_rong": 1, "loai_dai": 1, "loai_trung": 1, "loi_dinh_dang": 1}


def _ket_qua(recall, pr_auc, co, kho=None):
    return {"reintel_test": {"recall_tau1": recall, "pr_auc": pr_auc}, "tin_chinh_thong_test": {"bi_gan_co_tau1": co},
            "thu_thach": {"recall_tau1": kho if kho is not None else 0.94}}


GOC_DO = _ket_qua(0.88, 0.82, 0.04)


def test_xet_dat_khi_khong_te_hon_ban_dang_chay():
    c, dat = hlt.xet_dat(_ket_qua(0.87, 0.81, 0.05), GOC_DO, 20)
    assert dat and all(c.values())


@pytest.mark.parametrize("ung_vien,ly_do", [
    (_ket_qua(0.80, 0.82, 0.04), "reintel_test_recall_tau1"),
    (_ket_qua(0.88, 0.78, 0.04), "reintel_test_pr_auc"),
    (_ket_qua(0.88, 0.82, 0.08), "tin_chinh_thong_bi_gan_co_tau1"),  # tăng báo nhầm quá dung sai
    (_ket_qua(0.88, 0.82, 0.04, kho=0.80), "thu_thach_recall_tau1"),
])
def test_xet_dat_that_bai_khi_te_hon_qua_dung_sai(ung_vien, ly_do):
    c, dat = hlt.xet_dat(ung_vien, GOC_DO, 20)
    assert not dat and c[ly_do] is False


def test_xet_dat_can_du_mau_hop_le():
    c, dat = hlt.xet_dat(_ket_qua(0.9, 0.9, 0.04), GOC_DO, hlt.TOI_THIEU_MAU_HOP_LE - 1)
    assert not dat and c[f"co_it_nhat_{hlt.TOI_THIEU_MAU_HOP_LE}_mau_hop_le"] is False


def test_tin_chinh_thong_khong_vuot_tran_tuyet_doi():
    # bản đang chạy đã gắn cờ 11%: ứng viên 13% vượt trần 12% dù chỉ tăng 2 điểm phần trăm
    _, dat = hlt.xet_dat(_ket_qua(0.9, 0.9, 0.13), _ket_qua(0.88, 0.82, 0.11), 20)
    assert not dat


def test_ece_hieu_chinh_tot_thap_hon_lech():
    y = [0, 0, 0, 1, 1, 1, 1, 0, 1, 0]
    tot = [0.1, 0.1, 0.2, 0.8, 0.9, 0.9, 0.8, 0.2, 0.9, 0.1]
    lech = [0.9, 0.9, 0.8, 0.2, 0.1, 0.1, 0.2, 0.8, 0.1, 0.9]
    assert hlt.ece(y, tot) < 0.2 < hlt.ece(y, lech)


def test_mau_on_lai_giu_tat_ca_tin_gia_reintel():
    mau = hlt.lay_mau_on_lai(so_reintel=700, so_tin=50)
    gia = sum(m["y"] for m in mau)
    assert gia >= 550 and 0 < gia < len(mau)  # có cả hai lớp, và giữ toàn bộ 550 tin giả của ReINTEL train


def test_nho_mo_hinh_duoc_chon(tmp_path):
    tep = tmp_path / "c.json"
    assert mo_hinh_chon.doc(tep) is None
    mo_hinh_chon.luu("deploy_fake_hlt_20261130", tep)
    assert mo_hinh_chon.doc(tep) == "deploy_fake_hlt_20261130"
    with pytest.raises(ValueError):
        mo_hinh_chon.luu("../x", tep)
    tep.write_text(json.dumps({"fake_model": "../../etc"}), encoding="utf-8")
    assert mo_hinh_chon.doc(tep) is None  # tên không hợp lệ thì bỏ qua, không đi tìm ngoài thư mục models

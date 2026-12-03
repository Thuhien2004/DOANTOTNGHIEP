"""Kiểm tra hiệu chỉnh Platt và xác định mức rủi ro (mục 5.4.2)."""
import math

import pytest
from app.engine.phobert import platt
from app.engine.rui_ro import CA_HAI, DOC_HAI, KHONG, TIN_GIA, xac_dinh_muc

A, B = 0.7053787550686178, -1.6939778363437705
TAU1, TAU2 = 0.06, 0.68


def test_platt_tai_p_bang_0_5():
    assert platt(0.5, A, B) == pytest.approx(1 / (1 + math.exp(-B)))


def test_platt_tang_theo_p():
    assert platt(0.2, A, B) < platt(0.8, A, B)


def test_mot_nhanh_cao_cho_ra_cao_va_tin_gia():
    kq = xac_dinh_muc(0.9, 0.01, None, [], TAU1, TAU2)
    assert kq["muc"] == "Cao"
    assert kq["loai"] == TIN_GIA


def test_hai_nhanh_thap_cho_ra_thap_va_khong_phat_hien():
    kq = xac_dinh_muc(0.01, 0.01, None, [], TAU1, TAU2)
    assert kq["muc"] == "Thấp"
    assert kq["loai"] == KHONG


def test_hai_muc_nen_duoi_tau1_cong_lai_khong_tao_ra_muc_trung_binh():
    # điểm đo thật của câu trung tính: tin giả 0,035 và độc hại 0,046, đều dưới tau1 = 0,06 nhưng Noisy-OR đầy đủ là 0,079
    kq = xac_dinh_muc(0.035, 0.046, None, [], TAU1, TAU2)
    assert kq["muc"] == "Thấp" and kq["loai"] == KHONG
    assert kq["p"] == pytest.approx(1 - (1 - 0.035) * (1 - 0.046))  # điểm gộp báo cáo vẫn là Noisy-OR đầy đủ (backend theo dõi lệch dữ liệu)
    assert xac_dinh_muc(0.059, 0.059, None, [], TAU1, TAU2)["muc"] == "Thấp"


def test_nhanh_dat_tau1_van_cho_trung_binh_du_nhanh_kia_la_muc_nen():
    kq = xac_dinh_muc(0.07, 0.03, None, [], TAU1, TAU2)
    assert kq["muc"] == "Trung bình" and kq["loai"] == TIN_GIA
    assert xac_dinh_muc(0.03, 0.07, None, [], TAU1, TAU2)["loai"] == DOC_HAI


def test_hai_nhanh_deu_dat_tau1_van_duoc_gop_len_cao():
    kq = xac_dinh_muc(0.5, 0.5, None, [], TAU1, TAU2)  # Noisy-OR 0,75 >= tau2: mỗi nhánh riêng lẻ chỉ ở mức Trung bình
    assert kq["muc"] == "Cao" and kq["loai"] == CA_HAI
    assert xac_dinh_muc(0.5, 0.03, None, [], TAU1, TAU2)["muc"] == "Trung bình"  # mức nền của nhánh kia không được cộng thêm


def test_doi_chieu_mau_thuan_va_luat_van_nang_muc_khi_hai_nhanh_la_muc_nen():
    assert xac_dinh_muc(0.03, 0.03, "mâu thuẫn", [], TAU1, TAU2)["muc"] == "Trung bình"
    luat = [{"ma": "L1", "loai": DOC_HAI, "muc_toi_thieu": "Cao"}]
    assert xac_dinh_muc(0.03, 0.03, None, luat, TAU1, TAU2)["muc"] == "Cao"


def test_hai_nhanh_cao_cho_ra_ca_hai():
    kq = xac_dinh_muc(0.9, 0.9, None, [], TAU1, TAU2)
    assert kq["loai"] == CA_HAI
    assert kq["loai"] != DOC_HAI

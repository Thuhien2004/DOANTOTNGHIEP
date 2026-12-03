"""Kiểm thử bộ giới hạn tần suất theo nhóm, chống dò email, NAT64 và hạn thời gian tải trang."""
import time
from unittest.mock import patch

import pytest
from app.core import gioi_han
from app.main import app
from app.services import auth_service, lay_bai_viet
from fastapi.testclient import TestClient

client = TestClient(app)


@pytest.fixture(autouse=True)
def lam_moi():
    gioi_han.dat_lai()
    yield
    gioi_han.dat_lai()


def test_dang_nhap_bi_gioi_han():
    body = {"email": "khong.ton.tai@example.com", "password": "sai-mat-khau"}
    ma = [client.post("/api/auth/login", json=body).status_code for _ in range(21)]
    assert ma[:20] == [401] * 20 and ma[20] == 429


def test_nhom_doc_lap():
    """Hết lượt đăng nhập không ảnh hưởng việc kiểm tra văn bản hay lấy link."""
    for _ in range(21):
        client.post("/api/auth/login", json={"email": "a@example.com", "password": "x"})
    assert client.post("/api/analyze/url", json={"url": "abc"}).status_code == 422
    assert client.post("/api/analyze/text", json={"text": "  "}).status_code == 422  # không phải 429


def test_don_dep_ip_het_han():
    with patch.object(gioi_han.time, "monotonic", return_value=1000.0):
        client.post("/api/analyze/url", json={"url": "abc"})
    assert len(gioi_han._lich_su) == 1
    with patch.object(gioi_han.time, "monotonic", return_value=1000.0 + 3 * gioi_han.CUA_SO_GIAY):
        client.post("/api/analyze/url", json={"url": "abc"})
    assert len(gioi_han._lich_su) == 1  # bản ghi cũ đã bị xóa, chỉ còn bản ghi mới


def test_dang_nhap_sai_van_bam_mat_khau_gia():
    """Email không tồn tại vẫn phải tốn một lần băm để không lộ qua thời gian phản hồi."""
    with patch.object(auth_service, "verify_password", return_value=False) as vp:
        client.post("/api/auth/login", json={"email": "khong.co@example.com", "password": "abcdefgh"})
    vp.assert_called_once()
    assert vp.call_args.args[1] == auth_service._BAM_GIA


def test_chan_nat64_ve_dia_chi_noi_bo():
    import ipaddress
    assert not lay_bai_viet._la_cong_cong(ipaddress.ip_address("64:ff9b::7f00:1"))  # 127.0.0.1
    assert not lay_bai_viet._la_cong_cong(ipaddress.ip_address("64:ff9b::a00:1"))  # 10.0.0.1
    assert lay_bai_viet._la_cong_cong(ipaddress.ip_address("64:ff9b::808:808"))  # 8.8.8.8
    assert lay_bai_viet._la_cong_cong(ipaddress.ip_address("8.8.8.8"))


def test_tai_trang_qua_cham_bi_ngat():
    class PhanHoi:
        def read(self, n):
            time.sleep(0.01)
            return b"x"

    with patch.object(lay_bai_viet, "TONG_THOI_GIAN_GIAY", 0.05):
        with pytest.raises(Exception) as e:
            lay_bai_viet._doc_co_han(PhanHoi())
    assert e.value.status_code == 502


def test_tai_trang_qua_lon_bi_ngat():
    class PhanHoi:
        def read(self, n):
            return b"x" * n

    with pytest.raises(Exception) as e:
        lay_bai_viet._doc_co_han(PhanHoi())
    assert e.value.status_code == 422

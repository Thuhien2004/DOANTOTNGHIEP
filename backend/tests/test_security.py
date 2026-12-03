"""Kiểm tra băm mật khẩu và JWT (mục 5.2.1)."""
import jwt
import pytest
from app.core.security import (
    create_access_token,
    decode_access_token,
    hash_password,
    verify_password,
)


def test_bam_va_kiem_tra_mat_khau():
    ma_bam = hash_password("MatKhau123")
    assert ma_bam != "MatKhau123"
    assert verify_password("MatKhau123", ma_bam)
    assert not verify_password("SaiMatKhau", ma_bam)


def test_jwt_chua_dung_thong_tin():
    token = create_access_token(user_id=7, role="MODERATOR")
    payload = decode_access_token(token)
    assert payload["sub"] == "7"
    assert payload["role"] == "MODERATOR"


def test_jwt_sai_khoa_bi_tu_choi():
    token = jwt.encode({"sub": "1"}, "khoa-sai", algorithm="HS256")
    with pytest.raises(jwt.InvalidSignatureError):
        decode_access_token(token)

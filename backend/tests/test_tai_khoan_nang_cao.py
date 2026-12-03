"""Kiểm thử quên mật khẩu, xác thực email, làm mới token và đăng xuất mọi thiết bị."""
import re
import uuid
from datetime import datetime, timedelta

import pytest
from app.core.config import get_settings
from app.core.db import SessionLocal
from app.main import app
from app.models.nang_cao import AuthToken
from app.models.user import User
from app.services import auth_service, gui_thu, tai_khoan_service
from fastapi.testclient import TestClient

client = TestClient(app)
MAT_KHAU = "MatKhauTest123"


@pytest.fixture
def thu(monkeypatch):
    """Chặn việc gửi thư thật và ghi lại các thư đã 'gửi'."""
    da_gui: list[dict] = []
    monkeypatch.setattr(gui_thu, "gui", lambda den, tieu_de, nd: da_gui.append({"den": den, "tieu_de": tieu_de, "nd": nd}))
    return da_gui


def _ma_trong_thu(t: dict) -> str:
    return re.search(r"token=([\w-]+)", t["nd"]).group(1)


def _dang_ky() -> str:
    email = f"tk_{uuid.uuid4().hex[:10]}@example.com"
    assert client.post("/api/auth/register", json={"email": email, "password": MAT_KHAU}).status_code == 201
    return email


def _dang_nhap(email: str, mat_khau: str = MAT_KHAU):
    return client.post("/api/auth/login", json={"email": email, "password": mat_khau})


def _bearer(r) -> dict:
    return {"Authorization": f"Bearer {r.json()['token']}"}


# ---------- quên mật khẩu ----------
def test_quen_mat_khau_khong_lo_email_ton_tai(thu):
    email = _dang_ky()
    a = client.post("/api/auth/forgot-password", json={"email": email})
    b = client.post("/api/auth/forgot-password", json={"email": "khong.ton.tai@example.com"})
    assert a.status_code == b.status_code == 202 and a.json() == b.json()
    assert len(thu) == 1 and thu[0]["den"] == email  # chỉ gửi thư cho email có thật
    assert _ma_trong_thu(thu[0]) not in a.text  # mã không bao giờ nằm trong phản hồi API


def test_dat_lai_mat_khau_thanh_cong_va_thu_hoi_phien_cu(thu):
    email = _dang_ky()
    cu = _dang_nhap(email)
    assert client.get("/api/auth/me", headers=_bearer(cu)).status_code == 200
    client.post("/api/auth/forgot-password", json={"email": email})
    ma = _ma_trong_thu(thu[0])
    assert client.post("/api/auth/reset-password", json={"token": ma, "password": "MatKhauMoi456"}).status_code == 204
    assert _dang_nhap(email).status_code == 401  # mật khẩu cũ
    assert _dang_nhap(email, "MatKhauMoi456").status_code == 200
    assert client.get("/api/auth/me", headers=_bearer(cu)).status_code == 401  # token cũ bị thu hồi


def test_ma_dat_lai_chi_dung_mot_lan(thu):
    email = _dang_ky()
    client.post("/api/auth/forgot-password", json={"email": email})
    ma = _ma_trong_thu(thu[0])
    assert client.post("/api/auth/reset-password", json={"token": ma, "password": "MatKhauMoi456"}).status_code == 204
    assert client.post("/api/auth/reset-password", json={"token": ma, "password": "MatKhauKhac789"}).status_code == 400
    assert _dang_nhap(email, "MatKhauMoi456").status_code == 200


def test_yeu_cau_moi_vo_hieu_ma_cu(thu):
    email = _dang_ky()
    client.post("/api/auth/forgot-password", json={"email": email})
    client.post("/api/auth/forgot-password", json={"email": email})
    cu, moi = _ma_trong_thu(thu[0]), _ma_trong_thu(thu[1])
    assert client.post("/api/auth/reset-password", json={"token": cu, "password": "MatKhauMoi456"}).status_code == 400
    assert client.post("/api/auth/reset-password", json={"token": moi, "password": "MatKhauMoi456"}).status_code == 204


def test_ma_het_han_bi_tu_choi(thu):
    email = _dang_ky()
    client.post("/api/auth/forgot-password", json={"email": email})
    ma = _ma_trong_thu(thu[0])
    with SessionLocal() as db:
        db.query(AuthToken).filter(AuthToken.token_hash == tai_khoan_service._bam(ma)).update(
            {"expires_at": datetime.now() - timedelta(minutes=1)})
        db.commit()
    assert client.post("/api/auth/reset-password", json={"token": ma, "password": "MatKhauMoi456"}).status_code == 400


def test_ma_sai_va_mat_khau_yeu():
    assert client.post("/api/auth/reset-password", json={"token": "x" * 40, "password": "MatKhauMoi456"}).status_code == 400
    assert client.post("/api/auth/reset-password", json={"token": "x" * 40, "password": "ngan"}).status_code == 422
    assert client.post("/api/auth/reset-password", json={"token": "x" * 40, "password": "ạ" * 40}).status_code == 422


def test_tai_khoan_bi_khoa_khong_duoc_gui_thu(thu):
    email = _dang_ky()
    with SessionLocal() as db:
        db.query(User).filter(User.email == email).update({"status": "LOCKED"})
        db.commit()
    assert client.post("/api/auth/forgot-password", json={"email": email}).status_code == 202
    assert thu == []


def test_gioi_han_gui_thu(thu):
    ma = [client.post("/api/auth/forgot-password", json={"email": "a@example.com"}).status_code for _ in range(6)]
    assert ma == [202] * 5 + [429]


# ---------- làm mới và đăng xuất mọi thiết bị ----------
def test_lam_moi_token():
    email = _dang_ky()
    r = _dang_nhap(email)
    moi = client.post("/api/auth/refresh", headers=_bearer(r))
    assert moi.status_code == 200 and moi.json()["role"] == "USER"
    assert client.get("/api/auth/me", headers=_bearer(moi)).status_code == 200
    assert client.post("/api/auth/refresh").status_code == 401  # phải có token


def test_dang_xuat_moi_noi():
    email = _dang_ky()
    a, b = _dang_nhap(email), _dang_nhap(email)  # hai thiết bị
    assert client.post("/api/auth/logout-all", headers=_bearer(a)).status_code == 204
    assert client.get("/api/auth/me", headers=_bearer(a)).status_code == 401
    assert client.get("/api/auth/me", headers=_bearer(b)).status_code == 401
    assert client.post("/api/auth/refresh", headers=_bearer(b)).status_code == 401  # không làm mới được token đã bị thu hồi
    c = _dang_nhap(email)
    assert client.get("/api/auth/me", headers=_bearer(c)).status_code == 200  # đăng nhập lại bình thường


def test_token_cu_khong_co_truong_ver_van_dung_duoc():
    """Token cấp trước khi có tính năng này (không có 'ver') tương đương phiên bản 0."""
    import jwt as pyjwt

    email = _dang_ky()
    with SessionLocal() as db:
        u = db.query(User).filter(User.email == email).first()
        uid = u.user_id
    cfg = get_settings()
    tok = pyjwt.encode({"sub": str(uid), "role": "USER", "exp": datetime.now() + timedelta(minutes=5)},
                       cfg.jwt_secret, algorithm="HS256")
    assert client.get("/api/auth/me", headers={"Authorization": f"Bearer {tok}"}).status_code == 200


# ---------- xác thực email ----------
@pytest.fixture
def bat_xac_thuc(monkeypatch):
    cfg = get_settings().model_copy(update={"require_email_verification": True})
    monkeypatch.setattr(auth_service, "get_settings", lambda: cfg)
    monkeypatch.setattr(tai_khoan_service, "get_settings", lambda: cfg)


def test_xac_thuc_email_chan_dang_nhap_den_khi_xac_thuc(thu, bat_xac_thuc):
    email = _dang_ky()
    assert len(thu) == 1 and thu[0]["den"] == email and "xac-thuc-email" in thu[0]["nd"]
    chan = _dang_nhap(email)
    assert chan.status_code == 403 and "xác thực email" in chan.json()["detail"]
    ma = _ma_trong_thu(thu[0])
    assert client.post("/api/auth/verify-email", json={"token": ma}).status_code == 204
    assert _dang_nhap(email).status_code == 200
    assert client.post("/api/auth/verify-email", json={"token": ma}).status_code == 400  # dùng một lần


def test_gui_lai_xac_thuc_chi_cho_tai_khoan_chua_xac_thuc(thu, bat_xac_thuc):
    email = _dang_ky()
    thu.clear()
    assert client.post("/api/auth/resend-verification", json={"email": email}).status_code == 202
    assert len(thu) == 1
    client.post("/api/auth/verify-email", json={"token": _ma_trong_thu(thu[0])})
    thu.clear()
    assert client.post("/api/auth/resend-verification", json={"email": email}).status_code == 202
    assert thu == []  # đã xác thực thì không gửi nữa
    assert client.post("/api/auth/resend-verification", json={"email": "khong.co@example.com"}).status_code == 202


def test_mac_dinh_khong_yeu_cau_xac_thuc(thu):
    email = _dang_ky()
    assert thu == [] and _dang_nhap(email).status_code == 200

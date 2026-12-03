"""Kiểm thử chia sẻ kết quả, khóa API và nhận dạng chữ trong ảnh."""
import base64
import json
import sys
import types

import pytest
from app.ai_client import client as ai_client
from app.core.db import SessionLocal
from app.main import app
from app.models.nang_cao import ApiKey
from app.services import ocr_service
from fastapi import HTTPException
from fastapi.testclient import TestClient
from sqlalchemy import text

from .ho_tro import tao_luot, tao_user, tieu_de

client = TestClient(app)


def _luot_co_chi_tiet(mv: int, user_id: int, van_ban: str) -> int:
    hid = tao_luot(user_id, mv, van_ban=van_ban, muc="HIGH")
    chi_tiet = {"p_combined": 0.9, "spans": [{"start": 0, "end": 4}], "explanation": "Giải thích mẫu",
                "matched_rules": [{"code": "L001", "content": "cụm từ nhạy cảm"}],
                "evidence": [{"source": "https://vi.example/bai", "snippet": "đoạn bằng chứng"}]}
    with SessionLocal() as db:
        db.execute(text("UPDATE check_history SET details = :d WHERE history_id = :h"),
                   {"d": json.dumps(chi_tiet, ensure_ascii=False), "h": hid})
        db.commit()
    return hid


# ---------- chia sẻ ----------
def test_chia_se_an_van_ban_mac_dinh(mo_hinh_thu):
    u = tao_user()
    hid = _luot_co_chi_tiet(mo_hinh_thu["mv"], u.user_id, "Văn bản riêng tư của người dùng")
    r = client.post(f"/api/result/{hid}/share", json={}, headers=tieu_de(u))
    assert r.status_code == 201 and r.json()["hide_text"] is True
    token = r.json()["token"]
    d = client.get(f"/api/share/{token}").json()  # không cần đăng nhập
    assert d["text"] is None and d["spans"] == [] and d["text_hidden"] is True
    assert d["matched_rules"] == [{"code": "L001"}]  # ẩn cụm từ vì nó nằm trong văn bản gốc
    assert d["risk_level"] == "HIGH" and d["evidence"][0]["source"] == "https://vi.example/bai"
    bo = json.dumps(d, ensure_ascii=False)
    assert "riêng tư" not in bo and "cụm từ nhạy cảm" not in bo
    assert not {"user_id", "history_id", "email", "input_text"} & set(d)  # không lộ định danh


def test_chia_se_hien_van_ban_khi_nguoi_dung_chon(mo_hinh_thu):
    u = tao_user()
    hid = _luot_co_chi_tiet(mo_hinh_thu["mv"], u.user_id, "Nội dung công khai")
    token = client.post(f"/api/result/{hid}/share", json={"hide_text": False}, headers=tieu_de(u)).json()["token"]
    d = client.get(f"/api/share/{token}").json()
    assert d["text"] == "Nội dung công khai" and d["spans"] and d["matched_rules"][0]["content"] == "cụm từ nhạy cảm"


def test_chi_chu_so_huu_moi_duoc_chia_se_va_thu_hoi(mo_hinh_thu):
    chu, khac = tao_user(), tao_user()
    hid = _luot_co_chi_tiet(mo_hinh_thu["mv"], chu.user_id, "Của chủ")
    assert client.post(f"/api/result/{hid}/share", json={}, headers=tieu_de(khac)).status_code == 404
    assert client.post(f"/api/result/{hid}/share", json={}).status_code == 401
    token = client.post(f"/api/result/{hid}/share", json={}, headers=tieu_de(chu)).json()["token"]
    assert client.delete(f"/api/share/{token}", headers=tieu_de(khac)).status_code == 404
    assert client.get(f"/api/share/{token}").status_code == 200
    assert client.delete(f"/api/share/{token}", headers=tieu_de(chu)).status_code == 204
    assert client.get(f"/api/share/{token}").status_code == 404  # đã thu hồi


def test_token_chia_se_khong_ton_tai():
    assert client.get("/api/share/khong-ton-tai").status_code == 404


def test_gioi_han_xem_chia_se():
    ma = [client.get("/api/share/abc").status_code for _ in range(61)]
    assert ma[:60] == [404] * 60 and ma[60] == 429


# ---------- khóa API ----------
@pytest.fixture
def gia_ai(monkeypatch):
    monkeypatch.setattr(ai_client, "phan_tich", lambda t: {"risk_level": "LOW", "content_type": "NONE",
                                                           "result_status": "COMPLETE", "details": {}})


def _tao_khoa(han_muc: int = 5) -> tuple[dict, dict]:
    h = tieu_de(tao_user("ADMIN"))
    r = client.post("/api/admin/api-keys", json={"name": "Tòa soạn thử", "daily_quota": han_muc}, headers=h)
    assert r.status_code == 201
    return h, r.json()


def test_khoa_api_tao_chi_admin_va_chi_hien_khoa_mot_lan():
    assert client.post("/api/admin/api-keys", json={"name": "x"}, headers=tieu_de(tao_user("MODERATOR"))).status_code == 403
    h, k = _tao_khoa()
    assert k["key"].startswith("tg_") and k["prefix"] == k["key"][:11]
    ds = client.get("/api/admin/api-keys", headers=h).json()["items"]
    assert any(i["key_id"] == k["key_id"] for i in ds) and all("key" not in i for i in ds)
    with SessionLocal() as db:  # trong CSDL chỉ có giá trị băm
        luu = db.get(ApiKey, k["key_id"])
        assert luu.key_hash != k["key"] and k["key"] not in (luu.key_hash, luu.prefix)


def test_goi_api_v1_voi_khoa(gia_ai):
    _, k = _tao_khoa()
    r = client.post("/api/v1/analyze", json={"text": "Văn bản tiếng Việt cần kiểm tra."}, headers={"X-API-Key": k["key"]})
    assert r.status_code == 200 and r.json()["risk_level"] == "LOW" and r.json()["history_id"] is None
    u = client.get("/api/v1/usage", headers={"X-API-Key": k["key"]}).json()
    assert u["used_today"] == 2 and u["daily_quota"] == 5  # gọi analyze + usage


def test_khoa_sai_thieu_hoac_bi_thu_hoi(gia_ai):
    assert client.post("/api/v1/analyze", json={"text": "Văn bản."}).status_code == 401
    assert client.post("/api/v1/analyze", json={"text": "Văn bản."}, headers={"X-API-Key": "tg_sai"}).status_code == 401
    h, k = _tao_khoa()
    assert client.delete(f"/api/admin/api-keys/{k['key_id']}", headers=h).status_code == 204
    assert client.post("/api/v1/analyze", json={"text": "Văn bản."}, headers={"X-API-Key": k["key"]}).status_code == 401
    assert client.delete("/api/admin/api-keys/99999999", headers=h).status_code == 404


def test_het_han_muc_ngay(gia_ai):
    _, k = _tao_khoa(han_muc=3)
    kh = {"X-API-Key": k["key"]}
    ma = [client.post("/api/v1/analyze", json={"text": "Văn bản tiếng Việt."}, headers=kh).status_code for _ in range(5)]
    assert ma == [200, 200, 200, 429, 429]
    u = client.get("/api/v1/usage", headers=kh)
    assert u.status_code == 429  # hết hạn mức thì mọi lời gọi đều bị chặn, kể cả usage


def test_han_muc_moi_khoa_doc_lap(gia_ai):
    _, a = _tao_khoa(han_muc=1)
    _, b = _tao_khoa(han_muc=1)
    assert client.post("/api/v1/analyze", json={"text": "Văn bản."}, headers={"X-API-Key": a["key"]}).status_code == 200
    assert client.post("/api/v1/analyze", json={"text": "Văn bản."}, headers={"X-API-Key": a["key"]}).status_code == 429
    assert client.post("/api/v1/analyze", json={"text": "Văn bản."}, headers={"X-API-Key": b["key"]}).status_code == 200


# ---------- OCR ----------
def test_ocr_giai_ma_base64():
    assert ocr_service.giai_ma_base64(base64.b64encode(b"abc").decode()) == b"abc"
    assert ocr_service.giai_ma_base64("data:image/png;base64," + base64.b64encode(b"abc").decode()) == b"abc"
    for xau in ("!!!khong-phai-base64!!!", ""):
        with pytest.raises(HTTPException) as e:
            ocr_service.giai_ma_base64(xau)
        assert e.value.status_code == 422
    with pytest.raises(HTTPException) as e:
        ocr_service.giai_ma_base64(base64.b64encode(b"x" * (ocr_service.TOI_DA_BYTE + 1)).decode())
    assert e.value.status_code == 422


def test_ocr_lam_sach():
    assert ocr_service.lam_sach("  Xin   chào \n\n\n\n  thế giới  ") == "Xin chào\n\nthế giới"


def test_ocr_thieu_thu_vien_bao_503():
    anh = base64.b64encode(b"\x89PNG....").decode()
    r = client.post("/api/analyze/image", json={"image_base64": anh})
    # Máy kiểm thử không cài Pillow/pytesseract thì phải báo 503 rõ ràng; nếu đã cài thì ảnh giả bị từ chối 422
    assert r.status_code in (503, 422)
    if r.status_code == 503:
        assert "chưa được cài đặt" in r.json()["detail"]


def _gia_thu_vien_ocr(monkeypatch, van_ban: str):
    """Dựng module Pillow và pytesseract giả để kiểm thử luồng xử lý mà không cần cài thật."""
    pil, anh_mod, tess = types.ModuleType("PIL"), types.ModuleType("PIL.Image"), types.ModuleType("pytesseract")

    class DecompressionBombError(Exception):
        pass

    class UnidentifiedImageError(Exception):
        pass

    class Hinh:
        def verify(self): pass
        def load(self): pass

    anh_mod.open = lambda f: Hinh()
    anh_mod.MAX_IMAGE_PIXELS = None
    anh_mod.DecompressionBombError = DecompressionBombError
    anh_mod.UnidentifiedImageError = UnidentifiedImageError
    pil.Image, pil.UnidentifiedImageError = anh_mod, UnidentifiedImageError
    tess.image_to_string = lambda h, lang=None: van_ban
    tess.TesseractNotFoundError = type("TesseractNotFoundError", (Exception,), {})
    tess.TesseractError = type("TesseractError", (Exception,), {})
    monkeypatch.setitem(sys.modules, "PIL", pil)
    monkeypatch.setitem(sys.modules, "PIL.Image", anh_mod)
    monkeypatch.setitem(sys.modules, "pytesseract", tess)
    return tess


def test_ocr_luong_thanh_cong(monkeypatch):
    _gia_thu_vien_ocr(monkeypatch, "  Tin   nóng:  \n\n\n\n bão sắp đổ bộ  ")
    anh = base64.b64encode(b"du lieu anh").decode()
    r = client.post("/api/analyze/image", json={"image_base64": anh})
    assert r.status_code == 200 and r.json() == {"text": "Tin nóng:\n\nbão sắp đổ bộ", "truncated": False}


def test_ocr_khong_co_chu(monkeypatch):
    _gia_thu_vien_ocr(monkeypatch, "   \n  ")
    r = client.post("/api/analyze/image", json={"image_base64": base64.b64encode(b"du lieu anh").decode()})
    assert r.status_code == 422 and "Không nhận dạng được" in r.json()["detail"]


def test_ocr_thieu_chuong_trinh_tesseract(monkeypatch):
    tess = _gia_thu_vien_ocr(monkeypatch, "x")

    def hong(h, lang=None):
        raise tess.TesseractNotFoundError()
    tess.image_to_string = hong
    r = client.post("/api/analyze/image", json={"image_base64": base64.b64encode(b"du lieu anh").decode()})
    assert r.status_code == 503


def test_ocr_gioi_han_tan_suat(monkeypatch):
    _gia_thu_vien_ocr(monkeypatch, "Văn bản")
    anh = base64.b64encode(b"du lieu anh").decode()
    ma = [client.post("/api/analyze/image", json={"image_base64": anh}).status_code for _ in range(11)]
    assert ma[:10] == [200] * 10 and ma[10] == 429

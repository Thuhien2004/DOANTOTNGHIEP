"""Kiểm tra nguồn bổ sung Google Fact Check bằng phản hồi giả (không gọi mạng thật)."""
import io
import json

from app import main
from app.engine import google_factcheck as gf

PHAN_HOI = {"claims": [{"text": "Tuyên bố X", "claimReview": [
    {"publisher": {"name": "Báo A"}, "url": "http://a/1", "textualRating": "Sai"},
    {"publisher": {"site": "b.vn"}, "url": "http://b/2", "textualRating": "Gây hiểu lầm"},
    {"url": ""}]}]}


class _PhanHoi(io.BytesIO):
    def __enter__(self):
        return self

    def __exit__(self, *a):
        return False


def _mo(du_lieu):
    return lambda url, timeout: _PhanHoi(json.dumps(du_lieu).encode("utf-8"))


def test_tim_tra_nguon_va_nhan_xet(monkeypatch):
    monkeypatch.setattr(gf.urllib.request, "urlopen", _mo(PHAN_HOI))
    kq = gf.tim("câu thử", "KHOA")
    assert [k["source"] for k in kq] == ["http://a/1", "http://b/2"]
    assert "Sai" in kq[0]["snippet"] and "Báo A" in kq[0]["snippet"]


def test_tim_khong_co_bai(monkeypatch):
    monkeypatch.setattr(gf.urllib.request, "urlopen", _mo({}))
    assert gf.tim("câu thử", "KHOA") == []


def test_truy_van_dai_duoc_cat():
    assert len(gf._cat_truy_van("từ " * 500)) <= gf.DO_DAI_TRUY_VAN


class _Cfg:
    google_factcheck_key = "KHOA"
    google_factcheck_language = "vi"


def _kq(status="COMPLETE"):
    return {"result_status": status, "details": {}, "evidence": [{"source": "s", "snippet": "t"}]}


def test_them_google_thanh_cong(monkeypatch):
    monkeypatch.setattr(main, "get_settings", lambda: _Cfg())
    monkeypatch.setattr(main.google_factcheck, "tim", lambda *a, **k: [{"source": "u", "snippet": "x"}])
    kq = _kq(); main._them_google(kq, "v")
    assert len(kq["evidence"]) == 2 and kq["details"]["google_factcheck"] == "ok"


def test_them_google_loi_khong_lam_hong_ket_qua(monkeypatch):
    def loi(*a, **k):
        raise OSError("mạng")
    monkeypatch.setattr(main, "get_settings", lambda: _Cfg())
    monkeypatch.setattr(main.google_factcheck, "tim", loi)
    kq = _kq(); main._them_google(kq, "v")
    assert kq["result_status"] == "COMPLETE" and len(kq["evidence"]) == 1 and kq["details"]["google_factcheck"] == "loi"


def test_khong_co_khoa_hoac_chua_danh_gia_thi_bo_qua(monkeypatch):
    class _Rong(_Cfg):
        google_factcheck_key = ""
    monkeypatch.setattr(main, "get_settings", lambda: _Rong())
    kq = _kq(); main._them_google(kq, "v")
    assert "google_factcheck" not in kq["details"]
    monkeypatch.setattr(main, "get_settings", lambda: _Cfg())
    kq = _kq("UNASSESSED"); main._them_google(kq, "v")
    assert "google_factcheck" not in kq["details"]

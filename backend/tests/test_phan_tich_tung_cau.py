"""Phân tích từng câu ở Backend: truyền `claims` qua kết quả mới, kết quả đã lưu, trang chia sẻ (ẩn văn bản) và bài dài; thông báo "khớp một phần"."""
import json

import pytest
from app.ai_client import client as ai_client
from app.core.db import SessionLocal
from app.core.gioi_han import dat_lai
from app.main import app
from app.models.check_history import CheckHistory
from app.models.nang_cao import SharedResult
from app.services import chia_se_service, phan_doan, user_service
from app.services import thong_bao_truong as tb
from fastapi.testclient import TestClient

from tests import ho_tro

client = TestClient(app)
TRUONG = "https://tnut.edu.vn/thong-bao-gia-han-hoc-phi-dz25365.html"
VAN_BAN = ("Nhà trường thông báo gia hạn nộp học phí học kỳ một. Nhà trường sẽ miễn toàn bộ học phí và chỉ cần chuyển phí hồ sơ vào tài khoản cá nhân. "
           "Sinh viên được nghỉ học ngày lễ theo quy định.")


def _cau(vb, status, level, nguon=None, nhan="không tìm thấy bằng chứng"):
    return {"start": VAN_BAN.index(vb), "end": VAN_BAN.index(vb) + len(vb), "text": vb, "p_fake": 0.5, "level": level, "status": status,
            "evidence": {"label": nhan, "source": nguon, "snippet": "đoạn trích" if nguon else None, "source_name": "Trường ĐH" if nguon else None}}


CLAIMS = [
    _cau("Nhà trường thông báo gia hạn nộp học phí học kỳ một.", "SUPPORTED", "LOW", TRUONG, "phù hợp"),
    _cau("Nhà trường sẽ miễn toàn bộ học phí và chỉ cần chuyển phí hồ sơ vào tài khoản cá nhân.", "SUSPECT", "HIGH"),
    _cau("Sinh viên được nghỉ học ngày lễ theo quy định.", "UNVERIFIED", "LOW"),
]


def _ai(claims=None, evidence=None):
    return {"risk_level": "HIGH", "content_type": "FAKE_NEWS", "result_status": "COMPLETE", "details": {}, "evidence": evidence or [],
            "claims": CLAIMS if claims is None else claims}


@pytest.fixture(autouse=True)
def lam_moi():
    dat_lai()
    yield
    dat_lai()


# ---------- thông báo của trường: khớp một phần ----------
def test_mot_phan_khop_mot_phan_bi_nghi():
    n = tb.tao(VAN_BAN, [{"source": TRUONG, "snippet": "x"}], "COMPLETE", CLAIMS)
    assert n["status"] == "PARTIAL" and n["sources"] == [TRUONG] and "Trong 3 câu, 1 câu khớp" in n["message"] and "1 câu bị nghi" in n["message"]


def test_cau_chua_co_nguon_khong_lam_thong_bao_thanh_mot_phan():
    claims = [CLAIMS[0], CLAIMS[2]]  # một khớp, một chưa có nguồn nhưng không bị nghi: giữ cách báo cũ
    assert tb.tao(VAN_BAN, [{"source": TRUONG, "snippet": "x"}], "COMPLETE", claims)["status"] == "FOUND"


def test_nguon_khong_phai_cua_truong_khong_tinh_la_khop_truong():
    khac = [{**CLAIMS[0], "evidence": {**CLAIMS[0]["evidence"], "source": "https://vnexpress.net/bai"}}, CLAIMS[1]]
    assert tb.tao("Nhà trường thông báo học phí sinh viên", [{"source": "https://vnexpress.net/bai"}], "COMPLETE", khac)["status"] != "PARTIAL"


def test_khong_truyen_claims_thi_giu_nguyen_hanh_vi_cu():
    assert tb.tao(VAN_BAN, [{"source": TRUONG, "snippet": "x"}], "COMPLETE")["status"] == "FOUND"
    assert tb.tao(VAN_BAN, [{"source": TRUONG, "snippet": "x"}], "COMPLETE", [])["status"] == "FOUND"


# ---------- đường dẫn kiểm tra mới ----------
def test_endpoint_tra_claims_va_thong_bao_mot_phan(monkeypatch):
    monkeypatch.setattr(ai_client, "phan_tich", lambda t: _ai(evidence=[{"source": TRUONG, "snippet": "x"}]))
    d = client.post("/api/analyze/text", json={"text": VAN_BAN}).json()
    assert [c["status"] for c in d["claims"]] == ["SUPPORTED", "SUSPECT", "UNVERIFIED"]
    assert d["school_notice"]["status"] == "PARTIAL"


def test_endpoint_van_chay_khi_dich_vu_ai_khong_co_claims(monkeypatch):
    ai = _ai()
    del ai["claims"]  # Dịch vụ AI bản cũ
    monkeypatch.setattr(ai_client, "phan_tich", lambda t: ai)
    d = client.post("/api/analyze/text", json={"text": VAN_BAN}).json()
    assert d["claims"] == [] and d["risk_level"] == "HIGH"


# ---------- kết quả đã lưu và trang chia sẻ ----------
def test_ket_qua_da_luu_va_trang_chia_se_co_claims_va_an_van_ban(mo_hinh_thu):
    u = ho_tro.tao_user()
    hid = ho_tro.tao_luot(u.user_id, mo_hinh_thu["mv"], van_ban=VAN_BAN, muc="HIGH", p=0.9, loai="FAKE_NEWS")
    try:
        with SessionLocal() as db:
            luot = db.get(CheckHistory, hid)
            luot.details = json.dumps({"evidence": [{"source": TRUONG, "snippet": "x"}], "claims": CLAIMS}, ensure_ascii=False)
            db.commit()
            kq = user_service.ket_qua(db, u.user_id, hid)
            assert [c["status"] for c in kq.claims] == ["SUPPORTED", "SUSPECT", "UNVERIFIED"] and kq.school_notice["status"] == "PARTIAL"
            c = chia_se_service.tao(db, u.user_id, hid, True)
            kq_an = chia_se_service.xem_cong_khai(db, c.token)
            assert kq_an["text"] is None and kq_an["school_notice"]["status"] == "PARTIAL"
            assert [x["status"] for x in kq_an["claims"]] == ["SUPPORTED", "SUSPECT", "UNVERIFIED"]
            assert all(set(x) == {"status", "level", "evidence"} for x in kq_an["claims"])  # không còn câu hay vị trí của văn bản gốc
            assert "tài khoản cá nhân" not in json.dumps(kq_an["claims"], ensure_ascii=False)
            c2 = chia_se_service.tao(db, u.user_id, hid, False)
            assert chia_se_service.xem_cong_khai(db, c2.token)["claims"][1]["text"].startswith("Nhà trường sẽ miễn")
    finally:
        with SessionLocal() as db:
            db.query(SharedResult).filter(SharedResult.history_id == hid).delete()
            db.query(CheckHistory).filter(CheckHistory.history_id == hid).delete()
            db.commit()


# ---------- bài dài chia đoạn ----------
def test_gop_bai_dai_dich_vi_tri_cau_ve_van_ban_goc():
    a = {**_ai(claims=[CLAIMS[0]]), "details": {}}
    b = {**_ai(claims=[{**CLAIMS[1], "start": 5, "end": 20}]), "details": {}}
    kq = phan_doan.gop([a, b], [(0, 100), (100, 250)])
    assert [(c["start"], c["end"]) for c in kq["claims"]] == [(CLAIMS[0]["start"], CLAIMS[0]["end"]), (105, 120)]
    c = {**_ai(claims=[]), "details": {}}
    del c["claims"]
    assert phan_doan.gop([c, a], [(0, 10), (10, 20)])["claims"][0]["start"] == CLAIMS[0]["start"] + 10  # đoạn thiếu claims không làm hỏng việc gộp

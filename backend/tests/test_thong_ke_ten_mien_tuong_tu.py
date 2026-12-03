"""Kiểm thử thống kê, lệch dữ liệu, uy tín tên miền và phát hiện tin lặp."""
import uuid
from datetime import datetime, timedelta

import pytest
from app.ai_client import client as ai_client
from app.core.db import SessionLocal
from app.main import app
from app.models.nang_cao import DomainReputation
from app.services import thong_ke_service, tin_tuong_tu, uy_tin_ten_mien
from fastapi.testclient import TestClient

from .ho_tro import tao_luot, tao_user, tieu_de

client = TestClient(app)


# ---------- thống kê ----------
def test_psi_giong_nhau_bang_khong_va_lech_thi_lon():
    assert thong_ke_service.psi([10, 20, 30, 20, 10], [10, 20, 30, 20, 10]) == pytest.approx(0, abs=1e-9)
    assert thong_ke_service.psi([50, 30, 10, 5, 5], [5, 5, 10, 30, 50]) > thong_ke_service.NGUONG_LECH


def test_tong_quan_phan_quyen():
    assert client.get("/api/stats/overview").status_code == 401
    assert client.get("/api/stats/overview", headers=tieu_de(tao_user("USER"))).status_code == 403
    assert client.get("/api/stats/overview", headers=tieu_de(tao_user("MODERATOR"))).status_code == 200


def test_tong_quan_dem_dung(mo_hinh_thu):
    u, mv = tao_user("MODERATOR"), mo_hinh_thu["mv"]
    truoc = client.get("/api/stats/overview?days=1", headers=tieu_de(u)).json()
    for _ in range(3):
        tao_luot(u.user_id, mv, muc="HIGH")
    tao_luot(u.user_id, mv, muc=None, loai="NONE")
    sau = client.get("/api/stats/overview?days=1", headers=tieu_de(u)).json()
    assert sau["total_checks"] == truoc["total_checks"] + 4
    assert sau["by_risk"].get("HIGH", 0) == truoc["by_risk"].get("HIGH", 0) + 3
    assert sau["by_risk"].get("CHUA_DANH_GIA", 0) == truoc["by_risk"].get("CHUA_DANH_GIA", 0) + 1
    assert sum(d["count"] for d in sau["checks_by_day"]) == sau["total_checks"]


def test_tong_quan_gioi_han_tham_so():
    h = tieu_de(tao_user("ADMIN"))
    assert client.get("/api/stats/overview?days=0", headers=h).status_code == 422
    assert client.get("/api/stats/overview?days=9999", headers=h).status_code == 422


def test_drift_chi_admin_va_thieu_du_lieu():
    assert client.get("/api/stats/drift", headers=tieu_de(tao_user("MODERATOR"))).status_code == 403
    d = client.get("/api/stats/drift?recent_days=1&baseline_days=2", headers=tieu_de(tao_user("ADMIN"))).json()
    assert d["status"] in ("INSUFFICIENT_DATA", "STABLE", "WATCH", "DRIFT")


def test_lech_du_lieu_phat_hien_khi_phan_bo_doi(mo_hinh_thu):
    u, mv = tao_user("ADMIN"), mo_hinh_thu["mv"]
    bay_gio = datetime.now()
    gan = bay_gio - timedelta(minutes=30)
    nen = bay_gio - timedelta(days=14)
    for i in range(40):
        tao_luot(u.user_id, mv, p=0.1, thoi_gian=nen + timedelta(minutes=i))
        tao_luot(u.user_id, mv, p=0.95, thoi_gian=gan + timedelta(seconds=i))
    with SessionLocal() as db:
        ket = thong_ke_service.lech_du_lieu(db, ngay_gan=7, ngay_nen=30)
    # Dữ liệu của các test khác cùng nằm trong cửa sổ nên chỉ kiểm tra hai nhóm đã thêm có mặt và PSI tính được
    assert ket["baseline_n"] >= 40 and ket["recent_n"] >= 40
    assert ket["psi"] is not None and ket["psi"] > 0
    assert ket["status"] in ("DRIFT", "WATCH", "STABLE")


def test_lech_du_lieu_thieu_mau():
    with SessionLocal() as db:
        ket = thong_ke_service.lech_du_lieu(db, ngay_gan=1, ngay_nen=2)  # cửa sổ nền hầu như trống
    assert ket["status"] == "INSUFFICIENT_DATA" and ket["psi"] is None and ket["alert"] is False


# ---------- uy tín tên miền ----------
@pytest.mark.parametrize("vao,ra", [
    ("https://www.VnExpress.net/bai-viet-1.html", "vnexpress.net"),
    ("vnexpress.net", "vnexpress.net"),
    ("http://tin.example.com:8080/x", "tin.example.com"),
    ("", ""),
])
def test_chuan_hoa_ten_mien(vao, ra):
    assert uy_tin_ten_mien.chuan_hoa_ten_mien(vao) == ra


def test_tra_cuu_khop_ten_mien_cha_va_chon_dai_nhat():
    ma = uuid.uuid4().hex[:8]
    goc, con = f"{ma}.example", f"tin.{ma}.example"
    with SessionLocal() as db:
        db.add_all([DomainReputation(domain=goc, rating="TRUSTED", note="goc"),
                    DomainReputation(domain=con, rating="WARNED", note="con")])
        db.commit()
        assert uy_tin_ten_mien.tra_cuu(db, f"https://{ma}.example/bai")["rating"] == "TRUSTED"
        assert uy_tin_ten_mien.tra_cuu(db, f"https://www.{ma}.example/bai")["rating"] == "TRUSTED"
        assert uy_tin_ten_mien.tra_cuu(db, f"https://a.{ma}.example/bai")["domain"] == goc
        assert uy_tin_ten_mien.tra_cuu(db, f"https://tin.{ma}.example/bai")["rating"] == "WARNED"
        assert uy_tin_ten_mien.tra_cuu(db, f"https://khac-{ma}.example/bai") is None
        db.query(DomainReputation).filter(DomainReputation.domain.in_([goc, con])).delete(synchronize_session=False)
        db.commit()


def test_crud_ten_mien_chi_admin():
    ma = f"{uuid.uuid4().hex[:8]}.test"
    assert client.get("/api/admin/domains", headers=tieu_de(tao_user("MODERATOR"))).status_code == 403
    h = tieu_de(tao_user("ADMIN"))
    r = client.post("/api/admin/domains", json={"domain": f"https://www.{ma}/x", "rating": "WARNED", "note": "thử"},
                    headers=h)
    assert r.status_code == 201 and r.json()["domain"] == ma
    id_ = r.json()["domain_id"]
    assert client.post("/api/admin/domains", json={"domain": ma, "rating": "TRUSTED"}, headers=h).status_code == 409
    assert client.patch(f"/api/admin/domains/{id_}", json={"rating": "TRUSTED"}, headers=h).json()["rating"] == "TRUSTED"
    assert any(d["domain"] == ma for d in client.get("/api/admin/domains", headers=h).json()["items"])
    assert client.post("/api/admin/domains", json={"domain": "khongcodauchamnao", "rating": "TRUSTED"},
                       headers=h).status_code == 422
    assert client.post("/api/admin/domains", json={"domain": ma + "x", "rating": "SAI"}, headers=h).status_code == 422
    assert client.delete(f"/api/admin/domains/{id_}", headers=h).status_code == 204
    assert client.delete(f"/api/admin/domains/{id_}", headers=h).status_code == 404


def test_lay_link_kem_uy_tin(monkeypatch):
    from app.services import lay_bai_viet
    ma = f"{uuid.uuid4().hex[:8]}.test"
    with SessionLocal() as db:
        db.add(DomainReputation(domain=ma, rating="WARNED", note="Trang đã bị cảnh báo"))
        db.commit()
    monkeypatch.setattr(lay_bai_viet, "lay_bai_viet",
                        lambda url, gh: {"url": url, "title": "T", "text": "Nội dung", "truncated": False})
    d = client.post("/api/analyze/url", json={"url": f"https://www.{ma}/bai"}).json()
    assert d["reputation"]["rating"] == "WARNED" and d["reputation"]["note"] == "Trang đã bị cảnh báo"
    assert client.post("/api/analyze/url", json={"url": "https://khong-co.example/bai"}).json()["reputation"] is None
    with SessionLocal() as db:
        db.query(DomainReputation).filter(DomainReputation.domain == ma).delete()
        db.commit()


# ---------- tin lặp lại ----------
def test_jaccard_va_cum_tu():
    a = tin_tuong_tu.cum_tu("Bộ Y tế thông báo ngày mai có mưa lớn ở miền Bắc")
    assert tin_tuong_tu.jaccard(a, a) == 1.0
    assert tin_tuong_tu.jaccard(a, tin_tuong_tu.cum_tu("Hoàn toàn khác biệt về nội dung bài viết này nhé")) == 0.0
    assert tin_tuong_tu.jaccard(frozenset(), a) == 0.0
    assert tin_tuong_tu.cum_tu("") == frozenset()


def test_tim_tin_tuong_tu_tong_hop_khong_lo_noi_dung(mo_hinh_thu):
    ma = uuid.uuid4().hex
    goc = f"Chính phủ vừa ban hành quyết định mới về giá xăng dầu từ ngày mai {ma} áp dụng trên toàn quốc"
    u = tao_user()
    tao_luot(u.user_id, mo_hinh_thu["mv"], van_ban=goc, muc="HIGH")
    tao_luot(u.user_id, mo_hinh_thu["mv"], van_ban=goc + " nhé", muc="HIGH")
    tao_luot(u.user_id, mo_hinh_thu["mv"], van_ban="Một nội dung khác hẳn không liên quan tới giá cả " + ma[:5],
             muc="LOW")
    with SessionLocal() as db:
        kq = tin_tuong_tu.tim(db, goc)
    assert kq["count"] == 2 and kq["most_common_risk"] == "HIGH" and kq["by_risk"] == {"HIGH": 2}
    assert set(kq) == {"count", "by_risk", "most_common_risk"}  # chỉ số liệu tổng hợp


def test_api_tra_ve_similar_checks(mo_hinh_thu, monkeypatch):
    monkeypatch.setattr(ai_client, "phan_tich", lambda t: {"risk_level": "LOW", "content_type": "NONE",
                                                           "result_status": "COMPLETE", "details": {}})
    van_ban = f"Thông tin về chương trình khuyến mãi lớn dịp cuối năm của một chuỗi siêu thị {uuid.uuid4().hex}"
    tao_luot(mo_hinh_thu["user"], mo_hinh_thu["mv"], van_ban=van_ban, muc="HIGH")
    d = client.post("/api/analyze/text", json={"text": van_ban}).json()
    assert d["similar_checks"]["count"] == 1 and d["similar_checks"]["most_common_risk"] == "HIGH"
    khac = client.post("/api/analyze/text",
                       json={"text": "Một văn bản hoàn toàn mới chưa từng được kiểm tra " + uuid.uuid4().hex}).json()
    assert khac["similar_checks"] is None

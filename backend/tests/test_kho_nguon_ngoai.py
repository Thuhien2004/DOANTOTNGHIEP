"""Kiểm thử thống kê kho nguồn đối chiếu đã thu thập."""
import json
import uuid

from app.core.db import SessionLocal
from app.core.security import create_access_token, hash_password
from app.main import app
from app.models.system_log import SystemLog
from app.models.user import User
from app.services import kho_nguon_ngoai as k
from fastapi.testclient import TestClient

client = TestClient(app)


def _dong(sid, ten, loai, url, luc):
    return json.dumps({"url": url, "title": "t", "text": "x" * 120, "source_id": sid, "source_name": ten, "loai": loai, "fetched_at": luc}, ensure_ascii=False)


def test_gom_theo_nguon_dem_bai_va_thoi_diem_gan_nhat(tmp_path):
    tep = tmp_path / "c.jsonl"
    tep.write_text("\n".join([
        _dong("a", "Báo A", "CHINH_THONG", "https://baoa.vn/1", "2026-11-01T06:00:00"),
        _dong("a", "Báo A", "CHINH_THONG", "https://baoa.vn/2", "2026-11-03T06:00:00"),
        _dong("b", "Trang kiểm chứng", "KIEM_CHUNG", "https://kc.gov.vn/1", "2026-11-02T06:00:00"),
        "dòng hỏng không phải JSON",
        json.dumps({"url": "https://x", "loai": "LOAI_LA"}),
    ]), encoding="utf-8")
    kq = k.thong_ke(tep)
    assert kq["total"] == {"CHINH_THONG": 2, "KIEM_CHUNG": 1}
    a = kq["items"][0]
    assert (a["source_id"], a["count"], a["host"], a["last_fetched"]) == ("a", 2, "baoa.vn", "2026-11-03T06:00:00")
    assert kq["items"][1]["kind"] == "KIEM_CHUNG"  # nguồn chính thống xếp trước


def test_tep_khong_ton_tai_tra_rong(tmp_path):
    assert k.thong_ke(tmp_path / "khong_co.jsonl") == {"items": [], "total": {"CHINH_THONG": 0, "KIEM_CHUNG": 0}}


def test_api_chi_admin():
    assert client.get("/api/admin/corpus-sources").status_code == 401
    with SessionLocal() as db:
        u = User(email=f"t_{uuid.uuid4().hex[:8]}@example.com", password_hash=hash_password("MatKhauTest123"), role="ADMIN", status="ACTIVE")
        db.add(u)
        db.commit()
        db.refresh(u)
        uid, role = u.user_id, u.role
    try:
        h = {"Authorization": f"Bearer {create_access_token(uid, role)}"}
        r = client.get("/api/admin/corpus-sources", headers=h)
        assert r.status_code == 200 and set(r.json()) == {"items", "total"}
    finally:
        with SessionLocal() as db:
            db.query(SystemLog).filter(SystemLog.actor_id == uid).delete(synchronize_session=False)
            db.query(User).filter(User.user_id == uid).delete(synchronize_session=False)
            db.commit()


def test_so_bai_cong_khai_khong_can_dang_nhap_va_khong_lo_ten_nguon():
    r = client.get("/api/public/kho")
    assert r.status_code == 200 and set(r.json()) == {"articles", "fact_checks"}
    assert all(isinstance(v, int) for v in r.json().values())

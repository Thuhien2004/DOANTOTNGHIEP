"""Kiểm tra đồng bộ luật mẫu sang Dịch vụ AI (mục 5.4.4)."""
import uuid

from app.ai_client import client as ai_client
from app.core.db import SessionLocal
from app.core.security import hash_password
from app.models.rule import Rule, RuleHistory
from app.models.system_log import SystemLog
from app.models.user import User
from app.schemas.rules import RuleBody
from app.services import analyze_service, dong_bo_luat, rule_service
from fastapi import HTTPException


def test_tao_luat_dong_bo_sang_ai(monkeypatch):
    da_goi = []
    monkeypatch.setattr(ai_client, "nap_lai_luat",
                        lambda ds: da_goi.append(ds) or {"loaded": len(ds), "skipped": []})
    with SessionLocal() as db:
        user = User(email=f"test_{uuid.uuid4().hex[:10]}@example.com",
                    password_hash=hash_password("MatKhauTest123"), role="MODERATOR", status="ACTIVE")
        db.add(user)
        db.commit()
        db.refresh(user)
        uid = user.user_id
    rid = None
    try:
        with SessionLocal() as db:
            rule = rule_service.tao_luat(
                db,
                RuleBody(violation_type="FAKE_NEWS", match_type="PHRASE", min_risk="HIGH",
                         content=f"cụm thử {uuid.uuid4().hex[:8]}"),
                uid,
            )
            rid, ma = rule.rule_id, rule.rule_code
        assert da_goi
        assert ma in [r["code"] for r in da_goi[-1]]
    finally:
        with SessionLocal() as db:
            if rid is not None:
                db.query(RuleHistory).filter(RuleHistory.rule_id == rid).delete(synchronize_session=False)
                db.query(Rule).filter(Rule.rule_id == rid).delete(synchronize_session=False)
            db.query(SystemLog).filter(SystemLog.actor_id == uid).delete(synchronize_session=False)
            db.query(User).filter(User.user_id == uid).delete(synchronize_session=False)
            db.commit()


def test_dong_bo_that_bai_khong_nem_loi(monkeypatch):
    def loi(danh_sach):
        raise HTTPException(503, "Dịch vụ tắt")

    monkeypatch.setattr(ai_client, "nap_lai_luat", loi)
    with SessionLocal() as db:
        assert dong_bo_luat.dong_bo(db) is False


def _phan_hoi(trang_thai_luat, luat_khop):
    return {"risk_level": "HIGH" if luat_khop else "LOW",
            "content_type": "FAKE_NEWS" if luat_khop else "NONE",
            "result_status": "INCOMPLETE",
            "details": {"branches": {"rules": trang_thai_luat}},
            "matched_rules": luat_khop}


def test_tu_dong_day_luat_khi_ai_chua_nap_luat(monkeypatch):
    phan_hoi = [_phan_hoi("chua_nap", []), _phan_hoi("ok", [{"code": "LM0001", "content": "x"}])]
    so_lan = []
    monkeypatch.setattr(ai_client, "phan_tich", lambda van_ban: so_lan.append(1) or phan_hoi[len(so_lan) - 1])
    monkeypatch.setattr(dong_bo_luat, "dong_bo", lambda db: True)
    with SessionLocal() as db:
        kq = analyze_service.kiem_tra(db, "Văn bản thử", None)
    assert len(so_lan) == 2
    assert kq["risk_level"] == "HIGH"
    assert kq["matched_rules"] == [{"code": "LM0001", "content": "x"}]


def test_khong_day_lai_khi_ai_da_nap_luat(monkeypatch):
    so_lan = []
    monkeypatch.setattr(ai_client, "phan_tich", lambda van_ban: so_lan.append(1) or _phan_hoi("ok", []))
    monkeypatch.setattr(dong_bo_luat, "dong_bo", lambda db: (_ for _ in ()).throw(AssertionError("không được đồng bộ")))
    with SessionLocal() as db:
        analyze_service.kiem_tra(db, "Văn bản thử", None)
    assert len(so_lan) == 1

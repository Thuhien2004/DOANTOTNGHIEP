"""Kiểm tra quản lý luật mẫu và chấp nhận đề xuất luật (mục 5.2.3)."""
import uuid

from app.core.db import SessionLocal
from app.core.security import create_access_token, hash_password
from app.main import app
from app.models.contribution import Contribution
from app.models.rule import Rule, RuleHistory
from app.models.system_log import SystemLog
from app.models.user import User
from fastapi.testclient import TestClient
from sqlalchemy import or_

client = TestClient(app)


def _tao_user(role: str) -> User:
    email = f"test_{uuid.uuid4().hex[:10]}@example.com"
    with SessionLocal() as db:
        user = User(email=email, password_hash=hash_password("MatKhauTest123"), role=role, status="ACTIVE")
        db.add(user)
        db.commit()
        db.refresh(user)
        return user


def _header(user: User) -> dict:
    return {"Authorization": f"Bearer {create_access_token(user.user_id, user.role)}"}


def _don_dep(user_ids, rule_ids=(), contribution_ids=()):
    with SessionLocal() as db:
        ids = [r.rule_id for r in db.query(Rule).filter(
            or_(Rule.rule_id.in_(list(rule_ids)), Rule.contribution_id.in_(list(contribution_ids)))).all()]
        db.query(RuleHistory).filter(RuleHistory.rule_id.in_(ids)).delete(synchronize_session=False)
        db.query(Rule).filter(Rule.rule_id.in_(ids)).delete(synchronize_session=False)
        db.query(Contribution).filter(Contribution.contribution_id.in_(list(contribution_ids))).delete(
            synchronize_session=False)
        db.query(SystemLog).filter(SystemLog.actor_id.in_(list(user_ids))).delete(synchronize_session=False)
        db.query(User).filter(User.user_id.in_(list(user_ids))).delete(synchronize_session=False)
        db.commit()


def test_quan_ly_luat_tao_sua_tat_va_lich_su():
    mod = _tao_user("MODERATOR")
    h = _header(mod)
    noi_dung = f"cụm thử {uuid.uuid4().hex[:8]}"
    rule_ids = []
    try:
        r = client.post("/api/rules", headers=h,
                        json={"violation_type": "TOXIC", "match_type": "PHRASE",
                              "min_risk": "HIGH", "content": noi_dung})
        assert r.status_code == 201
        rid = r.json()["rule_id"]
        rule_ids.append(rid)
        assert r.json()["code"].startswith("LM")

        r = client.post("/api/rules/check", headers=h,
                        json={"violation_type": "TOXIC", "match_type": "PHRASE", "content": noi_dung})
        assert r.status_code == 200
        assert r.json()["valid"] is False

        r = client.put(f"/api/rules/{rid}", headers=h,
                       json={"violation_type": "TOXIC", "match_type": "PHRASE",
                             "min_risk": "MEDIUM", "content": noi_dung + " mới"})
        assert r.status_code == 200
        assert r.json()["min_risk"] == "MEDIUM"

        r = client.patch(f"/api/rules/{rid}/status", headers=h, json={"status": "INACTIVE"})
        assert r.status_code == 200
        assert r.json()["status"] == "INACTIVE"

        r = client.get(f"/api/rules/{rid}/history", headers=h)
        assert r.status_code == 200
        assert [i["action"] for i in r.json()["items"]] == ["CREATE", "UPDATE", "DEACTIVATE"]

        r = client.get("/api/rules?status=INACTIVE", headers=h)
        assert any(x["rule_id"] == rid for x in r.json()["items"])
    finally:
        _don_dep([mod.user_id], rule_ids=rule_ids)


def test_chap_nhan_de_xuat_luat_tao_luat_that():
    mod = _tao_user("MODERATOR")
    nguoi = _tao_user("USER")
    noi_dung = f"đề xuất {uuid.uuid4().hex[:8]}"
    with SessionLocal() as db:
        c = Contribution(user_id=nguoi.user_id, type="RULE_PROPOSAL", content=noi_dung,
                         suggested_label="TOXIC", status="PENDING")
        db.add(c)
        db.commit()
        db.refresh(c)
        cid = c.contribution_id
    try:
        r = client.post(f"/api/moderation/contributions/{cid}/decision", headers=_header(mod),
                        json={"decision": "ACCEPT", "match_type": "PHRASE", "min_risk": "HIGH"})
        assert r.status_code == 200
        assert r.json()["status"] == "ACCEPTED"

        with SessionLocal() as db:
            luat = db.query(Rule).filter(Rule.contribution_id == cid).first()
            assert luat is not None
            assert luat.content == noi_dung
            assert luat.violation_type == "TOXIC"
            rule_ids = [luat.rule_id]
        assert rule_ids
    finally:
        _don_dep([mod.user_id, nguoi.user_id], contribution_ids=[cid])

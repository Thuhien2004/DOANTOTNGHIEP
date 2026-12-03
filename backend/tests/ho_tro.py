"""Hàm dùng chung cho kiểm thử các tính năng nâng cao."""
import json
import uuid
from datetime import datetime

from app.core.db import SessionLocal
from app.core.security import create_access_token, hash_password
from app.models.check_history import CheckHistory
from app.models.user import User


def tao_user(role: str = "USER") -> User:
    with SessionLocal() as db:
        u = User(email=f"test_{uuid.uuid4().hex[:10]}@example.com", password_hash=hash_password("MatKhauTest123"),
                 role=role, status="ACTIVE")
        db.add(u)
        db.commit()
        db.refresh(u)
        return u


def tieu_de(user: User) -> dict:
    return {"Authorization": f"Bearer {create_access_token(user.user_id, user.role)}"}


def tao_luot(user_id: int, mv: int, van_ban: str = "Văn bản thử", muc: str | None = "HIGH", p: float | None = 0.9,
             thoi_gian: datetime | None = None, loai: str = "FAKE_NEWS") -> int:
    with SessionLocal() as db:
        luot = CheckHistory(user_id=user_id, input_text=van_ban, risk_level=muc, content_type=loai,
                            result_status="COMPLETE" if muc else "UNASSESSED", details=json.dumps({"p_combined": p}), model_version_id=mv)
        if thoi_gian:
            luot.created_at = thoi_gian
        db.add(luot)
        db.commit()
        db.refresh(luot)
        return luot.history_id

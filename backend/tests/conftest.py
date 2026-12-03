"""Chuyển toàn bộ kiểm thử sang database TinGiaDB_Test, không chạm TinGiaDB thật,
và không cho kiểm thử gọi tới Dịch vụ AI đang chạy thật."""
import os
import re

from app.core.config import get_settings

_chuoi_goc = get_settings().db_connection
_chuoi_kiem_thu = re.sub(r"(?i)database=TinGiaDB(?=;|$)", "DATABASE=TinGiaDB_Test", _chuoi_goc)
if _chuoi_kiem_thu == _chuoi_goc or "TinGiaDB_Test" not in _chuoi_kiem_thu:
    raise RuntimeError("Không đổi được sang database kiểm thử; dừng để tránh chạm TinGiaDB thật.")
os.environ["DB_CONNECTION"] = _chuoi_kiem_thu
os.environ["AI_SERVICE_URL"] = "http://127.0.0.1:9"  # cổng không có dịch vụ nào
get_settings.cache_clear()

import uuid  # noqa: E402

import pytest  # noqa: E402


@pytest.fixture(autouse=True)
def _dat_lai_gioi_han():
    """Mỗi test bắt đầu với bộ đếm giới hạn tần suất trống."""
    from app.core.gioi_han import dat_lai
    dat_lai()
    yield
    dat_lai()


@pytest.fixture(scope="session")
def mo_hinh_thu():
    """Một phiên bản mô hình tạm để gắn vào các lượt kiểm tra thử; dọn sạch khi hết phiên kiểm thử."""
    from app.core.db import SessionLocal
    from app.core.security import hash_password
    from app.models.user import User
    from sqlalchemy import text

    ma = uuid.uuid4().hex[:10]
    with SessionLocal() as db:
        u = User(email=f"mh_{ma}@example.com", password_hash=hash_password("MatKhauTest123"), role="USER",
                 status="ACTIVE")
        db.add(u)
        db.flush()
        ds = db.execute(text("INSERT INTO dataset_versions (version_code, sample_count, storage_path, created_by) "
                             "OUTPUT INSERTED.dataset_version_id VALUES (:vc, 1, 'test', :u)"),
                        {"vc": ma, "u": u.user_id}).scalar()
        mv = db.execute(text("INSERT INTO model_versions (version_code, dataset_version_id, model_path, evaluation, "
                             "passed, status) OUTPUT INSERTED.model_version_id VALUES (:vc, :ds, 'test', '{}', 1, "
                             "'CANDIDATE')"), {"vc": ma, "ds": ds}).scalar()
        db.commit()
        info = {"mv": mv, "ds": ds, "user": u.user_id}
    yield info
    with SessionLocal() as db:
        db.execute(text("DELETE FROM shared_results WHERE history_id IN "
                        "(SELECT history_id FROM check_history WHERE model_version_id=:m)"), {"m": mv})
        db.execute(text("DELETE FROM check_history WHERE model_version_id=:m"), {"m": mv})
        db.execute(text("DELETE FROM model_versions WHERE model_version_id=:m"), {"m": mv})
        db.execute(text("DELETE FROM dataset_versions WHERE dataset_version_id=:d"), {"d": ds})
        db.commit()

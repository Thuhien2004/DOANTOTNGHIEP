"""Kiểm tra huấn luyện nền với mã 202 và 409 (mục 5.4.4), dùng hậu trường giả."""
import json
import threading
import uuid

import pytest
from app.core.db import SessionLocal
from app.core.security import create_access_token, hash_password
from app.main import app
from app.models.admin_tables import DatasetVersion, ModelVersion
from app.models.contribution import Contribution
from app.models.system_log import SystemLog
from app.models.user import User
from app.services import huan_luyen_service as hl
from app.services.hau_truong import KetQuaHuanLuyen, LoiHuanLuyen
from fastapi.testclient import TestClient

client = TestClient(app)
KET_QUA = KetQuaHuanLuyen("models/test", {"macro_f1": 0.9, "recall_risk": 0.95, "ece": 0.03}, True)


class HauTruongGia:
    def __init__(self, ket_qua=None, loi=None, cho=None):
        self.ket_qua, self.loi, self.cho = ket_qua, loi, cho
        self.so_dong = None

    def chay(self, vao, ra, ma_dang_chay):
        if self.cho is not None:
            self.cho.wait(10)
        if self.loi is not None:
            raise self.loi
        self.so_dong = len((vao / "du_lieu.jsonl").read_text(encoding="utf-8").splitlines())
        return self.ket_qua


def _tao_admin() -> User:
    email = f"test_{uuid.uuid4().hex[:10]}@example.com"
    with SessionLocal() as db:
        user = User(email=email, password_hash=hash_password("MatKhauTest123"), role="ADMIN", status="ACTIVE")
        db.add(user)
        db.commit()
        db.refresh(user)
        return user


def _them(user_id: int, loai: str):
    with SessionLocal() as db:
        db.add(Contribution(user_id=user_id, type=loai, content="Nội dung thử nghiệm",
                            suggested_label="TOXIC", status="ACCEPTED", reviewer_id=user_id))
        db.commit()


def _don(admin_id: int):
    with SessionLocal() as db:
        ds_ids = [d.dataset_version_id for d in
                  db.query(DatasetVersion).filter(DatasetVersion.created_by == admin_id)]
        if ds_ids:
            db.query(ModelVersion).filter(ModelVersion.dataset_version_id.in_(ds_ids)).delete(
                synchronize_session=False)
            db.query(Contribution).filter(Contribution.dataset_version_id.in_(ds_ids),
                                          Contribution.user_id != admin_id).update(
                {"dataset_version_id": None}, synchronize_session=False)
        db.query(Contribution).filter(Contribution.user_id == admin_id).delete(synchronize_session=False)
        if ds_ids:
            db.query(DatasetVersion).filter(DatasetVersion.dataset_version_id.in_(ds_ids)).delete(
                synchronize_session=False)
        db.query(SystemLog).filter(SystemLog.actor_id == admin_id).delete(synchronize_session=False)
        db.query(User).filter(User.user_id == admin_id).delete(synchronize_session=False)
        db.commit()


@pytest.fixture
def moi_truong(monkeypatch, tmp_path):
    admin = _tao_admin()
    goc = hl._lay_dong_gop
    monkeypatch.setattr(hl, "_lay_dong_gop", lambda db: [c for c in goc(db) if c.user_id == admin.user_id])
    monkeypatch.setattr(hl, "_thu_muc_goc", lambda: tmp_path)
    h = {"Authorization": f"Bearer {create_access_token(admin.user_id, admin.role)}"}
    yield admin, h
    hl.cho_xong()
    _don(admin.user_id)


def test_chua_cau_hinh_hau_truong_tra_503(moi_truong, monkeypatch):
    admin, h = moi_truong
    monkeypatch.setattr(hl, "lay_hau_truong", lambda: None)
    assert client.post("/api/admin/model/train", headers=h).status_code == 503
    assert not hl.dang_chay()


def test_khong_co_du_lieu_tra_409(moi_truong, monkeypatch):
    admin, h = moi_truong
    monkeypatch.setattr(hl, "lay_hau_truong", lambda: HauTruongGia(KET_QUA))
    r = client.post("/api/admin/model/train", headers=h)
    assert r.status_code == 409
    assert not hl.dang_chay()


def test_vong_thanh_cong_luu_ung_vien_va_danh_dau_dong_gop(moi_truong, monkeypatch):
    admin, h = moi_truong
    gia = HauTruongGia(KET_QUA)
    monkeypatch.setattr(hl, "lay_hau_truong", lambda: gia)
    _them(admin.user_id, "NEW_SAMPLE")
    _them(admin.user_id, "RULE_PROPOSAL")
    r = client.post("/api/admin/model/train", headers=h)
    assert r.status_code == 202
    assert r.json()["status"] == "RUNNING"
    hl.cho_xong()
    assert not hl.dang_chay()
    assert gia.so_dong == 1
    with SessionLocal() as db:
        ds = db.query(DatasetVersion).filter(DatasetVersion.created_by == admin.user_id).one()
        assert ds.sample_count == 1
        mv = db.query(ModelVersion).filter(ModelVersion.dataset_version_id == ds.dataset_version_id).one()
        assert mv.status == "CANDIDATE" and mv.passed is True
        assert json.loads(mv.evaluation)["macro_f1"] == 0.9
        da_dung = db.query(Contribution).filter(Contribution.user_id == admin.user_id,
                                                Contribution.type == "NEW_SAMPLE").one()
        assert da_dung.dataset_version_id == ds.dataset_version_id
        de_xuat = db.query(Contribution).filter(Contribution.user_id == admin.user_id,
                                                Contribution.type == "RULE_PROPOSAL").one()
        assert de_xuat.dataset_version_id is None
        assert db.query(SystemLog).filter(SystemLog.actor_id == admin.user_id,
                                          SystemLog.action == "TRAIN_DONE").count() == 1


def test_dang_chay_thi_yeu_cau_tiep_tra_409(moi_truong, monkeypatch):
    admin, h = moi_truong
    cho = threading.Event()
    monkeypatch.setattr(hl, "lay_hau_truong", lambda: HauTruongGia(KET_QUA, cho=cho))
    _them(admin.user_id, "NEW_SAMPLE")
    try:
        assert client.post("/api/admin/model/train", headers=h).status_code == 202
        assert hl.dang_chay()
        assert client.post("/api/admin/model/train", headers=h).status_code == 409
    finally:
        cho.set()
        hl.cho_xong()
    assert not hl.dang_chay()


def test_vong_loi_khong_mat_dong_gop_va_ghi_nhat_ky(moi_truong, monkeypatch):
    admin, h = moi_truong
    monkeypatch.setattr(hl, "lay_hau_truong", lambda: HauTruongGia(loi=LoiHuanLuyen("Lỗi thử nghiệm")))
    _them(admin.user_id, "NEW_SAMPLE")
    assert client.post("/api/admin/model/train", headers=h).status_code == 202
    hl.cho_xong()
    assert not hl.dang_chay()
    with SessionLocal() as db:
        assert db.query(DatasetVersion).filter(DatasetVersion.created_by == admin.user_id).count() == 0
        dong_gop = db.query(Contribution).filter(Contribution.user_id == admin.user_id).one()
        assert dong_gop.dataset_version_id is None
        assert db.query(SystemLog).filter(SystemLog.actor_id == admin.user_id,
                                          SystemLog.action == "TRAIN_FAILED").count() == 1

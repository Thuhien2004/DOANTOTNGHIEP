"""Kiểm tra các endpoint sức khỏe của Backend (mục 5.2.1)."""
from app.main import app
from fastapi.testclient import TestClient

client = TestClient(app)


def test_health_tra_ve_ok():
    response = client.get("/health")
    assert response.status_code == 200
    assert response.json() == {"status": "ok"}


def test_health_db_ket_noi_thanh_cong():
    response = client.get("/health/db")
    assert response.status_code == 200
    assert response.json() == {"status": "ok", "database": "TinGiaDB_Test"}

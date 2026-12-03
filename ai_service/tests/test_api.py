"""Kiểm tra hợp đồng API của Dịch vụ AI (mục 5.4.1)."""
from app.main import app
from fastapi.testclient import TestClient

client = TestClient(app)


def test_health_tra_ve_ok():
    r = client.get("/health")
    assert r.status_code == 200
    assert r.json()["status"] == "ok"


def test_analyze_dung_hop_dong():
    r = client.post("/ai/analyze", json={"text": "Văn bản thử"})
    assert r.status_code == 200
    data = r.json()
    assert set(data) == {"risk_level", "content_type", "result_status", "details", "spans", "explanation",
                         "matched_rules", "evidence", "claims"}
    assert data["result_status"] == "UNASSESSED"
    assert data["risk_level"] is None


def test_analyze_tu_choi_van_ban_rong():
    assert client.post("/ai/analyze", json={"text": ""}).status_code == 422

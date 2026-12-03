"""Kiểm tra nạp hai mô hình và phân tích một văn bản (mục 5.4.2)."""
import pytest
from app.config import get_settings
from app.main import app, kho
from fastapi.testclient import TestClient

CAU_HINH = get_settings()
THU_MUC_OK = (
    CAU_HINH.thu_muc_mo_hinh(CAU_HINH.fake_model_name).exists()
    and CAU_HINH.thu_muc_mo_hinh(CAU_HINH.toxic_model_name).exists()
)
pytestmark = pytest.mark.skipif(not THU_MUC_OK, reason="Thiếu thư mục mô hình")

client = TestClient(app)
VAN_BAN = "Bộ Y tế vừa công bố thông tin mới về tình hình dịch bệnh tại các tỉnh phía Nam."


@pytest.fixture(scope="module")
def da_nap():
    r = client.post("/ai/model/load", json={})
    assert r.status_code == 200, r.text
    yield r.json()
    kho.giai_phong()


def test_nap_thanh_cong(da_nap):
    assert da_nap["loaded"] is True
    assert client.get("/health").json()["model_loaded"] is True
    print("Thiết bị:", da_nap["device"], "| Thời gian nạp:", da_nap["load_seconds"],
          "s | VRAM:", da_nap["vram_mb"], "MB")


def test_phan_tich_hop_le(da_nap):
    r = client.post("/ai/analyze", json={"text": VAN_BAN})
    assert r.status_code == 200
    d = r.json()
    assert d["result_status"] == "INCOMPLETE"
    assert d["risk_level"] in ("LOW", "MEDIUM", "HIGH")
    assert d["content_type"] in ("FAKE_NEWS", "TOXIC", "BOTH", "NONE")
    assert 0.0 <= d["details"]["p_toxic"] <= 1.0
    assert 0.0 <= d["details"]["p_fake"] <= 1.0


def test_phan_tich_on_dinh(da_nap):
    a = client.post("/ai/analyze", json={"text": VAN_BAN}).json()["details"]["p_combined"]
    b = client.post("/ai/analyze", json={"text": VAN_BAN}).json()["details"]["p_combined"]
    assert a == pytest.approx(b)

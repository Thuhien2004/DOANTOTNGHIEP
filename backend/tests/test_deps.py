"""Kiểm tra chặn truy cập khi thiếu hoặc sai token (mục 5.2.1)."""
from app.core.deps import get_current_user, require_role
from app.models.user import User
from fastapi import Depends, FastAPI
from fastapi.testclient import TestClient

app = FastAPI()


@app.get("/rieng-tu")
def rieng_tu(user: User = Depends(get_current_user)):
    return {"ok": True}


@app.get("/quan-tri")
def quan_tri(user: User = Depends(require_role("ADMIN"))):
    return {"ok": True}


client = TestClient(app)


def test_thieu_token_bi_tu_choi():
    assert client.get("/rieng-tu").status_code == 401


def test_token_sai_bi_tu_choi():
    response = client.get("/rieng-tu", headers={"Authorization": "Bearer abc.def.ghi"})
    assert response.status_code == 401

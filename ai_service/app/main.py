"""Dịch vụ AI: phát hiện tin giả và nội dung độc hại (mục 5.4)."""
import logging
import threading
from contextlib import asynccontextmanager

from fastapi import FastAPI, HTTPException

from app.config import get_settings
from app.engine import google_factcheck, mo_hinh_chon
from app.engine.bang_chung import KhoBangChung
from app.engine.gemini import YKienPhu
from app.engine.kho import KhoMoHinh
from app.engine.luat import KhoLuat
from app.engine.phan_tich import phan_tich
from app.schemas import (
    AnalyzeRequest,
    AnalyzeResponse,
    EvidenceConfigRequest,
    EvidenceConfigResponse,
    LoadRequest,
    LoadResponse,
    RulesReloadRequest,
    RulesReloadResponse,
)

log = logging.getLogger(__name__)
kho = KhoMoHinh()
kho_luat = KhoLuat()
kho_bc = KhoBangChung()
# Nguồn đối chiếu cục bộ đang bật (True), tắt (False) hoặc chưa được Backend cấu hình (None).
cau_hinh_nguon: dict[str, bool | None] = {"bat": None}
y_kien_phu = YKienPhu(get_settings().gemini_api_key, get_settings().gemini_model)


def _nap_khi_khoi_dong() -> None:
    da_chon = mo_hinh_chon.doc()  # bản đã chọn ở trang quản trị (nếu có); không có hoặc hỏng thì theo .env
    for ten in ([da_chon, None] if da_chon else [None]):
        try:
            nap_mo_hinh(LoadRequest(fake_model=ten))
            log.info("Đã tự nạp mô hình khi khởi động (%s)", ten or "theo .env")
            return
        except Exception as loi:  # không để lỗi nạp làm dịch vụ không khởi động được; có thể nạp lại bằng /ai/model/load
            log.error("Không tự nạp được mô hình khi khởi động (%s): %s", ten or "theo .env", getattr(loi, "detail", loi))


@asynccontextmanager
async def _vong_doi(_app: FastAPI):
    if get_settings().tu_nap_mo_hinh:  # nạp nền để /health trả lời ngay; nạp xong mới phân tích được
        threading.Thread(target=_nap_khi_khoi_dong, name="tu-nap-mo-hinh", daemon=True).start()
    yield


app = FastAPI(
    title="Dịch vụ AI - Phát hiện tin giả và nội dung độc hại",
    version="0.1.0",
    lifespan=_vong_doi,
)


@app.get("/health")
def health() -> dict:
    """Kiểm tra dịch vụ AI đang chạy, trạng thái nạp mô hình, luật mẫu, bộ đối chiếu và cấu hình nguồn."""
    return {"status": "ok", "model_loaded": kho.da_nap, "rules_loaded": kho_luat.da_nap,
            "evidence_loaded": kho_bc.da_nap, "evidence_enabled": cau_hinh_nguon["bat"],
            "external_articles": dict(kho_bc.so_bai_ngoai)}


@app.post("/ai/model/load", response_model=LoadResponse)
def nap_mo_hinh(body: LoadRequest) -> LoadResponse:
    """Nạp (hoặc nạp lại) mô hình. Mô hình cũ chỉ bị thay sau khi mô hình mới nạp xong.
    Bộ đối chiếu bằng chứng nạp kèm; thiếu dữ liệu thì không làm hỏng việc nạp mô hình chính."""
    settings = get_settings()
    try:
        ket_qua = kho.nap(settings, body.fake_model)
    except ValueError as loi:
        raise HTTPException(status_code=400, detail=str(loi))
    except FileNotFoundError as loi:
        raise HTTPException(status_code=404, detail=str(loi))
    if body.fake_model:  # chỉ nhớ sau khi nạp thành công, để khởi động lại không rơi vào một bản hỏng
        mo_hinh_chon.luu(body.fake_model)

    da_nap_bc, ghi_chu = False, None
    try:
        kho_bc.nap(settings)
        da_nap_bc = True
    except FileNotFoundError as loi:
        ghi_chu = str(loi)
    except Exception:
        log.exception("Không nạp được bộ đối chiếu bằng chứng")
        ghi_chu = "Lỗi khi nạp bộ đối chiếu bằng chứng"
    return LoadResponse(**ket_qua, evidence_loaded=da_nap_bc, evidence_note=ghi_chu)


@app.post("/ai/rules/reload", response_model=RulesReloadResponse)
def nap_lai_luat(body: RulesReloadRequest) -> RulesReloadResponse:
    """Thay toàn bộ danh sách luật mẫu đang áp dụng; luật không hợp lệ bị bỏ qua và được báo lại."""
    return RulesReloadResponse(**kho_luat.nap([r.model_dump() for r in body.rules]))


@app.post("/ai/evidence/config", response_model=EvidenceConfigResponse)
def cau_hinh_bang_chung(body: EvidenceConfigRequest) -> EvidenceConfigResponse:
    """Backend báo nguồn đối chiếu cục bộ đang bật hay tắt."""
    cau_hinh_nguon["bat"] = body.enabled
    return EvidenceConfigResponse(enabled=body.enabled)


@app.get("/ai/gemini/config")
def doc_cau_hinh_ngoai() -> dict:
    return {"enabled": y_kien_phu.bat, "key_configured": y_kien_phu.co_khoa}


@app.post("/ai/gemini/config", response_model=EvidenceConfigResponse)
def cau_hinh_ngoai(body: EvidenceConfigRequest) -> EvidenceConfigResponse:
    """Bật/tắt nhánh ý kiến phụ từ mô hình ngoài. Bật khi chưa có khóa thì từ chối."""
    if body.enabled and not y_kien_phu.co_khoa:
        raise HTTPException(status_code=409, detail="Chưa cấu hình khóa cho nhánh ý kiến phụ")
    y_kien_phu.dat(body.enabled)
    return EvidenceConfigResponse(enabled=y_kien_phu.bat)


@app.post("/ai/evidence/external/reload")
def nap_lai_nguon_ngoai() -> dict:
    """Dựng lại chỉ mục nguồn ngoài sau khi chạy lại bộ thu thập bài (không nạp lại mô hình)."""
    if not kho_bc.da_nap:
        raise HTTPException(status_code=409, detail="Chưa nạp bộ đối chiếu; hãy nạp mô hình trước")
    return {"loaded": True, **kho_bc.nap_nguon_ngoai(get_settings())}


@app.post("/ai/analyze", response_model=AnalyzeResponse)
def analyze(body: AnalyzeRequest) -> AnalyzeResponse:
    kq = phan_tich(kho, body.text, kho_luat, kho_bc, cau_hinh_nguon["bat"], y_kien_phu)
    _gan_nhan_nguon(kq)
    _them_kiem_chung(kq, body.text)
    _them_google(kq, body.text)
    return AnalyzeResponse(**kq)


def _gan_nhan_nguon(kq: dict) -> None:
    """Bằng chứng lấy từ kho bài chính thống đã thu thập thì ghi rõ nguồn ở đầu đoạn trích (ví dụ trang của trường)."""
    for e in kq["evidence"]:
        ten = kho_bc.ten_nguon(e["source"])
        if ten and not e["snippet"].startswith("["):
            e["snippet"] = f"[{ten}] {e['snippet']}"


def _them_kiem_chung(kq: dict, van_ban: str) -> None:
    """Bài kiểm chứng đã thu thập (tingia.gov.vn, mục Giả - Thật...): chỉ thêm để hiển thị, không đổi mức rủi ro."""
    if cau_hinh_nguon["bat"] is False or kq["result_status"] == "UNASSESSED":
        return
    try:
        muc = [{"source": m["source"], "snippet": m["snippet"]} for m in kho_bc.tim_kiem_chung(van_ban)]
    except Exception:
        log.exception("Tra cứu bài kiểm chứng lỗi")
        kq["details"]["kiem_chung_ngoai"] = "loi"
        return
    kq["evidence"] = list(kq["evidence"]) + muc
    kq["details"]["kiem_chung_ngoai"] = "ok" if muc else "khong_tim_thay"


def _them_google(kq: dict, van_ban: str) -> None:
    """Nguồn bổ sung Google Fact Check: chỉ thêm bằng chứng để hiển thị; lỗi không làm hỏng kết quả."""
    cfg = get_settings()
    if not cfg.google_factcheck_key or kq["result_status"] == "UNASSESSED":
        return
    try:
        muc = google_factcheck.tim(van_ban, cfg.google_factcheck_key, cfg.google_factcheck_language)
        kq["evidence"] = list(kq["evidence"]) + muc
        kq["details"]["google_factcheck"] = "ok" if muc else "khong_tim_thay"
    except Exception as loi:  # không ghi chi tiết lỗi vì có thể chứa địa chỉ kèm khóa
        log.warning("Google Fact Check lỗi: %s", type(loi).__name__)
        kq["details"]["google_factcheck"] = "loi"

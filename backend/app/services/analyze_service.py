"""Nghiệp vụ kiểm tra văn bản: gọi Dịch vụ AI, ghép kết quả, lưu lịch sử (mục 5.2.2, 5.4)."""
import json

from sqlalchemy import text
from sqlalchemy.orm import Session

from app.ai_client import client as ai_client
from app.models.check_history import CheckHistory
from app.services import dong_bo_luat, dong_bo_nguon, phan_doan, thong_bao_truong, tin_tuong_tu, tu_van

LY_DO_CHUA_DAY_DU = "chưa đối chiếu bằng chứng và luật mẫu"
PHAN_THIEU_MAC_DINH = "đối chiếu bằng chứng và luật mẫu"
LY_DO_CHUA_SAN_SANG = "dịch vụ phân tích chưa sẵn sàng"
# Các phần của kết quả được lưu cùng details để xem lại đầy đủ (mục 3.10, bảng check_history)
CHI_TIET_LUU_THEM = ("spans", "explanation", "matched_rules", "evidence", "claims")
CANH_BAO_KHONG_LUU = "Chưa có phiên bản mô hình đang chạy nên kết quả này chưa được lưu vào lịch sử."


def _mo_hinh_dang_chay(db: Session) -> int | None:
    return db.execute(
        text("SELECT TOP 1 model_version_id FROM model_versions WHERE status = 'ACTIVE'")
    ).scalar()


def _ly_do(trang_thai: str, thieu: list[str]) -> str | None:
    if trang_thai == "INCOMPLETE":
        return ("chưa đánh giá được " + "; ".join(thieu)) if thieu else LY_DO_CHUA_DAY_DU
    if trang_thai == "UNASSESSED":
        return LY_DO_CHUA_SAN_SANG
    return None


def ly_do_va_khuyen_nghi(content_type: str, risk_level: str | None, trang_thai: str,
                         details: dict | None) -> tuple[str | None, list[str]]:
    """Lý do chưa đầy đủ và khuyến nghị, dùng chung cho kiểm tra mới và xem lại kết quả đã lưu."""
    thieu = [str(t) for t in (details or {}).get("ly_do_thieu", [])]
    khuyen_nghi = tu_van.khuyen_nghi(
        content_type, risk_level, trang_thai, "; ".join(thieu) if thieu else PHAN_THIEU_MAC_DINH
    )
    return _ly_do(trang_thai, thieu), khuyen_nghi


def _goi_ai(db: Session, van_ban: str) -> dict:
    """Gọi Dịch vụ AI; nếu Dịch vụ AI báo chưa nạp luật hoặc chưa cấu hình nguồn (vừa khởi động lại)
    thì đẩy cấu hình rồi phân tích lại."""
    ai = ai_client.phan_tich(van_ban)
    nhanh = (ai.get("details") or {}).get("branches") or {}
    da_day = False
    if nhanh.get("rules") == "chua_nap" and dong_bo_luat.dong_bo(db):
        da_day = True
    if nhanh.get("evidence") == "chua_cau_hinh" and dong_bo_nguon.dong_bo(db):
        da_day = True
    if da_day:
        ai = ai_client.phan_tich(van_ban)
    return ai


def _phan_tich(db: Session, van_ban: str) -> dict:
    """Văn bản ngắn gọi một lần; bài dài chia đoạn, phân tích riêng từng đoạn rồi gộp."""
    if len(van_ban) <= phan_doan.TOI_DA_MOI_DOAN:
        return _goi_ai(db, van_ban)
    khoang = phan_doan.chia_doan(van_ban)[:phan_doan.TOI_DA_SO_DOAN]
    return phan_doan.gop([_goi_ai(db, van_ban[a:b]) for a, b in khoang], khoang)


def kiem_tra(db: Session, van_ban: str, user_id: int | None) -> dict:
    ai = _phan_tich(db, van_ban)
    trang_thai = ai["result_status"]
    ly_do, khuyen_nghi = ly_do_va_khuyen_nghi(
        ai["content_type"], ai["risk_level"], trang_thai, ai.get("details")
    )
    ket_qua = {
        "text": van_ban,
        "risk_level": ai["risk_level"],
        "content_type": ai["content_type"],
        "result_status": trang_thai,
        "incomplete_reason": ly_do,
        "warning": None,
        "history_id": None,
        "spans": ai.get("spans", []),
        "explanation": ai.get("explanation"),
        "matched_rules": ai.get("matched_rules", []),
        "evidence": ai.get("evidence", []),
        "claims": ai.get("claims", []),
        "advice": khuyen_nghi,
        "similar_checks": tin_tuong_tu.tim(db, van_ban),
        "school_notice": thong_bao_truong.tao(van_ban, ai.get("evidence", []), trang_thai, ai.get("claims", [])),
    }
    if user_id is None:
        return ket_qua

    mo_hinh = _mo_hinh_dang_chay(db)
    if mo_hinh is None:
        ket_qua["warning"] = CANH_BAO_KHONG_LUU
        return ket_qua

    luot = CheckHistory(
        user_id=user_id,
        input_text=van_ban,
        risk_level=ai["risk_level"],
        content_type=ai["content_type"],
        result_status=trang_thai,
        details=json.dumps(
            {**ai.get("details", {}), **{k: ket_qua[k] for k in CHI_TIET_LUU_THEM}},
            ensure_ascii=False,
        ),
        model_version_id=mo_hinh,
    )
    db.add(luot)
    db.commit()
    db.refresh(luot)
    ket_qua["history_id"] = luot.history_id
    return ket_qua

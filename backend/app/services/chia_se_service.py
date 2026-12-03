"""Chia sẻ kết quả bằng liên kết chỉ đọc. Mặc định ẩn văn bản gốc; có thể thu hồi bất cứ lúc nào."""
import json
import secrets

from fastapi import HTTPException, status
from sqlalchemy.orm import Session

from app.models.check_history import CheckHistory
from app.models.nang_cao import SharedResult
from app.services import log_service, thong_bao_truong
from app.services.analyze_service import ly_do_va_khuyen_nghi

KHONG_TIM_THAY = "Không tìm thấy liên kết chia sẻ hoặc liên kết đã bị thu hồi."


def tao(db: Session, user_id: int, history_id: int, hide_text: bool) -> SharedResult:
    luot = db.query(CheckHistory).filter(CheckHistory.history_id == history_id,
                                         CheckHistory.user_id == user_id).first()
    if luot is None:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "Không tìm thấy kết quả kiểm tra")
    chia_se = SharedResult(token=secrets.token_urlsafe(24), history_id=history_id, hide_text=hide_text,
                           created_by=user_id)
    db.add(chia_se)
    db.flush()
    log_service.ghi_nhat_ky(db, "RESULT_SHARE", actor_id=user_id, target=f"history:{history_id}",
                            detail={"hide_text": hide_text})
    db.commit()
    db.refresh(chia_se)
    return chia_se


def thu_hoi(db: Session, user_id: int, token: str) -> None:
    c = db.query(SharedResult).filter(SharedResult.token == token, SharedResult.created_by == user_id).first()
    if c is None:
        raise HTTPException(status.HTTP_404_NOT_FOUND, KHONG_TIM_THAY)
    c.revoked = True
    log_service.ghi_nhat_ky(db, "RESULT_UNSHARE", actor_id=user_id, target=f"history:{c.history_id}")
    db.commit()


def _an_noi_dung_cau(cau: dict) -> dict:
    bc = cau.get("evidence") or {}
    return {"status": cau.get("status"), "level": cau.get("level"),
            "evidence": {"label": bc.get("label"), "source": bc.get("source"), "source_name": bc.get("source_name")}}


def xem_cong_khai(db: Session, token: str) -> dict:
    """Dữ liệu cho người xem không đăng nhập. Không bao giờ trả danh tính người tạo hay mã lượt kiểm tra."""
    c = db.query(SharedResult).filter(SharedResult.token == token, SharedResult.revoked == False).first()  # noqa: E712
    luot = db.get(CheckHistory, c.history_id) if c else None
    if c is None or luot is None:
        raise HTTPException(status.HTTP_404_NOT_FOUND, KHONG_TIM_THAY)
    chi_tiet = json.loads(luot.details)
    ly_do, khuyen_nghi = ly_do_va_khuyen_nghi(luot.content_type, luot.risk_level, luot.result_status, chi_tiet)
    luat = chi_tiet.get("matched_rules", [])
    return {
        "risk_level": luot.risk_level,
        "content_type": luot.content_type,
        "result_status": luot.result_status,
        "incomplete_reason": ly_do,
        "explanation": chi_tiet.get("explanation"),
        "advice": khuyen_nghi,
        "evidence": chi_tiet.get("evidence", []),
        "school_notice": thong_bao_truong.tao(luot.input_text, chi_tiet.get("evidence", []), luot.result_status, chi_tiet.get("claims", [])),
        # Câu khẳng định chính là văn bản gốc, nên khi ẩn văn bản chỉ trả trạng thái, mức và nguồn của từng câu
        "claims": [_an_noi_dung_cau(x) for x in chi_tiet.get("claims", [])] if c.hide_text else chi_tiet.get("claims", []),
        # Nội dung luật chính là cụm từ có trong văn bản, nên khi ẩn văn bản chỉ trả mã luật
        "matched_rules": [{"code": r["code"]} for r in luat] if c.hide_text else luat,
        "text": None if c.hide_text else luot.input_text,
        "spans": [] if c.hide_text else chi_tiet.get("spans", []),
        "text_hidden": c.hide_text,
        "created_at": luot.created_at,
    }

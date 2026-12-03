"""Kiểm tra và chuẩn hóa văn bản đầu vào trước khi gửi sang Dịch vụ AI (mục 5.2.2, 5.4.3)."""
import unicodedata

from fastapi import HTTPException, status

from app.services import phuc_hoi_dau

GIOI_HAN_KY_TU = 20000  # tổng độ dài; văn bản dài hơn phan_doan.TOI_DA_MOI_DOAN được chia đoạn để phân tích
# Ký tự riêng của tiếng Việt (không tính chữ có dấu dùng chung với tiếng Pháp, Tây Ban Nha)
KY_TU_RIENG = set("ăâđêôơưạảãấầẩẫậắằẳẵặẹẻẽếềểễệỉĩịọỏõốồổỗộớờởỡợụủũứừửữựỳỵỷỹ")
NGUONG_TI_LE = 0.05  # tạm thời, chưa được đo; cần thử trên văn bản mẫu
NGUONG_TU_DIEN = 0.5  # văn bản không dấu phải có ít nhất tỷ lệ từ này nằm trong từ điển mới coi là tiếng Việt
THONG_BAO_KHONG_HO_TRO = "Hệ thống hiện chỉ hỗ trợ văn bản tiếng Việt. Vui lòng kiểm tra lại nội dung."


def _la_tieng_viet_co_dau(van_ban: str) -> bool:
    chu = [c for c in unicodedata.normalize("NFC", van_ban).lower() if c.isalpha()]
    return bool(chu) and sum(c in KY_TU_RIENG for c in chu) / len(chu) >= NGUONG_TI_LE


def kiem_tra_dau_vao(van_ban: str) -> None:
    if not van_ban.strip():
        raise HTTPException(status.HTTP_422_UNPROCESSABLE_CONTENT, "Vui lòng nhập văn bản cần kiểm tra.")
    if len(van_ban) > GIOI_HAN_KY_TU:
        raise HTTPException(
            status.HTTP_422_UNPROCESSABLE_CONTENT,
            f"Văn bản dài quá {GIOI_HAN_KY_TU} ký tự. Vui lòng rút gọn.",
        )
    if not _la_tieng_viet_co_dau(van_ban):
        raise HTTPException(status.HTTP_422_UNPROCESSABLE_CONTENT, THONG_BAO_KHONG_HO_TRO)


def chuan_hoa_dau_vao(van_ban: str) -> tuple[str, bool]:
    """Văn bản tiếng Việt có dấu: giữ nguyên. Không dấu hoặc teen-code: khôi phục dấu rồi kiểm tra lại.
    Trả (văn bản dùng để phân tích, có bị thay đổi không)."""
    if _la_tieng_viet_co_dau(van_ban):
        kiem_tra_dau_vao(van_ban)
        return van_ban, False
    if not van_ban.strip() or len(van_ban) > GIOI_HAN_KY_TU:
        kiem_tra_dau_vao(van_ban)  # báo lỗi rỗng hoặc quá dài
    moi, ti_le = phuc_hoi_dau.khoi_phuc(phuc_hoi_dau.mo_rong_teen_code(van_ban))
    if ti_le < NGUONG_TU_DIEN or not _la_tieng_viet_co_dau(moi):
        raise HTTPException(status.HTTP_422_UNPROCESSABLE_CONTENT, THONG_BAO_KHONG_HO_TRO)
    return moi, True

"""Dòng thông báo về nguồn chính thức của trường: cho sinh viên biết một tin liên quan đến trường đã được đối chiếu với
thông báo của Trường ĐH Kỹ thuật Công nghiệp Thái Nguyên hay chưa. Tính khi trả kết quả nên áp dụng cả cho kết quả đã lưu."""
import re
from urllib.parse import urlsplit

TRANG_CHINH_THUC = "https://tnut.edu.vn"
TEN_MIEN_TRUONG = "tnut.edu.vn"

# Nói đích danh trường
NOI_DICH_DANH = re.compile(
    r"\btnut\b|đhktcn|dhktcn|đại học kỹ thuật công nghiệp|kỹ thuật công nghiệp thái nguyên|đại học thái nguyên|\bđhtn\b", re.I)
# Cách nói về "nhà trường" trong tin của sinh viên; cố ý không khớp "thị trường", "môi trường", "trường hợp", "ra trường"
NHA_TRUONG = re.compile(
    r"\bnhà trường\b|\btrường (?:ta|mình|em|cho|thông báo|sẽ|đã|vừa|miễn|giảm|tăng|thu|không|yêu cầu|quyết định)\b"
    r"|\bphòng (?:đào tạo|công tác sinh viên|ctsv|tài chính|khảo thí)\b|\bcố vấn học tập\b", re.I)
CHU_DE_SINH_VIEN = re.compile(
    r"sinh viên|học phí|học bổng|lịch thi|lịch học|nghỉ học|nghỉ lễ|tốt nghiệp|ký túc xá|bảo hiểm y tế|\bbhyt\b|điểm rèn luyện"
    r"|đăng ký học phần|học kỳ|thi lại|chuẩn đầu ra|tuyển sinh|điểm chuẩn", re.I)

TIN_CO = ("Có thông báo chính thức của Trường ĐH Kỹ thuật Công nghiệp Thái Nguyên liên quan đến nội dung này (xem mục Bằng chứng "
          "đối chiếu). Hãy mở thông báo gốc trên tnut.edu.vn để đọc đầy đủ: một số thông báo chỉ có tiêu đề trong hệ thống vì "
          "nội dung nằm trong tệp đính kèm.")
TIN_MOT_PHAN = ("Trong {tong} câu, {khop} câu khớp thông báo chính thức của Trường ĐH Kỹ thuật Công nghiệp Thái Nguyên, "
                "còn {nghi} câu bị nghi là sai hoặc mâu thuẫn và chưa có thông báo nào của trường xác nhận. Đừng coi cả đoạn là thông tin chính thức; "
                "hãy kiểm tra các câu được đánh dấu tại tnut.edu.vn hoặc hỏi phòng chức năng, cố vấn học tập trước khi chia sẻ.")
TIN_KHONG = ("Chưa tìm thấy thông báo chính thức của Trường ĐH Kỹ thuật Công nghiệp Thái Nguyên khớp với nội dung này. Điều đó "
             "không có nghĩa tin là sai: hệ thống chỉ đối chiếu các thông báo đã thu thập và chưa đọc được nội dung tệp đính kèm. "
             "Hãy kiểm tra tại tnut.edu.vn hoặc hỏi phòng chức năng, cố vấn học tập trước khi chia sẻ. "
             "(Bỏ qua nếu đây không phải tin về trường.)")


def lien_quan_truong(van_ban: str) -> bool:
    return bool(NOI_DICH_DANH.search(van_ban) or (NHA_TRUONG.search(van_ban) and CHU_DE_SINH_VIEN.search(van_ban)))


def _la_trang_truong(url: str) -> bool:
    try:
        host = (urlsplit(str(url)).hostname or "").lower()
    except ValueError:
        return False
    return host == TEN_MIEN_TRUONG or host.endswith("." + TEN_MIEN_TRUONG)


def tao(van_ban: str, bang_chung: list[dict] | None, trang_thai: str, claims: list[dict] | None = None) -> dict | None:
    """{status: FOUND | PARTIAL | NOT_FOUND, message, site, sources} hoặc None khi không cần thông báo.
    PARTIAL: văn bản nhiều câu có câu khớp thông báo của trường nhưng cũng có câu bị nghi là sai hoặc mâu thuẫn (tin nửa thật nửa giả).
    FOUND: bằng chứng có bài của trường. NOT_FOUND: văn bản có vẻ nói về trường, đã đối chiếu xong (COMPLETE) mà không có
    bài của trường nào. Chưa đối chiếu xong thì không kết luận "chưa tìm thấy"."""
    khop_truong, nghi = [], 0
    for c in claims or []:
        if not isinstance(c, dict):
            continue
        nguon_cau = str((c.get("evidence") or {}).get("source") or "")
        if c.get("status") == "SUPPORTED" and _la_trang_truong(nguon_cau):
            khop_truong.append(nguon_cau)
        elif c.get("status") in ("SUSPECT", "CONTRADICTED"):
            nghi += 1
    if khop_truong and nghi:
        return {"status": "PARTIAL", "site": TRANG_CHINH_THUC, "sources": list(dict.fromkeys(khop_truong)),
                "message": TIN_MOT_PHAN.format(khop=len(khop_truong), tong=len(claims), nghi=nghi)}
    nguon = [str(e.get("source")) for e in (bang_chung or []) if isinstance(e, dict) and _la_trang_truong(e.get("source", ""))]
    if nguon:
        return {"status": "FOUND", "message": TIN_CO, "site": TRANG_CHINH_THUC, "sources": nguon}
    if trang_thai == "COMPLETE" and lien_quan_truong(van_ban or ""):
        return {"status": "NOT_FOUND", "message": TIN_KHONG, "site": TRANG_CHINH_THUC, "sources": []}
    return None

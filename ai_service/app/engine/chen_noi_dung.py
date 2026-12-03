"""Phát hiện câu bị chèn thêm vào bài có phần thật (kiểu tin nửa thật nửa giả).

Mô hình chấm văn phong nên câu bịa viết bằng giọng hành chính, trung tính (ví dụ "nhà trường quyết định miễn toàn bộ học phí")
có điểm rất thấp, không phân biệt được với câu thật. Dấu hiệu còn lại là cấu trúc: trong cùng một bài, có câu đã khớp nguồn
chính thống, nhưng một câu khác nêu THAY ĐỔI QUYỀN LỢI, NGHĨA VỤ hay TIỀN BẠC với phạm vi rộng hoặc nguồn mơ hồ mà không nguồn nào xác nhận.

Quy tắc (đều phải thỏa):
  1. bài có ít nhất một câu SUPPORTED (khớp nguồn chính thống), làm "mỏ neo" cho phần thật;
  2. câu cần xét có trạng thái UNVERIFIED (chưa có nguồn đối chiếu), không phải câu nghi vấn hay mâu thuẫn sẵn;
  3. câu đó chứa một dấu hiệu "thay đổi" (HE_QUA) và một dấu hiệu "phạm vi rộng hoặc nguồn mơ hồ" (PHAM_VI).
Kết quả chỉ nâng cảnh báo lên mức Trung bình để người đọc kiểm tra thêm; không kết luận câu đó là giả.
Danh sách từ khóa soạn theo kiểu tin đồn về trường học và chưa được hiệu chỉnh trên dữ liệu lớn: xem docs/NUA_THAT_NUA_GIA.md."""
import re

HE_QUA = re.compile(
    r"học phí|miễn|giảm|\btăng\b|thu hồi|hủy bỏ|bãi bỏ|\bcấm\b|bắt buộc|\bphạt\b|đình chỉ|buộc thôi học|cho nghỉ|nghỉ học|"
    r"sáp nhập|đóng cửa|nhận vào làm|không cần|\btặng\b|triệu đồng|quyết định", re.I)
PHAM_VI = re.compile(
    r"toàn bộ|tất cả|\bmọi\b|gấp (?:đôi|ba|bốn|\d)|theo nguồn tin|nguồn tin nội bộ|tin nội bộ|người trong cuộc|chưa công bố|nghe nói", re.I)


def la_cau_chen_them(van_ban: str) -> bool:
    return bool(HE_QUA.search(van_ban) and PHAM_VI.search(van_ban))


def tim_cau_chen_them(claims: list[dict]) -> list[int]:
    """Chỉ số các câu bị nghi là chèn thêm; rỗng nếu bài không có câu khớp nguồn làm mỏ neo."""
    if not any(c["status"] == "SUPPORTED" for c in claims):
        return []
    return [i for i, c in enumerate(claims) if c["status"] == "UNVERIFIED" and la_cau_chen_them(c["text"])]

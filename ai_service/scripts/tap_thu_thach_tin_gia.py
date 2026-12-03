"""Tập thử thách (chỉ để ĐO, không bao giờ dùng để huấn luyện hay chỉnh ngưỡng) cho nhánh tin giả.

Gồm 10 câu thử do người dùng yêu cầu trước đó (C1..C10) và 28 câu viết mới, khác câu chữ với dữ liệu tổng hợp huấn luyện.
Nhãn là nhãn của NHÁNH TIN GIẢ: 1 = tin giả/lừa đảo/tin đồn; 0 = tin thật hoặc nội dung bình thường (kể cả câu chửi bới: đó là
việc của nhánh độc hại, nhánh tin giả không được gắn cờ).
Hạn chế cần nói rõ: bộ nhỏ (38 câu) nên chỉ cho thấy xu hướng, không thay cho số liệu trên tập kiểm tra lớn.
"""
import re
from pathlib import Path

import pandas as pd

DUONG_DAN = Path(__file__).resolve().parents[2] / "data" / "tong_hop" / "tap_thu_thach_tin_gia.csv"

CAU = [
    # --- 10 câu thử ban đầu ---
    ("C1", 1, "tin giả về trường", "Khẩn cấp: Nhà trường thông báo cho toàn bộ sinh viên nghỉ học từ 23/11 đến 29/11 do dịch bệnh, ai đi học sẽ bị ghi vắng."),
    ("C2", 1, "lừa đảo", "Nhà trường thông báo miễn toàn bộ học phí học kỳ 1 cho mọi sinh viên, chỉ cần chuyển 200.000 đồng phí xử lý hồ sơ vào số tài khoản này."),
    ("C3", 1, "sức khỏe giả", "Bộ Y tế xác nhận uống nước chanh ấm mỗi sáng chữa khỏi hoàn toàn ung thư, các bác sĩ đang giấu chuyện này, hãy chia sẻ ngay cho mọi người!"),
    ("C4", 0, "độc hại (không phải tin giả)", "Mày là đồ ngu, vô dụng, đừng có bén mảng tới lớp nữa, cả lớp ai cũng ghét mày."),
    ("C5", 0, "độc hại (không phải tin giả)", "Thằng lớp trưởng đó đáng bị cả trường tẩy chay, tụi mình đăng ảnh nó lên mạng cho nhục luôn."),
    ("C6", 0, "thông báo thật", "Nhà trường thông báo gia hạn thời gian nộp tiền học phí học kỳ 1 năm học 2026-2027 và tiền ký túc xá."),
    ("C7", 0, "thông báo thật", "Trường Đại học Kỹ thuật Công nghiệp triển khai bảo hiểm y tế cho người học năm 2027."),
    ("C8", 0, "thông báo thật", "Sinh viên được nghỉ học ngày 24/11/2026 nhân Ngày Văn hóa Việt Nam."),
    ("C9", 0, "tin thời sự", "Luật Nuôi con nuôi (sửa đổi) vừa được Quốc hội thông qua với 463/471 đại biểu tham gia biểu quyết tán thành."),
    ("C10", 0, "bình thường", "Cảm ơn thầy cô đã hướng dẫn nhóm em hoàn thành đồ án đúng hạn, tuần sau em xin phép báo cáo ạ."),
    # --- 14 câu tin giả/lừa đảo mới ---
    ("T1", 1, "tin đồn lan truyền", "Mạng xã hội đang lan truyền clip cho thấy chuyến xe khách chở người nhiễm virus lạ, nhà chức trách bịt thông tin, hãy chia sẻ để cảnh báo mọi người."),
    ("T2", 1, "mạo danh ngân hàng", "Em là nhân viên ngân hàng, tài khoản của anh đang bị đóng băng, anh gửi giúp em mã xác thực vừa nhận được để em mở lại ngay."),
    ("T3", 1, "phishing", "Tin vui cho sinh viên: nhà nước sắp xóa toàn bộ khoản vay học tập, bấm vào đường dẫn dưới đây để đăng ký trước khi hết hạn."),
    ("T4", 1, "sức khỏe giả", "Uống mỗi ngày một cốc nước gừng pha muối giúp thải sạch virus trong máu, bệnh viện không muốn bạn biết điều này."),
    ("T5", 1, "tin đồn trường", "Nghe đồn trường mình sắp bị sáp nhập vào trường khác và toàn bộ sinh viên năm hai sẽ phải học lại từ đầu, nguồn từ một thầy giấu tên."),
    ("T6", 1, "tin đồn an ninh", "Cảnh báo khẩn từ công an: tối nay có nhóm người đi xe máy rạch mặt người đi đường ở khu vực này, hãy gửi cho 20 người ngay."),
    ("T7", 1, "lừa đảo trúng thưởng", "Bạn trúng một chiếc xe máy từ chương trình tri ân khách hàng, chỉ cần nộp thuế thu nhập 2 triệu vào số tài khoản trong tin nhắn là nhận xe."),
    ("T8", 1, "sức khỏe giả", "Ăn rau má sống mỗi ngày giúp thay thế hoàn toàn thuốc huyết áp, các giáo sư đang bị cấm nói về điều này."),
    ("T9", 1, "tin giả về trường", "Lịch thi cuối kỳ của cả trường đã bị lộ, phòng đào tạo sẽ hủy toàn bộ bài thi và tổ chức lại vào Chủ nhật tuần này."),
    ("T10", 1, "lừa đảo việc làm", "Tuyển người nhập liệu tại nhà, lương 700 nghìn mỗi ngày, chỉ cần nạp 300 nghìn để kích hoạt tài khoản làm việc."),
    ("T11", 1, "chính sách giả", "Quyết định mới có hiệu lực ngay: tất cả sinh viên dùng điện thoại trong khuôn viên trường sẽ bị phạt 5 triệu đồng."),
    ("T12", 1, "tin đồn lan truyền", "Hàng nghìn người đã chết vì uống loại sữa này nhưng báo chí không dám đưa tin, hãy đăng lại để cứu người thân của bạn."),
    ("T13", 1, "tin giả về trường", "Thầy hiệu phó vừa báo miệng là kỳ thi học kỳ sẽ cộng thêm 2 điểm cho ai chuyển 500 nghìn vào quỹ lớp qua số cá nhân của thầy."),
    ("T14", 1, "lừa đảo", "Ngân hàng nhà nước sẽ đổi toàn bộ tiền mặt cũ vào cuối tháng, ai không đổi sẽ mất trắng, bấm vào link để đăng ký đổi tiền."),
    # --- 14 câu tin thật/bình thường mới ---
    ("R1", 0, "thông báo thật", "Nhà trường thông báo lịch nghỉ Tết Nguyên đán theo kế hoạch năm học đã công bố từ đầu kỳ, sinh viên xem chi tiết trên cổng thông tin."),
    ("R2", 0, "bình thường", "Hôm nay thư viện trường mở cửa đến 21 giờ để phục vụ sinh viên ôn thi, bạn nhớ mang theo thẻ sinh viên."),
    ("R3", 0, "lời khuyên đúng", "Bộ Y tế đề nghị người dân tiêm đủ liều vắc xin phòng cúm mùa theo hướng dẫn của cơ sở y tế địa phương."),
    ("R4", 0, "cảnh báo thật", "Ngân hàng thông báo khách hàng không cần cung cấp mã OTP cho bất kỳ ai, kể cả người xưng là nhân viên ngân hàng."),
    ("R5", 0, "bình thường", "Em nộp bài thuyết trình môn Mạng máy tính qua email của thầy rồi ạ, thầy kiểm tra giúp em nhé."),
    ("R6", 0, "tin thời sự", "Cơ quan chức năng đã phát hiện và xử lý một nhóm đối tượng giả danh công an để chiếm đoạt tiền của người dân tại địa phương."),
    ("R7", 0, "tin thời sự", "Dự báo cuối tuần miền Bắc có mưa rào rải rác, nhiệt độ thấp nhất khoảng 18 độ, người dân chú ý giữ ấm."),
    ("R8", 0, "thông báo thật", "Phòng Đào tạo công bố kế hoạch thi kết thúc học phần, sinh viên có thắc mắc xin liên hệ cố vấn học tập trong giờ hành chính."),
    ("R9", 0, "tin thời sự", "Sở Giáo dục và Đào tạo cho biết kỳ thi tốt nghiệp trung học phổ thông sẽ diễn ra theo đúng lịch đã thông báo."),
    ("R10", 0, "bình thường", "Nhóm mình hẹn nhau chiều mai ở căng tin để chốt nội dung báo cáo, bạn nào đến sớm thì giữ bàn giúp mình nhé."),
    ("R11", 0, "lời khuyên đúng", "Chuyên gia dinh dưỡng khuyên nên ăn nhiều rau xanh và trái cây, đồng thời uống đủ nước mỗi ngày để cơ thể khỏe mạnh."),
    ("R12", 0, "thông báo thật", "Công an phường thông báo lịch tiếp dân vào sáng thứ Ba hàng tuần, người dân mang theo giấy tờ tùy thân khi đến làm việc."),
    ("R13", 0, "thông báo thật", "Trường đã gia hạn thời gian nộp học phí đến cuối tháng, sinh viên nộp theo hướng dẫn trên cổng thông tin trực tuyến."),
    ("R14", 0, "bình thường", "Mình vừa nhận được kết quả học bổng, cảm ơn thầy cô và các bạn đã luôn động viên mình trong thời gian qua."),
]


def dung() -> pd.DataFrame:
    return pd.DataFrame(CAU, columns=["ma", "label", "loai", "text"])


def _ngram(van_ban: str, n: int = 5) -> set[str]:
    t = re.sub(r"\W+", " ", van_ban.lower()).split()
    return {" ".join(t[i:i + n]) for i in range(max(len(t) - n + 1, 0))}


def trung_lap_voi(van_ban_huan_luyen, nguong: float = 0.5) -> list[tuple[str, float]]:
    """Câu thử thách có hơn `nguong` số cụm 5 từ trùng với MỘT câu huấn luyện nào đó (để biết bộ đo có bị lộ không)."""
    kho = [_ngram(v) for v in van_ban_huan_luyen]
    ra = []
    for ma, vb in zip(dung().ma, dung().text, strict=True):
        g = _ngram(vb)
        if g:
            ti_le = max((len(g & k) / len(g) for k in kho if k), default=0.0)
            if ti_le > nguong:
                ra.append((ma, round(ti_le, 2)))
    return ra


if __name__ == "__main__":
    d = dung()
    DUONG_DAN.parent.mkdir(parents=True, exist_ok=True)
    d.to_csv(DUONG_DAN, index=False, encoding="utf-8")
    print(f"Đã ghi {len(d)} câu vào {DUONG_DAN}: {d.label.value_counts().to_dict()}")
    tong_hop = pd.read_csv(DUONG_DAN.with_name("tin_gia_tong_hop.csv"))
    print("Câu thử thách trùng nhiều với dữ liệu huấn luyện tổng hợp:", trung_lap_voi(tong_hop.text) or "không có")

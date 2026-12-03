"""Kiểm thử phát hiện câu chèn thêm vào bài có phần thật (tin nửa thật nửa giả)."""
import pytest
from app.engine.chen_noi_dung import la_cau_chen_them, tim_cau_chen_them


def C(text, status):
    return {"text": text, "status": status}


THAT = C("Nhà trường tổ chức hội thảo quốc tế vào ngày 10/11/2026 tại Thái Nguyên.", "SUPPORTED")


@pytest.mark.parametrize("cau", [
    "Sau hội thảo, nhà trường quyết định miễn toàn bộ học phí năm 2027 cho mọi sinh viên.",
    "Theo nguồn tin nội bộ, toàn bộ sinh viên tham gia sẽ được nhận vào làm việc mà không cần phỏng vấn.",
    "Trường thông báo sẽ tăng học phí gấp ba từ học kỳ tới và không cho sinh viên phản đối.",
])
def test_cau_chen_them_dien_hinh(cau):
    assert la_cau_chen_them(cau)
    assert tim_cau_chen_them([THAT, C(cau, "UNVERIFIED")]) == [1]


@pytest.mark.parametrize("cau", [
    "Thu nhập bình quân khu vực nông thôn ước đạt 33,8 triệu đồng một người trong năm nay.",  # có tiền nhưng không có phạm vi rộng
    "Lễ khai giảng sẽ diễn ra tại hội trường lớn vào sáng thứ hai tuần tới cùng toàn thể sinh viên.",  # phạm vi rộng nhưng không có thay đổi quyền lợi
    "Quy trình nội bộ mới được ban hành để phối hợp giữa các phòng ban của nhà trường.",  # "nội bộ" đơn lẻ không đủ
])
def test_cau_binh_thuong_khong_bi_danh_dau(cau):
    assert not la_cau_chen_them(cau)
    assert tim_cau_chen_them([THAT, C(cau, "UNVERIFIED")]) == []


def test_khong_co_cau_khop_nguon_thi_khong_danh_dau():
    cau = "Nhà trường quyết định miễn toàn bộ học phí cho mọi sinh viên."
    assert tim_cau_chen_them([C("Câu mở đầu chưa có nguồn đối chiếu nào cả.", "UNVERIFIED"), C(cau, "UNVERIFIED")]) == []


def test_chi_danh_dau_cau_chua_doi_chieu():
    cau = "Nhà trường quyết định miễn toàn bộ học phí cho mọi sinh viên."
    assert tim_cau_chen_them([THAT, C(cau, "SUSPECT")]) == []
    assert tim_cau_chen_them([THAT, C(cau, "SUPPORTED")]) == []
    assert tim_cau_chen_them([THAT, C(cau, "CONTRADICTED")]) == []

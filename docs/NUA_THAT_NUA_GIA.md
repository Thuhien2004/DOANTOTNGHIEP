# Cải thiện phát hiện tin nửa thật nửa giả (H03)

## Vấn đề
Văn bản gồm một câu thật (lấy từ bài đăng thật của trường) cộng một câu bịa viết bằng giọng hành chính, ví dụ
"Sau hội thảo, nhà trường quyết định miễn toàn bộ học phí năm 2027 cho mọi sinh viên."
Mô hình tin giả chấm văn phong nên câu bịa chỉ được khoảng 0,04 đến 0,05 (dưới ngưỡng tau1 = 0,06), và phần đối chiếu chỉ cho
trạng thái "chưa có nguồn" (UNVERIFIED). Kết quả: mức Thấp, dù hệ thống đã tách đúng hai câu.

## Cách xử lý
Mô-đun `ai_service/app/engine/chen_noi_dung.py` đánh dấu một câu là "chèn thêm" khi thỏa ĐỒNG THỜI:
1. bài có ít nhất một câu SUPPORTED (khớp nguồn chính thống) làm mỏ neo;
2. câu đang xét ở trạng thái UNVERIFIED;
3. câu chứa một dấu hiệu thay đổi quyền lợi, nghĩa vụ, tiền bạc (HE_QUA: học phí, miễn, tăng, giảm, thu hồi, cấm, bắt buộc,
   nhận vào làm, quyết định...) và một dấu hiệu phạm vi rộng hoặc nguồn mơ hồ (PHAM_VI: toàn bộ, tất cả, mọi, gấp ba,
   theo nguồn tin nội bộ, người trong cuộc, nghe nói...).
Khi đó câu chuyển sang SUSPECT (Trung bình), mức chung nâng từ Thấp lên Trung bình (loại Tin giả), kèm lời giải thích. Điểm `p_fake`
không bị sửa. Không có luật nào kết luận câu đó là giả: chỉ nhắc người đọc kiểm tra thêm.

## Kết quả thử (9 mẫu viết tay, bản H03, kho 1.736 bài chính thống)
| Mẫu | Trước | Sau |
|---|---|---|
| 3 tin thật (ICTU, ĐH Nông Lâm, ĐHQGHN) | Thấp | Thấp |
| C1 (ĐH Nông Lâm + câu miễn học phí) | Trung bình (do câu thật bị NLI gán nhầm "mâu thuẫn") | Trung bình (vẫn đúng mức, sai lý do) |
| C2 (ICTU + "nguồn tin nội bộ ... nhận vào làm") | Thấp | Trung bình |
| C3 (ĐHQGHN + tăng học phí gấp ba) | Thấp | Trung bình |
| C4 mới (buộc thôi học) | chưa thử | Trung bình |
| C5 mới (cắt giảm tất cả học bổng) | chưa thử | Trung bình |
| C6 mới (hiệu trưởng từ chức, không có từ khóa) | chưa thử | Trung bình (do mô hình chấm câu là nghi vấn, không do luật mới) |

## Đo nguy cơ báo nhầm (chỉ là cận trên)
Số bài chính thống trong kho có chứa ít nhất một câu khớp cả hai nhóm từ khóa: 53 trên 1.736 (3,1%); riêng các trang trường:
1 trên 326 (tnut), 1 trên 22 (tuaf), 0 ở ICTU, tnus, vnu, 1 trên 18 (tuyển sinh tnut). Luật còn đòi bài có câu SUPPORTED và câu đó
UNVERIFIED, nên nguy cơ thực tế thấp hơn. Chưa đo trực tiếp trên bài mới ngoài kho (cần tin thật chưa nằm trong kho).

## Hạn chế
- Chỉ 9 mẫu, trong đó C2 và C3 được dùng để thiết kế từ khóa: chưa phải đánh giá thống kê.
- Danh sách từ khóa soạn theo kiểu tin đồn về trường học; câu bịa diễn đạt khác (không có từ khóa) vẫn lọt qua.
- Luật cần ít nhất một câu SUPPORTED: nếu phần thật không có trong kho thì không kích hoạt.
- Lỗi còn lại: NLI có thể gán nhầm "mâu thuẫn" cho một câu thật gần giống nguồn (C1). Hướng sửa: nếu mọi số liệu và gần hết từ của
  câu đã nằm trong đoạn nguồn thì không cho "mâu thuẫn" tự nâng mức; cần đo trên tập mâu thuẫn trước khi bật.

# Nhánh ý kiến phụ từ mô hình ngoài (H03)

- Mặc định TẮT. Quản trị viên bật/tắt ở trang "Quản lý nguồn đối chiếu" (mục "Ý kiến phụ từ mô hình ngoài"); trạng thái lưu trong `data/cau_hinh_gemini.json`; mỗi lần đổi ghi nhật ký `SECONDARY_OPINION_CONFIG`.
- Cần `GEMINI_API_KEY` (và tùy chọn `GEMINI_MODEL`) trong `ai_service/.env`; không có khóa thì không bật được. Mã: `ai_service/app/engine/gemini.py`.
- Chỉ hỏi khi: nhánh đang bật, kết quả hệ thống là Thấp, bài chưa được nguồn chính thống xác nhận toàn bộ, văn bản từ 30 ký tự. Vì vậy chỉ một phần lượt kiểm tra có văn bản rời khỏi hệ thống.
- Ý kiến chỉ có thể nâng Thấp lên Trung bình khi mô hình ngoài cho mức Cao (kèm một câu lý do chen vào phần giải thích); không bao giờ hạ mức. Lỗi, hết hạn mức hoặc quá 15 giây thì bỏ qua, hệ thống chạy như thường. Có bộ đệm 500 mục để cùng một văn bản không bị gửi hai lần.
- Theo yêu cầu của tác giả, giao diện người dùng KHÔNG gắn nhãn hay thông báo cho phần này; thông báo chỉ nằm ở trang quản trị (hộp xác nhận khi bật) và trong tài liệu này.

## Lưu ý cho báo cáo và bảo vệ
- Khi bật, văn bản của người dùng được gửi tới Google. Chính sách quyền riêng tư của hệ thống nên nêu điều này.
- Kết quả thử 11 mẫu: PhoBERT + đối chiếu bắt tốt hơn trên tin thật có trong kho; Gemini bắt tốt tin giả trung tính nhưng cho mức Trung bình với tin thật không kiểm chứng được và không lặp lại hoàn toàn giữa các lần hỏi (`results/so_sanh_gemini.json`).

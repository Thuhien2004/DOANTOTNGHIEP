# Hậu trường huấn luyện và triển khai mô hình thật (H03)

## Cách vòng học liên tục chạy
1. Người dùng gửi đóng góp (báo sai, mẫu mới); kiểm duyệt viên chấp nhận.
2. Quản trị viên bấm "Huấn luyện lại" (trang Học liên tục và mô hình). Backend gom đóng góp đã chấp nhận, chưa dùng, không phải đề xuất luật, ghi `data/huan_luyen/<mã>/vao/du_lieu.jsonl` rồi chạy lệnh `TRAIN_COMMAND` (backend/.env) ở luồng nền.
3. Hậu trường (`ai_service/scripts/hau_truong_huan_luyen.py`) huấn luyện ứng viên, tự đánh giá và ghi `ket_qua.json`; Backend lưu phiên bản `V-HLT-<mã>` (trạng thái Ứng viên) và đánh dấu các đóng góp là đã dùng.
4. Quản trị viên xem các chỉ số, bấm "Triển khai" (chỉ bật với bản đạt). Backend bảo Dịch vụ AI nạp thư mục `models/<tên>` TRƯỚC, nạp thành công mới đổi trạng thái trong CSDL; lỗi thì giữ nguyên.
5. "Hoàn tác" làm tương tự với bản trước đó. Dịch vụ AI nhớ bản đã chọn (`data/cau_hinh_mo_hinh.json`) nên khởi động lại vẫn đúng bản.

## Hậu trường làm gì
- Phạm vi: chỉ mô hình TIN GIẢ. Nhãn FAKE_NEWS và BOTH là tin giả; NONE và TOXIC là không phải tin giả. Mô hình độc hại không được huấn luyện lại ở đây vì nhãn đóng góp không phân biệt xúc phạm với thù ghét.
- Bắt đầu từ mô hình đang phục vụ; chỉ tinh chỉnh 4 tầng cuối và đầu phân loại, tốc độ học 1e-5, 2 epoch; trộn khoảng 1.500 mẫu ôn lại từ dữ liệu gốc (giữ toàn bộ 550 tin giả ReINTEL) với mẫu mới lặp 3 lần. Cách này vừa GPU 4 GB đang dùng chung với Dịch vụ AI và hạn chế "quên" kiến thức cũ.
- Hiệu chỉnh điểm của ứng viên trên ReINTEL dev theo cùng cách bản v2 để tau1 = 0,06 và tau2 = 0,68 dùng chung cho cả hệ thống.
- Đánh giá trên tập đóng băng (ReINTEL test 711, tin chính thống test 1.281, tập thử thách 38) và đo luôn bản đang chạy bằng cùng mã. Ứng viên chỉ "đạt" khi: có ít nhất 10 mẫu hợp lệ; recall tại tau1 trên ReINTEL không giảm quá 0,03; PR-AUC không giảm quá 0,02; tỉ lệ tin chính thống bị gắn cờ không tăng quá 0,02 và không vượt 0,12; recall trên tập thử thách không giảm quá 0,06. Dung sai đặt trước khi chạy.

## Kết quả kiểm tra
- Bản đang chạy (deploy_fake_v2) đo bằng mã của hậu trường cho số trùng báo cáo cũ (PR-AUC 0,817; gắn cờ ~30,5% trên ReINTEL test), nên mã đánh giá đáng tin.
- Chạy thử trọn đường Backend với 14 đóng góp trong CSDL kiểm thử: tạo được ứng viên, đạt cả 5 tiêu chí (Macro-F1 0,724 so với 0,754 của bản đang chạy; recall 0,882 bằng bản đang chạy), 14/14 đóng góp được đánh dấu đã dùng. Mô hình ứng viên nạp và phục vụ bình thường ở Dịch vụ AI, và vẫn được dùng sau khi khởi động lại dịch vụ.
- Mất khoảng 1 đến 2 phút với khoảng 1.500 mẫu trên RTX 3050.

## Hạn chế
- 14 mẫu mới chưa thể cải thiện mô hình đáng kể; lần chạy trên chỉ chứng minh quy trình hoạt động, không chứng minh học liên tục làm mô hình tốt hơn. Cần đo với nhiều đóng góp thật.
- Chỉ huấn luyện mô hình tin giả. Mẫu có nhãn độc hại chỉ được dùng như "không phải tin giả".
- Mô hình đang chạy hiện là deploy_fake_v2, đã được đăng ký là `V-FAKE-V2` bằng `backend/scripts/dang_ky_ban_dang_chay.py`. Phiên bản cũ `V-PHOBERT-S42` có đường dẫn dạng cũ nên không nạp lại theo tên được: không nên hoàn tác tới bản này (hệ thống chỉ đổi trạng thái trong CSDL).
- Mỗi ứng viên chiếm khoảng 517 MB trong `models/`; việc xóa ứng viên cũ làm thủ công.
- Chưa có giao diện cho phép dừng giữa chừng một vòng huấn luyện; vòng thất bại được ghi nhật ký `TRAIN_FAILED`.

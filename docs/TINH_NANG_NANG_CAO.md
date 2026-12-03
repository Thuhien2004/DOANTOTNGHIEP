# Tính năng nâng cao: hướng dẫn cài đặt và sử dụng

## 0. Việc bắt buộc trước khi chạy bản mới

Chạy tệp `migration_nang_cao.sql` trên cơ sở dữ liệu **TinGiaDB** (SSMS hoặc `sqlcmd`). Tệp chỉ thêm bảng mới, chạy lại nhiều lần an toàn. Nếu quên bước này, mọi yêu cầu có đăng nhập sẽ lỗi vì hệ thống tra bảng `user_security`.

Bảng mới: `user_security`, `auth_tokens`, `shared_results`, `domain_reputation`, `api_keys`, `api_key_usage`.

## 1. Danh sách tính năng

| # | Tính năng | Vị trí | Ghi chú |
|---|---|---|---|
| 1 | Kiểm tra bài dài theo đoạn | `services/phan_doan.py` | Tối đa 20.000 ký tự, chia đoạn ≤ 4.000, tối đa 6 đoạn được phân tích |
| 2 | Khôi phục dấu và teen-code | `services/phuc_hoi_dau.py` | Dựng lại từ điển: `python scripts/xay_tu_dien_dau.py` |
| 3 | Thống kê vận hành | `GET /api/stats/overview`, trang Thống kê | Kiểm duyệt viên và quản trị viên |
| 4 | Chia sẻ và in kết quả | `/api/result/{id}/share`, `/chia-se/:token` | Mặc định ẩn văn bản gốc; thu hồi được |
| 5 | Quên mật khẩu, xác thực email, làm mới token, đăng xuất mọi thiết bị | `/api/auth/*` | Xem mục 3 |
| 6 | Tiện ích Chrome/Edge | `extension/` | Xem mục 4 |
| 7 | Bot Telegram | `bot/telegram_bot.py` | Xem mục 5 |
| 8 | OCR ảnh chụp màn hình | `POST /api/analyze/image` | Tùy chọn, xem mục 2 |
| 9 | Uy tín tên miền | trang Uy tín tên miền (quản trị viên) | Hiện cạnh kết quả khi nhập link |
| 10 | Phát hiện tin lặp lại | trường `similar_checks` | Giống nhau theo cụm 3 từ, không dùng embedding |
| 11 | Khóa API cho bên thứ ba | `/api/v1/analyze`, trang Khóa API | Hạn mức theo ngày cho từng khóa |
| 12 | Theo dõi lệch dữ liệu | `GET /api/stats/drift` | PSI trên điểm `p_combined` |

Không triển khai: phân tích video/âm thanh (cần mô hình riêng, độ chính xác chưa đảm bảo) và tự cập nhật chỉ mục bằng chứng (vướng bản quyền và chất lượng dữ liệu).

## 2. OCR (tùy chọn)

```
pip install -r backend/requirements-ocr.txt
```
Cài thêm chương trình **Tesseract** và gói ngôn ngữ **vie**. Chưa cài thì `/api/analyze/image` trả 503 kèm hướng dẫn, các chức năng khác không bị ảnh hưởng.

## 3. Tài khoản và thư điện tử

Biến môi trường (xem `backend/.env.example`): `REQUIRE_EMAIL_VERIFICATION`, `FRONTEND_URL`, `SMTP_*`.

- Chưa đặt `SMTP_HOST`: nội dung thư (kèm liên kết) chỉ được ghi vào nhật ký máy chủ, dùng khi phát triển.
- Mã đặt lại mật khẩu và mã xác thực chỉ được lưu dạng băm, dùng một lần, có hạn. API không bao giờ trả mã trong phản hồi.
- Đặt lại mật khẩu hoặc "đăng xuất mọi thiết bị" làm mọi token cũ mất hiệu lực.
- Frontend tự làm mới token mỗi 20 phút khi đang đăng nhập.

## 4. Tiện ích trình duyệt

1. Mở `chrome://extensions`, bật *Developer mode*, chọn *Load unpacked* và trỏ vào thư mục `extension/`.
2. Bôi đen văn bản hoặc nhấp phải vào liên kết, chọn mục kiểm tra. Hoặc dùng cửa sổ nhỏ ở thanh công cụ.
3. Đổi địa chỉ máy chủ ở trang Cài đặt của tiện ích (trình duyệt sẽ hỏi cấp quyền cho địa chỉ đó).

Kiểm thử phần logic: `node --test extension/test`.

## 5. Bot Telegram

1. Tạo bot với @BotFather để lấy token.
2. Đăng nhập quản trị viên, vào trang **Khóa API**, tạo khóa cho bot.
3. Chạy:
```
set TELEGRAM_BOT_TOKEN=...
set TINGIA_API_KEY=tg_...
set TINGIA_API_URL=http://localhost:8000
python bot/telegram_bot.py
```
Trong chat riêng, bot trả lời mọi tin nhắn. Trong nhóm chỉ trả lời `/kiemtra <nội dung>` hoặc `/kiemtra` khi trả lời một tin nhắn.

## 6. API cho bên thứ ba

```
POST /api/v1/analyze        tiêu đề X-API-Key: tg_...     { "text": "..." }
GET  /api/v1/usage          số yêu cầu đã dùng hôm nay
```
Kết quả không được lưu vào lịch sử của ai. Hết hạn mức ngày trả 429.

## 7. Kiểm thử

```
cd backend  && python -m pytest tests      (cần SQL Server, dùng database TinGiaDB_Test đã chạy migration)
cd ai_service && python -m pytest tests
python -m pytest bot/tests
node --test extension/test
```
Khi dựng `TinGiaDB_Test` mới, chạy `migration_nang_cao.sql` trên đó (đổi dòng `USE`).

## 8. Giới hạn đã biết
- Khôi phục dấu đạt khoảng 96% số từ trên tập dev của ViFactCheck (từ điển dựng từ tập train); khoảng 54% số câu đúng hoàn toàn. Văn bản được khôi phục luôn được báo rõ cho người dùng.
- Phát hiện tin lặp lại chỉ bắt được tin chép gần nguyên văn, xét 500 lượt kiểm tra gần nhất.
- Ngưỡng PSI 0,1 và 0,25 là ngưỡng thông dụng, chưa hiệu chỉnh riêng.
- Chia sẻ công khai không gắn với tài khoản người xem; ai có liên kết đều xem được cho đến khi người tạo thu hồi.

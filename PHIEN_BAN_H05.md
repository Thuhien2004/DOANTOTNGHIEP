# Phiên bản H05 (sao lưu ngày 07/12/2026)

H05 tiếp nối H04. Bản đóng băng nằm ở thư mục `DOANTOTNGHIEP_H05`; làm việc tiếp ở thư mục `DOANTOTNGHIEP`.

## Có gì mới so với H04
- **Tiện ích Chrome:** hiển thị trạng thái "đang kiểm tra" ngay khi mở cửa sổ kết quả (`extension/background.js`, `ketqua.js`, `hienthi.js`).
- **Bot Telegram:** tự gửi lại khi kết nối Telegram chập chờn (`bot/telegram_bot.py`); script chạy `scripts_van_hanh/chay_bot_telegram.ps1` (token và khóa API đọc từ `bot\.env`).
- **Triển khai lên máy chủ Linux:** `scripts_van_hanh/cai_tu_chay_linux.sh` (ba dịch vụ chạy bằng systemd người dùng, tự bật khi máy khởi động); `backend/requirements.txt` bổ sung các phiên bản thư viện còn thiếu; `.gitignore` chỉ loại thư mục `models/` ở gốc nên `backend/app/models/` được theo dõi.
- **Giao diện:** bỏ các chip gợi ý ở trang Kiểm tra (`Check.jsx`).
- **Tài liệu:** `TAI_LIEU_MA_NGUON_HE_THONG.docx` (danh sách tệp, chức năng và đoạn code chính).

## Mô hình
Không đổi so với H04. τ1 = 0,06; τ2 = 0,68; ngưỡng bằng chứng 0,360. Thử ViSoBERT trên bản sao riêng: không hơn PhoBERT hiện tại nên không đưa vào.

## Kiểm thử
Chưa chạy lại bộ kiểm thử cho H05 (không đổi mã Backend và Dịch vụ AI so với H04).

## Bản sao lưu gồm
Mã nguồn, `models/`, `data/`, `results/`, `docs/`, `bao_cao/`, `TinGiaDB_H05.bak` (đã kiểm tra bằng RESTORE VERIFYONLY), `requirements_H05_freeze.txt`. Không gồm `.venv`, `node_modules`, `.git`.

## Tạo lại môi trường
`python -m venv .venv`, `pip install -r requirements_H05_freeze.txt`; `npm install` trong `frontend/frontend`; cài Tesseract; khôi phục `TinGiaDB_H05.bak` vào SQL Server; tạo `backend/.env` và `ai_service/.env`; chạy `scripts_van_hanh/khoi_dong_dich_vu.ps1`.

## Lưu ý bảo mật
Thư mục sao lưu chứa tệp `.env` (khóa bí mật) và bản sao lưu cơ sở dữ liệu (tài khoản, lịch sử kiểm tra): không gửi cho người khác, không đưa lên Git.

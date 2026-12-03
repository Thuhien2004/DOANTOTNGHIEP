# Phiên bản H04 (sao lưu ngày 03/12/2026)

H04 tiếp nối H03. Bản đóng băng nằm ở thư mục `DOANTOTNGHIEP_H04`; làm việc tiếp ở thư mục `DOANTOTNGHIEP`.

## Có gì mới so với H03
- **Đối chiếu bằng chứng:** câu chép nguyên văn từ đoạn bằng chứng không còn bị gán "mâu thuẫn" (`ai_service/app/engine/bang_chung.py`, hàm `la_trich_nguyen_van`). So cả câu, nên câu bị đổi số, thêm phủ định hoặc chỉ là một phần câu vẫn giữ kết luận của mô hình.
- **Đo thời gian phản hồi:** `scripts/do_thoi_gian_phan_hoi.py` (120 yêu cầu; trung bình 3,94 giây, trung vị 3,71 giây, P95 5,14 giây, đo ngày 02/12/2026 trước khi thêm luật trên).
- **Phân tích nguyên nhân mức Trung bình:** `scripts/phan_tich_muc_trung_binh.py`.
- **Vẽ biểu đồ Chương 4:** `scripts/ve_bieu_do_chuong4.py`.
- Báo cáo đồ án bản `_4` và hai tệp nhận xét trong `bao_cao/` (chỉ có trong thư mục sao lưu).

## Mô hình
Không đổi so với H03: tin giả `deploy_fake_v2`, độc hại `deploy_toxic_v2`, đối chiếu `vfc_nli_phobert_deploy`. τ1 = 0,06; τ2 = 0,68; ngưỡng bằng chứng 0,360.

## Kiểm thử
- Dịch vụ AI: 135 bài đạt (02/12/2026, sau khi thêm luật).
- 38 câu thử thách: không câu nào đổi kết quả khi thêm luật. Trên 30 đoạn trích bài báo chính thống, số đoạn khác mức Thấp giảm từ 15 còn 2.
- Backend: 255 bài đạt ở H03; mã Backend không đổi, chưa chạy lại.

## Điểm cần biết
- Câu C9 trong bộ 10 câu thử hiện ra mức Trung bình do kho bài đối chiếu thay đổi hằng ngày.

## Bản sao lưu gồm
Mã nguồn, `models/`, `data/`, `results/`, `docs/`, `bao_cao/`, `TinGiaDB_H04.bak` (đã kiểm tra bằng RESTORE VERIFYONLY), `requirements_H04_freeze.txt`. Không gồm `.venv` và `node_modules`.

## Tạo lại môi trường
`python -m venv .venv`, `pip install -r requirements_H04_freeze.txt`; `npm install` trong `frontend/frontend`; cài Tesseract; khôi phục `TinGiaDB_H04.bak` vào SQL Server; tạo `backend/.env` và `ai_service/.env`; chạy `scripts_van_hanh/khoi_dong_dich_vu.ps1`.

## Lưu ý bảo mật
Thư mục sao lưu chứa tệp `.env` (khóa bí mật) và bản sao lưu cơ sở dữ liệu (tài khoản, lịch sử kiểm tra): không gửi cho người khác, không đưa lên Git.

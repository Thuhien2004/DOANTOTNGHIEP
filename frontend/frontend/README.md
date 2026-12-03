# Frontend – Hệ thống kiểm tra nội dung (mục 3.4.2 và 3.11)

React + Vite. Các nhóm giao diện theo Bảng 3.4.2.1; yêu cầu thiết kế theo Bảng 3.4.2.2; API theo Bảng 3.11.2 đến 3.11.4.

## Chạy
Cần Node.js 18+.
```
cd frontend
npm install
copy .env.example .env      (Windows)  /  cp .env.example .env
npm run dev                 # http://localhost:5173
```
- `VITE_USE_MOCK=true`: dùng dữ liệu giả để xem giao diện (đăng nhập bằng nguoidung@example.com, kiemduyet@example.com hoặc quantri@example.com, mật khẩu bất kỳ). Kết quả kiểm tra khi đó KHÔNG do AI tạo ra.
- `VITE_USE_MOCK=false`: gọi Backend thật qua `/api` (dev server chuyển tiếp tới http://localhost:8000, sửa trong `vite.config.js`).

## Cấu trúc
- `src/api.js`: toàn bộ API ở mục 3.11 (Frontend chỉ gọi Backend). `src/mock.js`: dữ liệu giả.
- `src/labels.js`: nhãn tiếng Việt cho enum CSDL + menu theo vai trò.
- `src/pages/`: Login, Check (kiểm tra + kết quả), History, Contribute, Moderation, Rules, Accounts, Sources, Learning.
- `src/components/`: Layout, ui (Badge, Notice, Card...).

## Tên trường JSON Backend cần trả (báo cáo mới liệt kê nhóm dữ liệu, chưa đặt tên từng trường)
Frontend đang giả định các tên dưới đây; khi viết Backend cần khớp, hoặc báo tôi để đổi phía Frontend.
- login: `token`, `role`.
- analyze/text và result/{id}: `risk_level` (LOW|MEDIUM|HIGH|null), `content_type` (FAKE_NEWS|TOXIC|BOTH|NONE), `result_status` (COMPLETE|INCOMPLETE|UNASSESSED), `incomplete_reason`, `text`, `spans[{start,end}]`, `matched_rules[{code,content}]`, `evidence[{source,snippet}]`, `warning`, `explanation`, `advice[]`, `history_id`.
- danh sách: `{items: [...]}`; history: `history_id, created_at, excerpt, risk_level, content_type`; contributions/mine: `contribution_id, created_at, type, summary, status`.
- moderation chi tiết: `contribution_id, type, status, content, suggested_label, reason, reject_reason, original_result{risk_level,content_type}`.
- rules: `rule_id, code, violation_type, match_type, content, min_risk, status`; rules/check trả `valid, message`; rules/{id}/history: `created_at, action, actor`.
- users: `user_id, email, role, status`; sources: `source_id, name, endpoint, status`.
- dataset: `unused_approved, current_dataset_version`; model/versions: `model_version_id, version_name, macro_f1, recall_risk, ece, passed, status`.
- Giới hạn ký tự văn bản đang đặt tạm 5000 (`MAX` trong `Check.jsx`); Backend là nơi kiểm tra chính thức.

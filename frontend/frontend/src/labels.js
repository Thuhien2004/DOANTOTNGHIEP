// Nhãn tiếng Việt cho các giá trị enum trong cơ sở dữ liệu (mục 3.10) và API (mục 3.11)
export const RISK = { LOW: ['Thấp', 'low'], MEDIUM: ['Trung bình', 'mid'], HIGH: ['Cao', 'high'] }
export const CONTENT = { FAKE_NEWS: 'Tin giả', TOXIC: 'Nội dung độc hại', BOTH: 'Tin giả và nội dung độc hại', NONE: 'Không phát hiện' }
export const RESULT_STATUS = { COMPLETE: 'Đầy đủ', INCOMPLETE: 'Chưa đầy đủ', UNASSESSED: 'Chưa thể đánh giá' }
export const CONTRIB_TYPE = { WRONG_RESULT: 'Báo cáo kết quả sai', NEW_SAMPLE: 'Mẫu dữ liệu mới', RULE_PROPOSAL: 'Đề xuất luật mẫu' }
export const CONTRIB_STATUS = { PENDING: ['Chờ duyệt', 'gray'], ACCEPTED: ['Đã chấp nhận', 'low'], REJECTED: ['Đã từ chối', 'high'] }
export const ROLE = { USER: 'Người dùng', MODERATOR: 'Kiểm duyệt viên', ADMIN: 'Quản trị viên' }
export const USER_STATUS = { ACTIVE: ['Hoạt động', 'low'], LOCKED: ['Bị khóa', 'high'] }
export const VIOLATION = { FAKE_NEWS: 'Tin giả', TOXIC: 'Nội dung độc hại' }
export const MATCH = { PHRASE: 'Cụm từ', PATTERN: 'Mẫu câu' }
export const MIN_RISK = { MEDIUM: 'Trung bình', HIGH: 'Cao' }
export const RULE_STATUS = { ACTIVE: ['Đang áp dụng', 'low'], INACTIVE: ['Ngưng', 'gray'] }
export const SRC_STATUS = { ENABLED: ['Đang bật', 'low'], DISABLED: ['Đã tắt', 'gray'] }
export const MODEL_STATUS = { CANDIDATE: ['Ứng viên', 'gray'], ACTIVE: ['Đang chạy', 'low'], ARCHIVED: ['Lưu trữ', 'gray'] }
// Menu theo vai trò (Bảng 3.4.2.1)
const U = [['/kiem-tra', 'Kiểm tra văn bản'], ['/lich-su', 'Lịch sử kiểm tra'], ['/dong-gop', 'Gửi đóng góp']]
export const MENU = {
  ANON: [['/kiem-tra', 'Kiểm tra văn bản'], ['/dang-nhap', 'Đăng nhập'], ['/dang-ky', 'Đăng ký']],
  USER: U,
  MODERATOR: [...U, ['/kiem-duyet', 'Kiểm duyệt đóng góp'], ['/luat-mau', 'Quản lý luật mẫu'], ['/thong-ke', 'Thống kê']],
  ADMIN: [...U, ['/tai-khoan', 'Quản lý tài khoản'], ['/nguon', 'Quản lý nguồn đối chiếu'], ['/hoc-lien-tuc', 'Học liên tục và mô hình'], ['/thong-ke', 'Thống kê và lệch dữ liệu'], ['/ten-mien', 'Uy tín tên miền'], ['/khoa-api', 'Khóa API']],
}

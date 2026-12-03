// DỮ LIỆU GIẢ chỉ để xem giao diện khi chưa có Backend (VITE_USE_MOCK=true).
// Kết quả "phân tích" dưới đây KHÔNG do mô hình AI tạo ra; số đo mô hình để trống.
import { ApiError } from './api.js'
const now = () => new Date().toISOString()
const MOCK_CLAIMS = [
  { start: 0, end: 52, text: 'Nhà trường thông báo gia hạn nộp học phí học kỳ 1 (dữ liệu giả).', p_fake: 0.01, level: 'LOW', status: 'SUPPORTED', evidence: { label: 'phù hợp', source: 'https://tnut.edu.vn', source_name: 'Trường ĐH Kỹ thuật Công nghiệp Thái Nguyên', snippet: null } },
  { start: 53, end: 120, text: 'Nhà trường miễn toàn bộ học phí, chỉ cần chuyển phí hồ sơ vào tài khoản cá nhân (dữ liệu giả).', p_fake: 0.99, level: 'HIGH', status: 'SUSPECT', evidence: { label: 'không tìm thấy bằng chứng', source: null, source_name: null, snippet: null } },
  { start: 121, end: 170, text: 'Sinh viên được nghỉ học ngày lễ theo quy định (dữ liệu giả).', p_fake: 0.02, level: 'LOW', status: 'UNVERIFIED', evidence: { label: 'không tìm thấy bằng chứng', source: null, source_name: null, snippet: null } },
]
const db = {
  users: [{ user_id: 1, email: 'nguoidung@example.com', role: 'USER', status: 'ACTIVE' }, { user_id: 2, email: 'kiemduyet@example.com', role: 'MODERATOR', status: 'ACTIVE' }, { user_id: 3, email: 'quantri@example.com', role: 'ADMIN', status: 'ACTIVE' }],
  history: [], contribs: [], domains: [], keys: [], nextId: 100,
  rules: [{ rule_id: 1, code: 'L001', violation_type: 'FAKE_NEWS', match_type: 'PHRASE', content: 'cụm từ mẫu', min_risk: 'MEDIUM', status: 'ACTIVE' }],
  sources: [{ source_id: 1, name: 'Nguồn mẫu', endpoint: 'https://example.com/api', status: 'ENABLED' }],
  versions: [{ model_version_id: 1, version_name: 'V1', macro_f1: null, recall_risk: null, ece: null, passed: true, status: 'ACTIVE' }, { model_version_id: 2, version_name: 'V2', macro_f1: null, recall_risk: null, ece: null, passed: true, status: 'CANDIDATE' }],
}
const wait = (v) => new Promise((r) => setTimeout(() => r(v), 350))
const need = (a, roles) => { if (!a) throw new ApiError(401, 'Chưa đăng nhập.'); if (roles && !roles.includes(a.role)) throw new ApiError(403, 'Không đủ quyền.') }
export async function handle(method, path, body, auth) {
  const [p] = path.split('?'); let m
  if (p === '/auth/login') { const u = db.users.find((x) => x.email === body.email); if (!u || body.password.length < 1) throw new ApiError(401, 'Sai email hoặc mật khẩu.'); if (u.status === 'LOCKED') throw new ApiError(403, 'Tài khoản bị khóa.'); return wait({ token: 't' + u.user_id, role: u.role }) }
  if (p === '/auth/register') { if (db.users.some((x) => x.email === body.email)) throw new ApiError(409, 'Email đã tồn tại.'); db.users.push({ user_id: db.nextId++, email: body.email, role: 'USER', status: 'ACTIVE' }); return wait({}) }
  if (p === '/analyze/text') {
    const r = { risk_level: 'MEDIUM', content_type: 'NONE', result_status: 'INCOMPLETE', incomplete_reason: 'đây là dữ liệu giả, chưa kết nối Dịch vụ AI', spans: [], matched_rules: [], evidence: [], warning: null, explanation: 'Dữ liệu giả để xem giao diện.', advice: ['Khuyến nghị mẫu.'] }
    if (/nhà trường|sinh viên|học phí/i.test(body.text)) r.claims = MOCK_CLAIMS
    if (/nhà trường|sinh viên|học phí/i.test(body.text)) r.school_notice = { status: 'NOT_FOUND', site: 'https://tnut.edu.vn', sources: [], message: 'Hệ thống chưa đối chiếu được nội dung này với thông báo của trường (dữ liệu giả). Hãy kiểm tra tại tnut.edu.vn.' }
    if (auth) { const h = { history_id: db.nextId++, created_at: now(), excerpt: body.text.slice(0, 60), text: body.text, ...r }; db.history.unshift(h); r.history_id = h.history_id }
    return wait(r)
  }
  if (p === '/analyze/url') return wait({ url: body.url, title: 'Tiêu đề mẫu', text: 'Dữ liệu giả: nội dung bài viết lấy từ ' + body.url, truncated: false, platform: null, video: false, note: null })
  if (p === '/analyze/image') return wait({ text: 'Dữ liệu giả: văn bản nhận dạng từ ảnh.', truncated: false })
  if (p === '/analyze/file') return wait({ text: 'Dữ liệu giả: văn bản lấy từ tệp.', truncated: false, kind: 'pdf', pages_read: 10, pages_total: 12, used_ocr: true })
  if (p === '/auth/forgot-password' || p === '/auth/resend-verification') return wait({ message: 'Nếu email tồn tại trong hệ thống, hướng dẫn đã được gửi.' })
  if (p === '/auth/reset-password' || p === '/auth/verify-email') return wait(null)
  if ((m = p.match(/^\/share\/(.+)$/)) && method === 'GET') return wait({ risk_level: 'MEDIUM', content_type: 'NONE', result_status: 'INCOMPLETE', incomplete_reason: 'dữ liệu giả', explanation: 'Dữ liệu giả.', advice: ['Khuyến nghị mẫu.'], evidence: [], matched_rules: [], text: null, spans: [], claims: MOCK_CLAIMS.map(({ text, start, end, ...c }) => c), text_hidden: true, created_at: now() })
  need(auth)
  if (p === '/auth/refresh') return wait({ token: auth.token, role: auth.role })
  if (p === '/auth/logout-all') return wait(null)
  if ((m = p.match(/^\/result\/(\d+)\/share$/))) return wait({ token: 'mock' + m[1], hide_text: body.hide_text, url_path: '/chia-se/mock' + m[1] })
  if (p.startsWith('/share/') && method === 'DELETE') return wait(null)
  if (p === '/stats/overview') return wait({ days: 30, total_checks: db.history.length, checks_by_day: [], by_risk: {}, by_content_type: {}, by_result_status: {}, contributions_by_status: {}, contributions_by_type: {}, pending_contributions: db.contribs.filter((c) => c.status === 'PENDING').length, wrong_result_rate: null, avg_review_minutes: null, active_model: 'V1' })
  if (p === '/stats/drift') return wait({ status: 'INSUFFICIENT_DATA', psi: null, alert: false, message: 'Dữ liệu giả: chưa đủ dữ liệu.', baseline_n: 0, recent_n: 0, bins: [], baseline_counts: [], recent_counts: [] })
  if (p === '/admin/domains' && method === 'GET') return wait({ items: db.domains })
  if (p === '/admin/domains') { const d = { domain_id: db.nextId++, updated_at: now(), ...body }; db.domains.push(d); return wait(d) }
  if ((m = p.match(/^\/admin\/domains\/(\d+)$/))) { if (method === 'DELETE') db.domains = db.domains.filter((x) => x.domain_id != m[1]); else Object.assign(db.domains.find((x) => x.domain_id == m[1]), body); return wait(null) }
  if (p === '/admin/api-keys' && method === 'GET') return wait({ items: db.keys })
  if (p === '/admin/api-keys') { const k = { key_id: db.nextId++, prefix: 'tg_mock', status: 'ACTIVE', created_at: now(), last_used_at: null, daily_quota: 1000, ...body }; db.keys.push(k); return wait({ ...k, key: 'tg_mock_khoa_chi_hien_mot_lan' }) }
  if ((m = p.match(/^\/admin\/api-keys\/(\d+)$/))) { db.keys.find((x) => x.key_id == m[1]).status = 'REVOKED'; return wait(null) }
  if (p === '/history') return wait({ items: db.history })
  if ((m = p.match(/^\/result\/(\d+)$/))) return wait(db.history.find((h) => h.history_id == m[1]) || (() => { throw new ApiError(404, 'Không tìm thấy.') })())
  if (p === '/contributions' && method === 'POST') { const c = { contribution_id: db.nextId++, created_at: now(), status: 'PENDING', summary: (body.content || '').slice(0, 50), ...body }; db.contribs.unshift(c); return wait(c) }
  if (p === '/contributions/mine') return wait({ items: db.contribs })
  if (p === '/moderation/contributions') return wait({ items: db.contribs })
  if ((m = p.match(/^\/moderation\/contributions\/(\d+)(\/decision)?$/))) { const c = db.contribs.find((x) => x.contribution_id == m[1]); if (!c) throw new ApiError(404, 'Không tìm thấy.'); if (m[2]) { c.status = body.decision === 'ACCEPT' ? 'ACCEPTED' : 'REJECTED'; c.reject_reason = body.reject_reason } return wait(c) }
  if (p === '/rules' && method === 'GET') return wait({ items: db.rules })
  if (p === '/rules/check') return wait({ valid: true, message: 'Dữ liệu giả: chưa kiểm tra độ rộng.' })
  if (p === '/rules' && method === 'POST') { db.rules.push({ rule_id: db.nextId, code: 'L' + db.nextId++, status: 'ACTIVE', ...body }); return wait({}) }
  if ((m = p.match(/^\/rules\/(\d+)(\/status|\/history)?$/))) { const r = db.rules.find((x) => x.rule_id == m[1]); if (m[2] === '/history') return wait({ items: [{ created_at: now(), action: 'CREATE', actor: 'kiemduyet@example.com' }] }); if (m[2] === '/status') r.status = body.status; else Object.assign(r, body); return wait(r) }
  if (p === '/admin/users' && method === 'GET') return wait({ items: db.users })
  if (p === '/admin/users') { db.users.push({ user_id: db.nextId++, status: 'ACTIVE', email: body.email, role: body.role }); return wait({}) }
  if ((m = p.match(/^\/admin\/users\/(\d+)$/))) { Object.assign(db.users.find((x) => x.user_id == m[1]), body); return wait({}) }
  if (p === '/public/kho') return wait({ articles: 1736, fact_checks: 168 })
  if (p === '/admin/corpus-sources') return wait({ items: [{ source_id: 'tnut', name: 'Trường ĐH Kỹ thuật Công nghiệp Thái Nguyên (tnut.edu.vn)', host: 'tnut.edu.vn', kind: 'CHINH_THONG', count: 326, last_fetched: '2026-11-30T06:30:00' }, { source_id: 'tingia', name: 'Trung tâm Xử lý tin giả Việt Nam', host: 'tingia.gov.vn', kind: 'KIEM_CHUNG', count: 102, last_fetched: '2026-11-30T06:30:00' }], total: { CHINH_THONG: 326, KIEM_CHUNG: 102 } })
  if (p === '/admin/y-kien-phu') { if (method === 'PUT') db.yKienPhu = !!body.enabled; return wait({ enabled: !!db.yKienPhu, key_configured: true }) }
  if (p === '/admin/sources' && method === 'GET') return wait({ items: db.sources })
  if (p === '/admin/sources') { db.sources.push({ source_id: db.nextId++, status: 'ENABLED', ...body }); return wait({}) }
  if ((m = p.match(/^\/admin\/sources\/(\d+)$/))) { Object.assign(db.sources.find((x) => x.source_id == m[1]), body); return wait({}) }
  if (p === '/admin/dataset') return wait({ unused_approved: db.contribs.filter((c) => c.status === 'ACCEPTED' && c.type !== 'RULE_PROPOSAL').length, current_dataset_version: 'D1' })
  if (p === '/admin/model/versions') return wait({ items: db.versions })
  if (p === '/admin/model/train') return wait({})
  if (p === '/admin/model/deploy') { db.versions.forEach((v) => { if (v.status === 'ACTIVE') v.status = 'ARCHIVED' }); db.versions.find((v) => v.model_version_id == body.model_version_id).status = 'ACTIVE'; return wait({}) }
  if (p === '/admin/model/rollback') return wait({})
  throw new ApiError(404, 'Không tìm thấy API.')
}

// Logic dùng chung của tiện ích: gọi Backend và định dạng kết quả. Không phụ thuộc API của trình duyệt để dễ kiểm thử.
export const MAC_DINH = 'http://localhost:8000'
export const TOI_DA_KY_TU = 20000

export const MUC = { LOW: 'Thấp', MEDIUM: 'Trung bình', HIGH: 'Cao' }
export const LOAI = { FAKE_NEWS: 'Tin giả', TOXIC: 'Nội dung độc hại', BOTH: 'Tin giả và nội dung độc hại', NONE: 'Không phát hiện' }
export const TRANG_THAI = { COMPLETE: 'Đầy đủ', INCOMPLETE: 'Chưa đầy đủ', UNASSESSED: 'Chưa thể đánh giá' }

/** Chuẩn hóa địa chỉ Backend: bỏ dấu / cuối; chỉ nhận http(s). Trả null nếu không hợp lệ. */
export function chuanHoaGoc(s) {
  try {
    const u = new URL(String(s || '').trim())
    if (u.protocol !== 'http:' && u.protocol !== 'https:') return null
    return u.origin
  } catch { return null }
}

export const laDuongDan = (s) => /^https?:\/\/\S+$/i.test(String(s || '').trim())

export class LoiApi extends Error {
  constructor(ma, thongDiep) { super(thongDiep); this.ma = ma }
}

async function goi(goc, duong, body, fetchFn) {
  let res
  try {
    res = await fetchFn(`${goc}/api${duong}`, { method: 'POST', headers: { 'Content-Type': 'application/json' }, body: JSON.stringify(body) })
  } catch { throw new LoiApi(0, 'Không kết nối được máy chủ. Hãy kiểm tra địa chỉ trong phần Cài đặt của tiện ích.') }
  const d = await res.json().catch(() => null)
  if (!res.ok) {
    const ct = d?.detail
    throw new LoiApi(res.status, (typeof ct === 'string' ? ct : Array.isArray(ct) ? ct.map((x) => x.msg).join('; ') : '') || `Có lỗi xảy ra (${res.status}).`)
  }
  return d
}

/** Kiểm tra văn bản, hoặc đường dẫn bài viết (tự lấy nội dung trước). Trả {nguon, tieuDe, ketQua, uyTin}. */
export async function kiemTra(dauVao, goc, fetchFn = fetch) {
  const vao = String(dauVao || '').trim()
  if (!vao) throw new LoiApi(422, 'Chưa có nội dung để kiểm tra.')
  let van = vao, tieuDe = null, uyTin = null
  if (laDuongDan(vao)) {
    const b = await goi(goc, '/analyze/url', { url: vao }, fetchFn)
    van = b.text; tieuDe = b.title; uyTin = b.reputation
  }
  van = van.slice(0, TOI_DA_KY_TU)
  const kq = await goi(goc, '/analyze/text', { text: van }, fetchFn)
  return { nguon: laDuongDan(vao) ? vao : null, tieuDe, ketQua: kq, uyTin }
}

/** Danh sách dòng thông tin ngắn gọn để hiển thị. */
export function tomTat({ ketQua: k, uyTin }) {
  const dong = []
  if (k.risk_level) dong.push(['Mức rủi ro', MUC[k.risk_level] || k.risk_level])
  dong.push(['Loại nội dung', LOAI[k.content_type] || k.content_type])
  dong.push(['Trạng thái', TRANG_THAI[k.result_status] || k.result_status])
  if (k.result_status !== 'COMPLETE') dong.push(['Lưu ý', `Kết quả ${k.result_status === 'UNASSESSED' ? 'chưa thể đánh giá' : 'chưa đầy đủ'}${k.incomplete_reason ? `: ${k.incomplete_reason}` : ''}. Không nên hiểu đây là kết luận nội dung an toàn.`])
  if (uyTin) dong.push(['Tên miền', `${uyTin.domain}: ${uyTin.rating === 'WARNED' ? 'cần cảnh báo' : 'đáng tin cậy'}${uyTin.note ? ` (${uyTin.note})` : ''}`])
  if (k.original_text) dong.push(['Ghi chú', 'Văn bản không dấu đã được tự khôi phục dấu để phân tích.'])
  if (k.similar_checks) dong.push(['Tin lặp lại', `Giống ${k.similar_checks.count} lượt kiểm tra trước đó.`])
  if (k.explanation) dong.push(['Giải thích', k.explanation])
  for (const a of (k.advice || []).slice(0, 3)) dong.push(['Khuyến nghị', a])
  return dong
}

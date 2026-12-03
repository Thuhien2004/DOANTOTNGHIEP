// Chạy: node --test extension/test
import assert from 'node:assert/strict'
import { test } from 'node:test'
import { LoiApi, chuanHoaGoc, kiemTra, laDuongDan, tomTat } from '../chung.js'

const phanHoi = (ma, body) => ({ ok: ma < 400, status: ma, json: async () => body })
const KQ = { risk_level: 'HIGH', content_type: 'FAKE_NEWS', result_status: 'COMPLETE', explanation: 'gt', advice: ['a', 'b', 'c', 'd'] }

test('chuẩn hóa địa chỉ máy chủ', () => {
  assert.equal(chuanHoaGoc('http://localhost:8000/'), 'http://localhost:8000')
  assert.equal(chuanHoaGoc('https://api.example.vn/abc?x=1'), 'https://api.example.vn')
  assert.equal(chuanHoaGoc('javascript:alert(1)'), null)
  assert.equal(chuanHoaGoc('ftp://x.vn'), null)
  assert.equal(chuanHoaGoc('không hợp lệ'), null)
})

test('nhận diện đường dẫn', () => {
  assert.ok(laDuongDan('https://vnexpress.net/bai.html'))
  assert.ok(!laDuongDan('Đây là một câu văn có https://x.vn ở giữa'))
  assert.ok(!laDuongDan(''))
})

test('văn bản thường: chỉ gọi /analyze/text', async () => {
  const goi = []
  const f = async (url, o) => { goi.push([url, JSON.parse(o.body)]); return phanHoi(200, KQ) }
  const r = await kiemTra('  Tin nóng hôm nay  ', 'http://s', f)
  assert.deepEqual(goi, [['http://s/api/analyze/text', { text: 'Tin nóng hôm nay' }]])
  assert.equal(r.nguon, null)
})

test('đường dẫn: lấy bài trước rồi mới kiểm tra, kèm uy tín tên miền', async () => {
  const goi = []
  const f = async (url, o) => {
    const b = JSON.parse(o.body); goi.push(url)
    return url.endsWith('/analyze/url') ? phanHoi(200, { title: 'T', text: 'Nội dung bài', reputation: { domain: 'x.vn', rating: 'WARNED', note: 'n' } }) : (assert.equal(b.text, 'Nội dung bài'), phanHoi(200, KQ))
  }
  const r = await kiemTra('https://x.vn/bai', 'http://s', f)
  assert.deepEqual(goi, ['http://s/api/analyze/url', 'http://s/api/analyze/text'])
  assert.equal(r.tieuDe, 'T')
  assert.ok(tomTat(r).some(([k, v]) => k === 'Tên miền' && v.includes('cần cảnh báo')))
})

test('cắt văn bản quá dài trước khi gửi', async () => {
  let dai = 0
  await kiemTra('a'.repeat(50000), 'http://s', async (u, o) => { dai = JSON.parse(o.body).text.length; return phanHoi(200, KQ) })
  assert.equal(dai, 20000)
})

test('lỗi từ máy chủ được chuyển thành thông báo rõ ràng', async () => {
  await assert.rejects(kiemTra('Văn bản', 'http://s', async () => phanHoi(429, { detail: 'Bạn gửi quá nhiều yêu cầu.' })),
    (e) => e instanceof LoiApi && e.ma === 429 && e.message.includes('quá nhiều'))
  await assert.rejects(kiemTra('Văn bản', 'http://s', async () => phanHoi(422, { detail: [{ msg: 'a' }, { msg: 'b' }] })), (e) => e.message === 'a; b')
  await assert.rejects(kiemTra('Văn bản', 'http://s', async () => { throw new TypeError('fetch failed') }), (e) => e.ma === 0 && e.message.includes('Cài đặt'))
  await assert.rejects(kiemTra('   ', 'http://s', async () => phanHoi(200, KQ)), (e) => e.ma === 422)
})

test('tóm tắt: cảnh báo kết quả chưa đầy đủ và giới hạn 3 khuyến nghị', () => {
  const dong = tomTat({ ketQua: { ...KQ, result_status: 'INCOMPLETE', incomplete_reason: 'thiếu bằng chứng', similar_checks: { count: 2 } }, uyTin: null })
  assert.ok(dong.some(([k, v]) => k === 'Lưu ý' && v.includes('thiếu bằng chứng') && v.includes('không nên')) || dong.some(([k, v]) => k === 'Lưu ý' && v.includes('Không nên')))
  assert.equal(dong.filter(([k]) => k === 'Khuyến nghị').length, 3)
  assert.ok(dong.some(([k, v]) => k === 'Tin lặp lại' && v.includes('2')))
})

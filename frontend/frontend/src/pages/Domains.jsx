import { useEffect, useState } from 'react'
import { api } from '../api.js'
import { Badge, Card, Field, Btn, Notice, Select, confirmAction, fmt, useAction } from '../components/ui.jsx'

const RATING = { TRUSTED: ['Đáng tin cậy', 'low'], WARNED: ['Cần cảnh báo', 'high'] }
const EMPTY = { domain: '', rating: 'TRUSTED', note: '' }

export default function Domains() {
  const L = useAction(), F = useAction(); const [rows, setRows] = useState([]); const [f, setF] = useState(EMPTY)
  const load = () => L.run(async () => setRows((await api.domains()).items || []))
  useEffect(() => { load() }, [])
  const add = async (e) => {
    e.preventDefault()
    if (await F.run(() => api.domainCreate({ domain: f.domain, rating: f.rating, note: f.note || null }), 'Đã thêm tên miền.')) { setF(EMPTY); load() }
  }
  const flip = async (d) => {
    const to = d.rating === 'TRUSTED' ? 'WARNED' : 'TRUSTED'
    if (await L.run(() => api.domainUpdate(d.domain_id, { rating: to }))) load()
  }
  const del = async (d) => { if (confirmAction(`Xóa tên miền ${d.domain}?`) && await L.run(async () => { await api.domainDelete(d.domain_id); return true })) load() } // 204 không có nội dung nên phải trả true
  return (<>
    <h2>Uy tín tên miền</h2>
    <p className="hint">Khi người dùng nhập đường dẫn bài viết, hệ thống hiển thị uy tín của tên miền theo danh sách này. Danh sách do quản trị viên khai báo, chỉ mang tính tham khảo và không thay cho việc kiểm tra nội dung từng bài.</p>
    <Notice kind="error">{L.err}</Notice>
    <table><thead><tr><th>Tên miền</th><th>Đánh giá</th><th>Ghi chú</th><th>Cập nhật</th><th>Thao tác</th></tr></thead>
      <tbody>{rows.map((d) => <tr key={d.domain_id}><td>{d.domain}</td><td><Badge map={RATING} value={d.rating} /></td><td>{d.note}</td><td>{fmt(d.updated_at)}</td>
        <td className="acts"><Btn onClick={() => flip(d)}>Đổi đánh giá</Btn><Btn onClick={() => del(d)}>Xóa</Btn></td></tr>)}
        {!rows.length && !L.busy && <tr><td colSpan="5" className="empty">Chưa có tên miền nào.</td></tr>}</tbody></table>
    <Card title="Thêm tên miền"><form onSubmit={add}>
      <div className="row">
        <Field label="Tên miền"><input required value={f.domain} onChange={(e) => setF({ ...f, domain: e.target.value })} placeholder="vi-du.vn" /></Field>
        <Field label="Đánh giá"><Select map={RATING} value={f.rating} onChange={(v) => setF({ ...f, rating: v })} /></Field>
        <Field label="Ghi chú (tùy chọn)"><input value={f.note} onChange={(e) => setF({ ...f, note: e.target.value })} placeholder="Lý do đánh giá" /></Field></div>
      <Notice kind="error">{F.err}</Notice><Notice kind="ok">{F.ok}</Notice><Btn primary disabled={F.busy}>{F.busy ? 'Đang xử lý...' : 'Thêm'}</Btn></form></Card></>)
}

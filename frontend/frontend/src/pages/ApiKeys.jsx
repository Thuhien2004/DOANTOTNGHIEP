import { useEffect, useState } from 'react'
import { api } from '../api.js'
import { Badge, Card, Field, Btn, Notice, confirmAction, fmt, useAction } from '../components/ui.jsx'

const KEY_STATUS = { ACTIVE: ['Đang hoạt động', 'low'], REVOKED: ['Đã thu hồi', 'gray'] }

export default function ApiKeys() {
  const L = useAction(), F = useAction(); const [rows, setRows] = useState([]); const [f, setF] = useState({ name: '', daily_quota: 1000 })
  const [moi, setMoi] = useState(null) // khóa vừa tạo: chỉ hiển thị một lần
  const load = () => L.run(async () => setRows((await api.apiKeys()).items || []))
  useEffect(() => { load() }, [])
  const add = async (e) => {
    e.preventDefault()
    const r = await F.run(() => api.apiKeyCreate({ name: f.name, daily_quota: Number(f.daily_quota) }))
    if (r) { setMoi(r.key); setF({ name: '', daily_quota: 1000 }); load() }
  }
  const revoke = async (k) => { if (confirmAction(`Thu hồi khóa “${k.name}”? Bên đang dùng khóa này sẽ không gọi được API nữa.`) && await L.run(async () => { await api.apiKeyRevoke(k.key_id); return true })) load() }
  return (<>
    <h2>Khóa API cho bên thứ ba</h2>
    <p className="hint">Bên thứ ba gọi <code>POST /api/v1/analyze</code> với tiêu đề <code>X-API-Key</code>. Kết quả không được lưu vào lịch sử của ai. Mỗi khóa có hạn mức yêu cầu mỗi ngày.</p>
    <Notice kind="error">{L.err}</Notice>
    {moi && <Notice kind="warn">Khóa mới (chỉ hiển thị một lần, hãy sao chép ngay): <code className="secret">{moi}</code> <Btn onClick={() => { navigator.clipboard?.writeText(moi); }}>Sao chép</Btn> <Btn onClick={() => setMoi(null)}>Đã lưu</Btn></Notice>}
    <table><thead><tr><th>Tên</th><th>Tiền tố</th><th>Hạn mức/ngày</th><th>Trạng thái</th><th>Dùng lần cuối</th><th>Thao tác</th></tr></thead>
      <tbody>{rows.map((k) => <tr key={k.key_id}><td>{k.name}</td><td><code>{k.prefix}…</code></td><td>{k.daily_quota}</td><td><Badge map={KEY_STATUS} value={k.status} /></td><td>{fmt(k.last_used_at) || 'chưa dùng'}</td>
        <td className="acts">{k.status === 'ACTIVE' && <Btn onClick={() => revoke(k)}>Thu hồi</Btn>}</td></tr>)}
        {!rows.length && !L.busy && <tr><td colSpan="6" className="empty">Chưa có khóa API nào.</td></tr>}</tbody></table>
    <Card title="Tạo khóa mới"><form onSubmit={add}>
      <div className="row">
        <Field label="Tên đơn vị sử dụng"><input required maxLength="100" value={f.name} onChange={(e) => setF({ ...f, name: e.target.value })} placeholder="Ví dụ: Tòa soạn A" /></Field>
        <Field label="Hạn mức mỗi ngày"><input type="number" min="1" max="100000" required value={f.daily_quota} onChange={(e) => setF({ ...f, daily_quota: e.target.value })} /></Field></div>
      <Notice kind="error">{F.err}</Notice><Btn primary disabled={F.busy}>{F.busy ? 'Đang xử lý...' : 'Tạo khóa'}</Btn></form></Card></>)
}

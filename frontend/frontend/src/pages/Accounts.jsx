import { useEffect, useState } from 'react'
import { api } from '../api.js'
import { ROLE, USER_STATUS } from '../labels.js'
import { Badge, Card, Field, Btn, Notice, Select, confirmAction, useAction } from '../components/ui.jsx'
export default function Accounts() {
  const L = useAction(), F = useAction(); const [users, setUsers] = useState([]); const [f, setF] = useState({ email: '', password: '', role: 'MODERATOR' })
  const load = () => L.run(async () => setUsers((await api.users()).items || []))
  useEffect(() => { load() }, [])
  const upd = async (u, body, msg) => { if (confirmAction(msg) && await L.run(() => api.userUpdate(u.user_id, body))) load() }
  const create = async (e) => { e.preventDefault()
    if (f.password.length < 8) return F.setErr('Mật khẩu cần tối thiểu 8 ký tự.')
    if (await F.run(() => api.userCreate(f), 'Đã cấp tài khoản.')) { setF({ email: '', password: '', role: 'MODERATOR' }); load() } }
  return (<>
    <h2>Quản lý tài khoản và phân quyền</h2><Notice kind="error">{L.err}</Notice>
    <table><thead><tr><th>Email</th><th>Vai trò</th><th>Trạng thái</th><th>Thao tác</th></tr></thead>
      <tbody>{users.map((u) => <tr key={u.user_id}><td>{u.email}</td>
        <td><select value={u.role} onChange={(e) => upd(u, { role: e.target.value }, `Đổi vai trò của ${u.email}?`)}>{Object.entries(ROLE).map(([k, v]) => <option key={k} value={k}>{v}</option>)}</select></td>
        <td><Badge map={USER_STATUS} value={u.status} /></td>
        <td><Btn onClick={() => upd(u, { status: u.status === 'ACTIVE' ? 'LOCKED' : 'ACTIVE' }, u.status === 'ACTIVE' ? `Khóa tài khoản ${u.email}?` : `Mở khóa ${u.email}?`)}>{u.status === 'ACTIVE' ? 'Khóa' : 'Mở khóa'}</Btn></td></tr>)}</tbody></table>
    <Card title="Cấp tài khoản kiểm duyệt viên hoặc quản trị viên"><form onSubmit={create}>
      <div className="row"><Field label="Email"><input type="email" required value={f.email} onChange={(e) => setF({ ...f, email: e.target.value })} placeholder="Nhập email" /></Field>
        <Field label="Mật khẩu ban đầu"><input type="password" required value={f.password} onChange={(e) => setF({ ...f, password: e.target.value })} placeholder="Nhập mật khẩu" /></Field>
        <Field label="Vai trò"><Select map={{ MODERATOR: ROLE.MODERATOR, ADMIN: ROLE.ADMIN }} value={f.role} onChange={(v) => setF({ ...f, role: v })} /></Field></div>
      <Notice kind="error">{F.err}</Notice><Notice kind="ok">{F.ok}</Notice><Btn primary disabled={F.busy}>{F.busy ? 'Đang xử lý...' : 'Cấp tài khoản'}</Btn></form></Card></>)
}

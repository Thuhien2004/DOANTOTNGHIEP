import { useState } from 'react'
import { Link, useNavigate } from 'react-router-dom'
import { api } from '../api.js'
import { useAuth } from '../auth.jsx'
import { Card, Field, Btn, Notice, useAction } from '../components/ui.jsx'
export default function Login() {
  const nav = useNavigate(); const { signIn } = useAuth()
  const L = useAction(), R = useAction()
  const [li, setLi] = useState({ email: '', password: '' })
  const [rg, setRg] = useState({ email: '', password: '', confirm: '' })
  const login = async (e) => {
    e.preventDefault()
    const r = await L.run(() => api.login(li))
    if (r) { signIn({ token: r.token, role: r.role, email: li.email }); nav('/kiem-tra') }
  }
  const register = async (e) => {
    e.preventDefault()
    if (rg.password !== rg.confirm) return R.setErr('Mật khẩu nhập lại không khớp.')
    if (rg.password.length < 8) return R.setErr('Mật khẩu cần tối thiểu 8 ký tự.')
    await R.run(() => api.register({ email: rg.email, password: rg.password }), 'Đăng ký thành công. Nếu hệ thống yêu cầu, hãy mở email để xác thực rồi đăng nhập.')
  }
  return (<>
    <h2>Đăng nhập và đăng ký</h2>
    <div className="cols">
      <Card title="Đăng nhập">
        <form onSubmit={login}>
          <Field label="Email"><input type="email" required value={li.email} onChange={(e) => setLi({ ...li, email: e.target.value })} placeholder="Nhập email" /></Field>
          <Field label="Mật khẩu"><input type="password" required value={li.password} onChange={(e) => setLi({ ...li, password: e.target.value })} placeholder="Nhập mật khẩu" /></Field>
          <Notice kind="error">{L.err}</Notice>
          <Btn primary disabled={L.busy}>{L.busy ? 'Đang xử lý...' : 'Đăng nhập'}</Btn> <Link to="/quen-mat-khau">Quên mật khẩu?</Link>
          <p className="hint">Dùng chung cho người dùng, kiểm duyệt viên và quản trị viên. Tài khoản kiểm duyệt viên và quản trị viên do quản trị viên cấp, không đăng ký tại đây.</p>
        </form>
      </Card>
      <Card title="Đăng ký tài khoản">
        <form onSubmit={register}>
          <Field label="Email"><input type="email" required value={rg.email} onChange={(e) => setRg({ ...rg, email: e.target.value })} placeholder="Nhập email" /></Field>
          <Field label="Mật khẩu"><input type="password" required value={rg.password} onChange={(e) => setRg({ ...rg, password: e.target.value })} placeholder="Nhập mật khẩu" /></Field>
          <Field label="Nhập lại mật khẩu"><input type="password" required value={rg.confirm} onChange={(e) => setRg({ ...rg, confirm: e.target.value })} placeholder="Nhập lại mật khẩu" /></Field>
          <Notice kind="error">{R.err}</Notice><Notice kind="ok">{R.ok}</Notice>
          <Btn primary disabled={R.busy}>{R.busy ? 'Đang xử lý...' : 'Đăng ký'}</Btn>
        </form>
      </Card>
    </div></>)
}

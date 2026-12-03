import { useEffect, useState } from 'react'
import { Link, useNavigate, useSearchParams } from 'react-router-dom'
import { api } from '../api.js'
import { Card, Field, Btn, Notice, useAction } from '../components/ui.jsx'

// Quên mật khẩu: luôn hiện cùng một thông báo dù email có tồn tại hay không (Backend cũng làm vậy).
export function ForgotPassword() {
  const A = useAction(); const [email, setEmail] = useState('')
  const submit = async (e) => { e.preventDefault(); await A.run(async () => { await api.forgotPassword(email) }, 'Nếu email tồn tại trong hệ thống, hướng dẫn đặt lại mật khẩu đã được gửi. Liên kết có hiệu lực trong thời gian ngắn.') }
  return (<>
    <h2>Quên mật khẩu</h2>
    <Card title="Nhận liên kết đặt lại mật khẩu"><form onSubmit={submit}>
      <Field label="Email đã đăng ký"><input type="email" required value={email} onChange={(e) => setEmail(e.target.value)} placeholder="Nhập email" /></Field>
      <Notice kind="error">{A.err}</Notice><Notice kind="ok">{A.ok}</Notice>
      <Btn primary disabled={A.busy}>{A.busy ? 'Đang xử lý...' : 'Gửi liên kết'}</Btn>{' '}<Link to="/dang-nhap">Quay lại đăng nhập</Link></form></Card></>)
}

export function ResetPassword() {
  const [q] = useSearchParams(); const token = q.get('token') || ''; const nav = useNavigate(); const A = useAction()
  const [p, setP] = useState({ password: '', confirm: '' })
  const submit = async (e) => {
    e.preventDefault()
    if (p.password.length < 8) return A.setErr('Mật khẩu cần tối thiểu 8 ký tự.')
    if (p.password !== p.confirm) return A.setErr('Mật khẩu nhập lại không khớp.')
    if (await A.run(async () => { await api.resetPassword(token, p.password); return true }, 'Đã đặt lại mật khẩu. Mọi phiên đăng nhập cũ đã bị đăng xuất.')) setTimeout(() => nav('/dang-nhap'), 1500)
  }
  if (!token) return <><h2>Đặt lại mật khẩu</h2><Notice kind="error">Liên kết không hợp lệ. Vui lòng yêu cầu liên kết mới.</Notice><Link to="/quen-mat-khau">Yêu cầu liên kết mới</Link></>
  return (<>
    <h2>Đặt lại mật khẩu</h2>
    <Card title="Mật khẩu mới"><form onSubmit={submit}>
      <Field label="Mật khẩu mới"><input type="password" required value={p.password} onChange={(e) => setP({ ...p, password: e.target.value })} /></Field>
      <Field label="Nhập lại mật khẩu"><input type="password" required value={p.confirm} onChange={(e) => setP({ ...p, confirm: e.target.value })} /></Field>
      <Notice kind="error">{A.err}</Notice><Notice kind="ok">{A.ok}</Notice>
      <Btn primary disabled={A.busy || !!A.ok}>{A.busy ? 'Đang xử lý...' : 'Đặt lại mật khẩu'}</Btn></form></Card></>)
}

export function VerifyEmail() {
  const [q] = useSearchParams(); const token = q.get('token') || ''; const A = useAction()
  useEffect(() => { if (token) A.run(async () => { await api.verifyEmail(token) }, 'Đã xác thực email. Bạn có thể đăng nhập.') }, [token])
  return (<>
    <h2>Xác thực email</h2>
    {!token && <Notice kind="error">Liên kết không hợp lệ.</Notice>}
    {A.busy && <p className="hint">Đang xác thực...</p>}
    <Notice kind="error">{A.err}</Notice><Notice kind="ok">{A.ok}</Notice>
    <Link to="/dang-nhap">Đến trang đăng nhập</Link></>)
}

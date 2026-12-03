import { NavLink, useNavigate } from 'react-router-dom'
import { useAuth } from '../auth.jsx'
import { MENU, ROLE } from '../labels.js'
import Icon from './Icon.jsx'
import Logo from './Logo.jsx'
import { ChanTrang, BongBongLienHe } from './LienHe.jsx'
// Biểu tượng theo đường dẫn menu (chỉ trình bày; menu và quyền vẫn lấy từ labels.js)
const ICON = {
  '/kiem-tra': 'check', '/dang-nhap': 'login', '/dang-ky': 'user', '/lich-su': 'history', '/dong-gop': 'send',
  '/kiem-duyet': 'gavel', '/luat-mau': 'rules', '/tai-khoan': 'users', '/nguon': 'source', '/hoc-lien-tuc': 'brain', '/thong-ke': 'chart', '/ten-mien': 'globe', '/khoa-api': 'key',
}
export default function Layout({ children }) {
  const { role, email, signOut, signOutAll } = useAuth(); const nav = useNavigate()
  return (
    <div className="app">
      <header className="top no-print">
        <div className="brand"><span className="logo"><Logo size={36} /></span><strong>Hệ thống kiểm tra nội dung</strong></div>
        {role !== 'ANON' && (
          <span className="who">
            <span className="avatar"><Icon name="user" size={16} /></span>
            <span>{email} <span className="role">{ROLE[role]}</span></span>
            <a href="#" className="out" onClick={(e) => { e.preventDefault(); signOut(); nav('/kiem-tra') }}><Icon name="logout" size={16} /> Đăng xuất</a>
            <a href="#" className="out" title="Thu hồi mọi phiên đăng nhập trên các thiết bị khác" onClick={async (e) => { e.preventDefault(); if (window.confirm('Đăng xuất khỏi tất cả thiết bị?')) { await signOutAll(); nav('/kiem-tra') } }}>Đăng xuất mọi thiết bị</a>
          </span>
        )}
      </header>
      <div className="body">
        <nav className="side no-print">{MENU[role].map(([to, label]) => (
          <NavLink key={to} to={to} className={({ isActive }) => isActive ? 'active' : ''}><Icon name={ICON[to]} />{label}</NavLink>
        ))}</nav>
        <main className="main">{children}</main>
      </div>
      <ChanTrang />
      <BongBongLienHe />
    </div>
  )
}

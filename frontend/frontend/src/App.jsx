import { Routes, Route, Navigate } from 'react-router-dom'
import Layout from './components/Layout.jsx'
import { useAuth } from './auth.jsx'
import Login from './pages/Login.jsx'
import Check from './pages/Check.jsx'
import History from './pages/History.jsx'
import Contribute from './pages/Contribute.jsx'
import Moderation from './pages/Moderation.jsx'
import Rules from './pages/Rules.jsx'
import Accounts from './pages/Accounts.jsx'
import Sources from './pages/Sources.jsx'
import Learning from './pages/Learning.jsx'
import Stats from './pages/Stats.jsx'
import Domains from './pages/Domains.jsx'
import ApiKeys from './pages/ApiKeys.jsx'
import Share from './pages/Share.jsx'
import { ForgotPassword, ResetPassword, VerifyEmail } from './pages/Recover.jsx'

// Chỉ là lớp hỗ trợ giao diện; Backend vẫn kiểm tra quyền trên từng yêu cầu (Bảng 3.4.2.2)
function Guard({ roles, children }) {
  const { role } = useAuth()
  if (role === 'ANON') return <Navigate to="/dang-nhap" replace />
  if (roles && !roles.includes(role)) return <Navigate to="/kiem-tra" replace />
  return children
}
const ALL = ['USER', 'MODERATOR', 'ADMIN']
export default function App() {
  return (
    <Layout>
      <Routes>
        <Route path="/" element={<Navigate to="/kiem-tra" replace />} />
        <Route path="/dang-nhap" element={<Login />} />
        <Route path="/dang-ky" element={<Login />} />
        <Route path="/kiem-tra" element={<Check />} />
        <Route path="/ket-qua/:id" element={<Guard roles={ALL}><Check /></Guard>} />
        <Route path="/lich-su" element={<Guard roles={ALL}><History /></Guard>} />
        <Route path="/dong-gop" element={<Guard roles={ALL}><Contribute /></Guard>} />
        <Route path="/kiem-duyet" element={<Guard roles={['MODERATOR']}><Moderation /></Guard>} />
        <Route path="/luat-mau" element={<Guard roles={['MODERATOR']}><Rules /></Guard>} />
        <Route path="/tai-khoan" element={<Guard roles={['ADMIN']}><Accounts /></Guard>} />
        <Route path="/nguon" element={<Guard roles={['ADMIN']}><Sources /></Guard>} />
        <Route path="/hoc-lien-tuc" element={<Guard roles={['ADMIN']}><Learning /></Guard>} />
        <Route path="/chia-se/:token" element={<Share />} />
        <Route path="/quen-mat-khau" element={<ForgotPassword />} />
        <Route path="/dat-lai-mat-khau" element={<ResetPassword />} />
        <Route path="/xac-thuc-email" element={<VerifyEmail />} />
        <Route path="/thong-ke" element={<Guard roles={['MODERATOR', 'ADMIN']}><Stats /></Guard>} />
        <Route path="/ten-mien" element={<Guard roles={['ADMIN']}><Domains /></Guard>} />
        <Route path="/khoa-api" element={<Guard roles={['ADMIN']}><ApiKeys /></Guard>} />
        <Route path="*" element={<Navigate to="/kiem-tra" replace />} />
      </Routes>
    </Layout>
  )
}

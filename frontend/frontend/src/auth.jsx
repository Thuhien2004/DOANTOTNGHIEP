import { createContext, useContext, useEffect, useState } from 'react'
import { api, getAuth, setAuth } from './api.js'
const Ctx = createContext(null)
const REFRESH_MS = 20 * 60 * 1000 // token mặc định sống 60 phút nên làm mới mỗi 20 phút
export const useAuth = () => useContext(Ctx)
export function AuthProvider({ children }) {
  const [auth, set] = useState(getAuth())
  // Gia hạn phiên định kỳ khi đang đăng nhập; token bị thu hồi thì api.js tự đăng xuất (401)
  useEffect(() => {
    if (!auth?.token) return undefined
    const t = setInterval(async () => { try { const r = await api.refresh(); const a = { ...getAuth(), token: r.token }; setAuth(a); set(a) } catch { /* 401 đã được api.js xử lý */ } }, REFRESH_MS)
    return () => clearInterval(t)
  }, [auth?.token])
  const value = {
    auth, role: auth?.role || 'ANON', email: auth?.email,
    signIn: (a) => { setAuth(a); set(a) },
    signOut: () => { setAuth(null); set(null) },
    signOutAll: async () => { try { await api.logoutAll() } finally { setAuth(null); set(null) } },
  }
  return <Ctx.Provider value={value}>{children}</Ctx.Provider>
}

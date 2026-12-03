// Lớp gọi API (mục 3.11). Frontend chỉ gọi Backend, không gọi trực tiếp Dịch vụ AI.
import * as mock from './mock.js'
const USE_MOCK = import.meta.env.VITE_USE_MOCK === 'true'
const KEY = 'auth'
export const getAuth = () => { try { return JSON.parse(localStorage.getItem(KEY)) } catch { return null } }
export const setAuth = (a) => { try { a ? localStorage.setItem(KEY, JSON.stringify(a)) : localStorage.removeItem(KEY) } catch {} }

export class ApiError extends Error { constructor(status, message) { super(message); this.status = status } }

async function http(method, path, body) {
  if (USE_MOCK) return mock.handle(method, path, body, getAuth())
  const headers = { 'Content-Type': 'application/json' }
  const a = getAuth(); if (a?.token) headers.Authorization = `Bearer ${a.token}`
  let res
  try { res = await fetch('/api' + path, { method, headers, body: body ? JSON.stringify(body) : undefined }) }
  catch { throw new ApiError(0, 'Không kết nối được máy chủ. Vui lòng thử lại.') }
  const data = res.status === 204 ? null : await res.json().catch(() => null)
  if (res.status === 401 && a) { setAuth(null); window.location.assign('/dang-nhap') }
  if (!res.ok) { // FastAPI trả `detail`: chuỗi, hoặc danh sách ở lỗi 422
    const d = data?.detail ?? data?.message
    throw new ApiError(res.status, (typeof d === 'string' ? d : Array.isArray(d) ? d.map((x) => x.msg).join('; ') : '') || 'Có lỗi xảy ra.')
  }
  return data
}
const qs = (o = {}) => { const s = new URLSearchParams(Object.entries(o).filter(([, v]) => v)).toString(); return s ? '?' + s : '' }
export const api = {
  register: (b) => http('POST', '/auth/register', b),
  login: (b) => http('POST', '/auth/login', b),
  analyze: (text) => http('POST', '/analyze/text', { text }),
  extractUrl: (url) => http('POST', '/analyze/url', { url }),
  extractImage: (image_base64) => http('POST', '/analyze/image', { image_base64 }),
  extractFile: (file_base64) => http('POST', '/analyze/file', { file_base64 }),
  forgotPassword: (email) => http('POST', '/auth/forgot-password', { email }),
  resetPassword: (token, password) => http('POST', '/auth/reset-password', { token, password }),
  verifyEmail: (token) => http('POST', '/auth/verify-email', { token }),
  resendVerification: (email) => http('POST', '/auth/resend-verification', { email }),
  refresh: () => http('POST', '/auth/refresh'),
  logoutAll: () => http('POST', '/auth/logout-all'),
  share: (id, hide_text) => http('POST', `/result/${id}/share`, { hide_text }),
  shareGet: (token) => http('GET', `/share/${token}`),
  shareRevoke: (token) => http('DELETE', `/share/${token}`),
  statsOverview: (days = 30) => http('GET', `/stats/overview?days=${days}`),
  statsDrift: () => http('GET', '/stats/drift'),
  domains: () => http('GET', '/admin/domains'),
  domainCreate: (b) => http('POST', '/admin/domains', b),
  domainUpdate: (id, b) => http('PATCH', `/admin/domains/${id}`, b),
  domainDelete: (id) => http('DELETE', `/admin/domains/${id}`),
  apiKeys: () => http('GET', '/admin/api-keys'),
  apiKeyCreate: (b) => http('POST', '/admin/api-keys', b),
  apiKeyRevoke: (id) => http('DELETE', `/admin/api-keys/${id}`),
  history: (p = {}) => http('GET', '/history' + qs(p)),
  result: (id) => http('GET', `/result/${id}`),
  contribute: (b) => http('POST', '/contributions', b),
  myContributions: (p = {}) => http('GET', '/contributions/mine' + qs(p)),
  modList: (p) => http('GET', '/moderation/contributions' + qs(p)),
  modGet: (id) => http('GET', `/moderation/contributions/${id}`),
  modDecide: (id, b) => http('POST', `/moderation/contributions/${id}/decision`, b),
  rules: (p) => http('GET', '/rules' + qs(p)),
  ruleCheck: (b) => http('POST', '/rules/check', b),
  ruleCreate: (b) => http('POST', '/rules', b),
  ruleUpdate: (id, b) => http('PUT', `/rules/${id}`, b),
  ruleStatus: (id, status) => http('PATCH', `/rules/${id}/status`, { status }),
  ruleHistory: (id) => http('GET', `/rules/${id}/history`),
  users: () => http('GET', '/admin/users'),
  userCreate: (b) => http('POST', '/admin/users', b),
  userUpdate: (id, b) => http('PATCH', `/admin/users/${id}`, b),
  sources: () => http('GET', '/admin/sources'),
  sourceCreate: (b) => http('POST', '/admin/sources', b),
  sourceUpdate: (id, b) => http('PUT', `/admin/sources/${id}`, b),
  publicKho: () => http('GET', '/public/kho'),
  corpusSources: () => http('GET', '/admin/corpus-sources'),
  secondOpinion: () => http('GET', '/admin/y-kien-phu'),
  setSecondOpinion: (enabled) => http('PUT', '/admin/y-kien-phu', { enabled }),
  dataset: () => http('GET', '/admin/dataset'),
  train: () => http('POST', '/admin/model/train'),
  versions: () => http('GET', '/admin/model/versions'),
  deploy: (model_version_id) => http('POST', '/admin/model/deploy', { model_version_id }),
  rollback: () => http('POST', '/admin/model/rollback'),
}

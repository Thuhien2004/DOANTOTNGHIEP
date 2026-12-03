import { useState } from 'react'
import { RISK } from '../labels.js'
export const Badge = ({ map, value }) => { const [t, k] = map[value] || [value, 'gray']; return <span className={`badge ${k}`}>{t}</span> }
export const Tag = ({ children }) => <span className="badge gray">{children}</span>
export const Notice = ({ kind = 'info', children }) => children ? <div className={`notice ${kind}`} role={kind === 'error' ? 'alert' : 'status'}>{children}</div> : null
// Một dòng bằng chứng đối chiếu; địa chỉ http(s) được đặt thành liên kết để mở bài gốc
export const Evidence = ({ e }) => <>{/^https?:\/\//i.test(e.source) ? <a href={e.source} target="_blank" rel="noreferrer">{e.source}</a> : e.source}: {e.snippet}</>
// Dòng thông báo về nguồn chính thức của trường (backend tính ở school_notice): FOUND = có bài của trường, NOT_FOUND = chưa tìm thấy
export const SchoolNotice = ({ n }) => n ? (
  <Notice kind={n.status === 'FOUND' ? 'info' : 'warn'}>
    <b>{n.status === 'FOUND' ? 'Nguồn chính thức: ' : n.status === 'PARTIAL' ? 'Chỉ khớp một phần: ' : 'Lưu ý với tin về trường: '}</b>
    {n.message} <a href={n.site} target="_blank" rel="noreferrer">Mở tnut.edu.vn</a>
  </Notice>) : null
export const Card = ({ title, children, className = '' }) => <section className={`card ${className}`}><h3>{title}</h3><div className="cb">{children}</div></section>
// Phân tích từng câu của văn bản nhiều câu (tin nửa thật nửa giả): câu nào nghi vấn, khớp nguồn hay chưa có nguồn đối chiếu
const CLAIM = { SUSPECT: ['Nghi vấn', 'high'], CONTRADICTED: ['Mâu thuẫn với nguồn', 'high'], SUPPORTED: ['Khớp nguồn', 'low'], UNVERIFIED: ['Chưa có nguồn đối chiếu', 'gray'] }
export const Claims = ({ claims }) => claims?.length > 1 ? (
  <Card title="Phân tích từng câu">
    <p className="hint">Hệ thống chấm và đối chiếu riêng từng câu để câu bịa không bị các câu thật xung quanh che đi. Kết quả chỉ để tham khảo.</p>
    <ol className="claims">{claims.map((c, i) => (
      <li key={i}>
        <div><Badge map={CLAIM} value={c.status} />{(c.status === 'SUSPECT' || c.status === 'CONTRADICTED') && c.level && <> <span className="hint">mức {RISK[c.level]?.[0]}</span></>}</div>
        <p className="ct">{c.text ?? `Câu ${i + 1}`}</p>
        {c.evidence?.source && <p className="hint">Nguồn đối chiếu: <a href={c.evidence.source} target="_blank" rel="noreferrer">{c.evidence.source_name || c.evidence.source}</a></p>}
      </li>))}
    </ol>
  </Card>) : null
export const Field = ({ label, children }) => <label className="field"><span>{label}</span>{children}</label>
export const Btn = ({ primary, ...p }) => <button className={`btn ${primary ? 'primary' : ''}`} {...p} />
export const Select = ({ map, value, onChange, all }) => (
  <select value={value} onChange={(e) => onChange(e.target.value)}>
    {all && <option value="">{all}</option>}
    {Object.entries(map).map(([k, v]) => <option key={k} value={k}>{Array.isArray(v) ? v[0] : v}</option>)}
  </select>)
export const fmt = (s) => s ? new Date(s).toLocaleString('vi-VN') : ''
// Hook chạy một thao tác bất đồng bộ với trạng thái đang xử lý / lỗi / thành công (yêu cầu "khả năng phản hồi")
export function useAction() {
  const [busy, setBusy] = useState(false); const [err, setErr] = useState(''); const [ok, setOk] = useState('')
  const run = async (fn, okMsg = '') => {
    setBusy(true); setErr(''); setOk('')
    try { const r = await fn(); setOk(okMsg); return r } catch (e) { setErr(e.message); return undefined } finally { setBusy(false) }
  }
  return { busy, err, ok, run, setErr, setOk }
}
// Xác nhận trước thao tác thay đổi dữ liệu (Bảng 3.4.2.2)
export const confirmAction = (msg) => window.confirm(msg)

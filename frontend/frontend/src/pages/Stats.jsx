import { useEffect, useState } from 'react'
import { api } from '../api.js'
import { useAuth } from '../auth.jsx'
import { RISK, CONTENT, RESULT_STATUS, CONTRIB_STATUS, CONTRIB_TYPE } from '../labels.js'
import { Card, Notice, Select, useAction } from '../components/ui.jsx'

// Biểu đồ cột thuần CSS (không thêm thư viện); rows = [[nhãn, số]]
function Bars({ rows, empty = 'Chưa có dữ liệu.' }) {
  const max = Math.max(1, ...rows.map(([, n]) => n))
  if (!rows.length) return <p className="hint">{empty}</p>
  return <div className="bars">{rows.map(([k, n]) => (
    <div className="bar-row" key={k}><span className="bar-k">{k}</span>
      <span className="bar-track"><span className="bar-fill" style={{ width: `${(n / max) * 100}%` }} /></span><b>{n}</b></div>))}</div>
}
const lab = (map, k) => { const v = map[k]; return Array.isArray(v) ? v[0] : v || (k === 'CHUA_DANH_GIA' ? 'Chưa đánh giá' : k) }
const rows = (obj = {}, map = {}) => Object.entries(obj).map(([k, n]) => [lab(map, k), n])
const DRIFT = { STABLE: ['Ổn định', 'low'], WATCH: ['Cần theo dõi', 'mid'], DRIFT: ['Đã lệch', 'high'], INSUFFICIENT_DATA: ['Chưa đủ dữ liệu', 'gray'] }

function Drift() {
  const A = useAction(); const [d, setD] = useState(null)
  useEffect(() => { A.run(async () => setD(await api.statsDrift())) }, [])
  const [t, k] = DRIFT[d?.status] || ['', 'gray']
  return (
    <Card title="Theo dõi lệch dữ liệu (PSI)">
      <Notice kind="error">{A.err}</Notice>
      {d && <>
        <p><span className={`badge ${k}`}>{t}</span> {d.psi != null && <>PSI = <b>{d.psi}</b> </>}</p>
        <Notice kind={d.alert ? 'warn' : 'info'}>{d.message}</Notice>
        <p className="hint">So sánh phân bố điểm rủi ro của {d.recent_days} ngày gần nhất ({d.recent_n} lượt) với giai đoạn nền trước đó ({d.baseline_n} lượt). Ngưỡng 0,1 và 0,25 là ngưỡng thông dụng, chưa được hiệu chỉnh riêng cho hệ thống này.</p></>}
    </Card>)
}

export default function Stats() {
  const { role } = useAuth(); const A = useAction(); const [days, setDays] = useState('30'); const [s, setS] = useState(null)
  useEffect(() => { A.run(async () => setS(await api.statsOverview(Number(days)))) }, [days])
  const pct = (x) => x == null ? 'chưa có' : `${(x * 100).toFixed(1)}%`
  return (<>
    <h2>Thống kê vận hành</h2>
    <Select map={{ 7: '7 ngày', 30: '30 ngày', 90: '90 ngày', 365: '1 năm' }} value={days} onChange={setDays} />
    <Notice kind="error">{A.err}</Notice>
    {s && <>
      <div className="stats-grid">
        <div className="stat"><span>Lượt kiểm tra</span><b>{s.total_checks}</b></div>
        <div className="stat"><span>Đóng góp chờ duyệt</span><b>{s.pending_contributions}</b></div>
        <div className="stat"><span>Tỷ lệ báo kết quả sai</span><b>{pct(s.wrong_result_rate)}</b></div>
        <div className="stat"><span>Thời gian duyệt trung bình</span><b>{s.avg_review_minutes == null ? 'chưa có' : `${s.avg_review_minutes} phút`}</b></div>
        <div className="stat"><span>Mô hình đang chạy</span><b>{s.active_model || 'chưa có'}</b></div>
      </div>
      <div className="cols">
        <Card title="Lượt kiểm tra theo ngày"><Bars rows={s.checks_by_day.map((d) => [d.date, d.count])} /></Card>
        <Card title="Theo mức rủi ro"><Bars rows={rows(s.by_risk, RISK)} /></Card>
        <Card title="Theo loại nội dung"><Bars rows={rows(s.by_content_type, CONTENT)} /></Card>
        <Card title="Theo trạng thái kết quả"><Bars rows={rows(s.by_result_status, RESULT_STATUS)} /></Card>
        <Card title="Đóng góp theo trạng thái"><Bars rows={rows(s.contributions_by_status, CONTRIB_STATUS)} /></Card>
        <Card title="Đóng góp theo loại"><Bars rows={rows(s.contributions_by_type, CONTRIB_TYPE)} /></Card>
      </div></>}
    {role === 'ADMIN' && <Drift />}
  </>)
}

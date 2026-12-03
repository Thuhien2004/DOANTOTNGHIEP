import { useEffect, useState } from 'react'
import { useNavigate } from 'react-router-dom'
import { api } from '../api.js'
import { RISK, CONTENT, CONTRIB_TYPE, CONTRIB_STATUS } from '../labels.js'
import { Badge, Btn, Notice, fmt, useAction } from '../components/ui.jsx'
export default function History() {
  const nav = useNavigate(); const A = useAction()
  const [h, setH] = useState([]); const [c, setC] = useState([])
  useEffect(() => { A.run(async () => { setH((await api.history({ page: 1, size: 20 })).items || []); setC((await api.myContributions({ page: 1, size: 20 })).items || []) }) }, [])
  return (<>
    <h2>Lịch sử kiểm tra</h2><Notice kind="error">{A.err}</Notice>
    <h3>Các lần kiểm tra</h3>
    <table><thead><tr><th>Thời điểm</th><th>Trích đoạn văn bản</th><th>Mức rủi ro</th><th>Loại nội dung</th><th></th></tr></thead>
      <tbody>{h.map((r) => <tr key={r.history_id}><td>{fmt(r.created_at)}</td><td>{r.excerpt}</td>
        <td>{r.risk_level ? <Badge map={RISK} value={r.risk_level} /> : 'Chưa đánh giá'}</td><td>{CONTENT[r.content_type]}</td>
        <td><Btn onClick={() => nav(`/ket-qua/${r.history_id}`)}>Xem</Btn></td></tr>)}
        {!h.length && !A.busy && <tr><td colSpan="5" className="empty">Chưa có lần kiểm tra nào.</td></tr>}</tbody></table>
    <h3>Đóng góp của tôi</h3>
    <table><thead><tr><th>Thời điểm</th><th>Loại đóng góp</th><th>Nội dung</th><th>Trạng thái</th></tr></thead>
      <tbody>{c.map((r) => <tr key={r.contribution_id}><td>{fmt(r.created_at)}</td><td>{CONTRIB_TYPE[r.type]}</td><td>{r.summary}</td><td><Badge map={CONTRIB_STATUS} value={r.status} /></td></tr>)}
        {!c.length && !A.busy && <tr><td colSpan="4" className="empty">Chưa có đóng góp nào.</td></tr>}</tbody></table>
  </>)
}

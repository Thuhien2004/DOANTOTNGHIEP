import { useState } from 'react'
import { api } from '../api.js'
import { CONTENT, VIOLATION } from '../labels.js'
import { Card, Field, Btn, Notice, Select, useAction } from '../components/ui.jsx'
export default function Contribute() {
  const S = useAction(), R = useAction()
  const [s, setS] = useState({ content: '', label: 'NONE', reason: '' })
  const [r, setR] = useState({ violation: 'FAKE_NEWS', content: '', reason: '' })
  const sendSample = async (e) => { e.preventDefault()
    if (!s.content.trim()) return S.setErr('Vui lòng nhập văn bản mẫu.')
    const x = await S.run(() => api.contribute({ type: 'NEW_SAMPLE', content: s.content, suggested_label: s.label, reason: s.reason || null }), 'Đã gửi, đóng góp đang chờ duyệt.')
    if (x) setS({ content: '', label: 'NONE', reason: '' }) }
  const sendRule = async (e) => { e.preventDefault()
    if (!r.content.trim()) return R.setErr('Vui lòng nhập nội dung luật.')
    const x = await R.run(() => api.contribute({ type: 'RULE_PROPOSAL', content: r.content, suggested_label: r.violation, reason: r.reason || null }), 'Đã gửi, đề xuất đang chờ duyệt.')
    if (x) setR({ violation: 'FAKE_NEWS', content: '', reason: '' }) }
  return (<>
    <h2>Gửi đóng góp</h2>
    <div className="cols">
      <Card title="Gửi mẫu dữ liệu mới"><form onSubmit={sendSample}>
        <Field label="Văn bản mẫu"><textarea rows="5" value={s.content} onChange={(e) => setS({ ...s, content: e.target.value })} placeholder="Nhập văn bản..." /></Field>
        <Field label="Nhãn đúng"><Select map={CONTENT} value={s.label} onChange={(v) => setS({ ...s, label: v })} /></Field>
        <Field label="Lý do (tùy chọn)"><input value={s.reason} onChange={(e) => setS({ ...s, reason: e.target.value })} placeholder="Giải thích ngắn" /></Field>
        <Notice kind="error">{S.err}</Notice><Notice kind="ok">{S.ok}</Notice>
        <Btn primary disabled={S.busy}>{S.busy ? 'Đang xử lý...' : 'Gửi'}</Btn></form></Card>
      <Card title="Đề xuất luật mẫu"><form onSubmit={sendRule}>
        <Field label="Loại vi phạm"><Select map={VIOLATION} value={r.violation} onChange={(v) => setR({ ...r, violation: v })} /></Field>
        <Field label="Nội dung luật"><textarea rows="5" value={r.content} onChange={(e) => setR({ ...r, content: e.target.value })} placeholder="Cụm từ hoặc mẫu câu đề xuất" /></Field>
        <Field label="Lý do"><input value={r.reason} onChange={(e) => setR({ ...r, reason: e.target.value })} placeholder="Vì sao cần luật này" /></Field>
        <Notice kind="error">{R.err}</Notice><Notice kind="ok">{R.ok}</Notice>
        <Btn primary disabled={R.busy}>{R.busy ? 'Đang xử lý...' : 'Gửi'}</Btn></form></Card>
    </div>
    <p className="hint">Báo cáo kết quả sai được mở từ trang kết quả. Mọi đóng góp sau khi gửi có trạng thái “chờ duyệt”; kiểm duyệt viên chọn kiểu khớp và mức rủi ro tối thiểu khi chấp nhận đề xuất luật.</p></>)
}

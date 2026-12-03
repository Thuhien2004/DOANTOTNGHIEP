import { useEffect, useState } from 'react'
import { api } from '../api.js'
import { VIOLATION, MATCH, MIN_RISK, RULE_STATUS } from '../labels.js'
import { Badge, Card, Field, Btn, Notice, Select, fmt, confirmAction, useAction } from '../components/ui.jsx'
const EMPTY = { id: null, violation_type: 'FAKE_NEWS', match_type: 'PHRASE', min_risk: 'MEDIUM', content: '' }
export default function Rules() {
  const L = useAction(), F = useAction(), C = useAction()
  const [status, setStatus] = useState(''); const [rules, setRules] = useState([]); const [f, setF] = useState(EMPTY); const [chk, setChk] = useState(null); const [hist, setHist] = useState(null)
  const load = () => L.run(async () => setRules((await api.rules({ status })).items || []))
  useEffect(() => { load() }, [status])
  const check = async () => { const r = await C.run(() => api.ruleCheck({ violation_type: f.violation_type, match_type: f.match_type, content: f.content, rule_id: f.id })); if (r) setChk(r) }
  const save = async (e) => { e.preventDefault()
    if (!f.content.trim()) return F.setErr('Vui lòng nhập nội dung luật.')
    const body = { violation_type: f.violation_type, match_type: f.match_type, min_risk: f.min_risk, content: f.content }
    const r = await F.run(() => f.id ? api.ruleUpdate(f.id, body) : api.ruleCreate(body), 'Đã lưu luật.')
    if (r) { setF(EMPTY); setChk(null); load() } }
  const toggle = async (r) => { const to = r.status === 'ACTIVE' ? 'INACTIVE' : 'ACTIVE'
    if (!confirmAction(to === 'INACTIVE' ? 'Ngưng áp dụng luật này?' : 'Áp dụng lại luật này?')) return
    if (await L.run(() => api.ruleStatus(r.rule_id, to))) load() }
  const showHist = async (r) => { const h = await L.run(() => api.ruleHistory(r.rule_id)); if (h) setHist({ rule: r, items: h.items || [] }) }
  return (<>
    <h2>Quản lý luật mẫu</h2>
    <div className="row"><Field label="Trạng thái"><Select map={RULE_STATUS} value={status} onChange={setStatus} all="Tất cả" /></Field>
      <Btn primary onClick={() => { setF(EMPTY); setChk(null) }}>+ Thêm luật</Btn></div>
    <Notice kind="error">{L.err}</Notice>
    <table><thead><tr><th>Mã luật</th><th>Loại vi phạm</th><th>Kiểu khớp</th><th>Nội dung luật</th><th>Mức tối thiểu</th><th>Trạng thái</th><th>Thao tác</th></tr></thead>
      <tbody>{rules.map((r) => <tr key={r.rule_id}><td>{r.code}</td><td>{VIOLATION[r.violation_type]}</td><td>{MATCH[r.match_type]}</td><td>{r.content}</td>
        <td>{MIN_RISK[r.min_risk]}</td><td><Badge map={RULE_STATUS} value={r.status} /></td>
        <td className="acts"><Btn onClick={() => { setF({ id: r.rule_id, violation_type: r.violation_type, match_type: r.match_type, min_risk: r.min_risk, content: r.content }); setChk(null) }}>Sửa</Btn>
          <Btn onClick={() => toggle(r)}>{r.status === 'ACTIVE' ? 'Ngưng áp dụng' : 'Áp dụng lại'}</Btn><Btn onClick={() => showHist(r)}>Lịch sử</Btn></td></tr>)}
        {!rules.length && !L.busy && <tr><td colSpan="7" className="empty">Chưa có luật.</td></tr>}</tbody></table>
    {hist && <Card title={`Lịch sử thay đổi – ${hist.rule.code}`}><ul>{hist.items.map((h, i) => <li key={i}>{fmt(h.created_at)} – {h.action} – {h.actor}</li>)}</ul><Btn onClick={() => setHist(null)}>Đóng</Btn></Card>}
    <Card title={f.id ? 'Sửa luật' : 'Thêm luật'}><form onSubmit={save}>
      <div className="row"><Field label="Loại vi phạm"><Select map={VIOLATION} value={f.violation_type} onChange={(v) => setF({ ...f, violation_type: v })} /></Field>
        <Field label="Kiểu khớp"><Select map={MATCH} value={f.match_type} onChange={(v) => setF({ ...f, match_type: v })} /></Field>
        <Field label="Mức tối thiểu"><Select map={MIN_RISK} value={f.min_risk} onChange={(v) => setF({ ...f, min_risk: v })} /></Field></div>
      <Field label="Nội dung luật"><input value={f.content} onChange={(e) => setF({ ...f, content: e.target.value })} placeholder="Cụm từ hoặc mẫu câu (mẫu câu có thể có chỗ trống)" /></Field>
      <Notice kind="error">{F.err || C.err}</Notice><Notice kind="ok">{F.ok}</Notice>{chk && <Notice kind={chk.valid === false ? 'error' : 'info'}>{chk.message}</Notice>}
      <Btn type="button" onClick={check} disabled={C.busy}>{C.busy ? 'Đang xử lý...' : 'Kiểm tra thử luật'}</Btn> <Btn primary disabled={F.busy}>{F.busy ? 'Đang xử lý...' : 'Lưu'}</Btn>
      <p className="hint">Cảnh báo nếu luật trùng hoặc khớp quá nhiều văn bản.</p></form></Card></>)
}

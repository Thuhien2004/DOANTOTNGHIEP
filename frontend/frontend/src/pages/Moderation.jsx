import { useEffect, useState } from 'react'
import { api } from '../api.js'
import { CONTRIB_TYPE, CONTRIB_STATUS, MATCH, MIN_RISK, CONTENT, VIOLATION, RISK } from '../labels.js'
import { Badge, Card, Field, Btn, Notice, Select, fmt, confirmAction, useAction } from '../components/ui.jsx'
export default function Moderation() {
  const L = useAction(), D = useAction(), T = useAction()
  const [status, setStatus] = useState('PENDING'); const [type, setType] = useState('')
  const [list, setList] = useState([]); const [cur, setCur] = useState(null)
  const [match, setMatch] = useState('PHRASE'); const [minRisk, setMinRisk] = useState('MEDIUM'); const [why, setWhy] = useState(''); const [test, setTest] = useState('')
  const load = () => L.run(async () => setList((await api.modList({ status, type, page: 1, size: 50 })).items || []))
  useEffect(() => { load() }, [status, type])
  const open = async (id) => { setTest(''); setWhy(''); D.setErr(''); D.setOk(''); const r = await D.run(() => api.modGet(id)); if (r) setCur(r) }
  const isRule = cur?.type === 'RULE_PROPOSAL'
  const decide = async (decision) => {
    if (decision === 'REJECT' && !why.trim()) return D.setErr('Vui lòng nhập lý do từ chối.')
    if (!confirmAction(decision === 'ACCEPT' ? 'Chấp nhận đóng góp này?' : 'Từ chối đóng góp này?')) return
    const body = decision === 'ACCEPT' ? { decision, ...(isRule ? { match_type: match, min_risk: minRisk } : {}) } : { decision, reject_reason: why }
    const r = await D.run(() => api.modDecide(cur.contribution_id, body), decision === 'ACCEPT' ? 'Đã chấp nhận.' : 'Đã từ chối.')
    if (r) { setCur(null); load() }
  }
  const tryRule = async () => { const r = await T.run(() => api.ruleCheck({ violation_type: cur.suggested_label, match_type: match, content: cur.content })); if (r) setTest(r) }
  return (<>
    <h2>Kiểm duyệt đóng góp</h2>
    <div className="row"><Field label="Trạng thái"><Select map={CONTRIB_STATUS} value={status} onChange={setStatus} /></Field>
      <Field label="Loại"><Select map={CONTRIB_TYPE} value={type} onChange={setType} all="Tất cả loại" /></Field></div>
    <Notice kind="error">{L.err}</Notice>
    <div className="cols wide-r">
      <table><thead><tr><th>Mã</th><th>Loại đóng góp</th><th>Thời điểm</th></tr></thead>
        <tbody>{list.map((r) => <tr key={r.contribution_id} className={'click ' + (cur?.contribution_id === r.contribution_id ? 'sel' : '')} onClick={() => open(r.contribution_id)}>
          <td>#{r.contribution_id}</td><td>{CONTRIB_TYPE[r.type]}</td><td>{fmt(r.created_at)}</td></tr>)}
          {!list.length && !L.busy && <tr><td colSpan="3" className="empty">Không có đóng góp.</td></tr>}</tbody></table>
      {cur ? <Card title={`Chi tiết đóng góp #${cur.contribution_id}`}>
        <p><b>Loại:</b> {CONTRIB_TYPE[cur.type]}</p>
        {isRule && <p><b>Loại vi phạm:</b> {VIOLATION[cur.suggested_label]}</p>}
        {cur.type === 'NEW_SAMPLE' && <p><b>Nhãn đề xuất:</b> {CONTENT[cur.suggested_label]}</p>}
        <p><b>Nội dung:</b></p><p className="pre box">{cur.content}</p>
        <p><b>Lý do của người gửi:</b> {cur.reason || '(không có)'}</p>
        {cur.type === 'WRONG_RESULT' && cur.original_result && <p><b>Kết quả gốc bị báo sai:</b> {cur.original_result.risk_level ? <Badge map={RISK} value={cur.original_result.risk_level} /> : 'Chưa đánh giá'} – {CONTENT[cur.original_result.content_type]}; nhãn đề xuất: {CONTENT[cur.suggested_label]}</p>}
        {cur.status === 'PENDING' ? <>
          {isRule && <div className="row"><Field label="Kiểu khớp"><Select map={MATCH} value={match} onChange={setMatch} /></Field>
            <Field label="Mức rủi ro tối thiểu"><Select map={MIN_RISK} value={minRisk} onChange={setMinRisk} /></Field></div>}
          {isRule && <p><Btn onClick={tryRule} disabled={T.busy}>{T.busy ? 'Đang xử lý...' : 'Kiểm tra thử luật'}</Btn> <Notice kind="error">{T.err}</Notice>
            {test && <span className="hint">{test.message}</span>}</p>}
          <Field label="Lý do từ chối (khi từ chối)"><input value={why} onChange={(e) => setWhy(e.target.value)} placeholder="Nhập lý do" /></Field>
          <Notice kind="error">{D.err}</Notice><Notice kind="ok">{D.ok}</Notice>
          <Btn primary disabled={D.busy} onClick={() => decide('ACCEPT')}>Chấp nhận</Btn> <Btn disabled={D.busy} onClick={() => decide('REJECT')}>Từ chối</Btn></>
          : <p><Badge map={CONTRIB_STATUS} value={cur.status} />{cur.reject_reason && ` – ${cur.reject_reason}`}</p>}
      </Card> : <p className="hint">Chọn một đóng góp ở danh sách để xem chi tiết.</p>}
    </div></>)
}

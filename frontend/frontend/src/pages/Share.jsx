import { useEffect, useState } from 'react'
import { useParams } from 'react-router-dom'
import { api } from '../api.js'
import { RISK, CONTENT } from '../labels.js'
import { Badge, Card, Btn, Claims, Evidence, Notice, SchoolNotice, fmt, useAction } from '../components/ui.jsx'

// Trang công khai (không cần đăng nhập) xem kết quả được chia sẻ; mặc định không có văn bản gốc.
export default function Share() {
  const { token } = useParams(); const A = useAction(); const [r, setR] = useState(null)
  useEffect(() => { A.run(async () => setR(await api.shareGet(token))) }, [token])
  if (!r) return <><h2>Kết quả được chia sẻ</h2><Notice kind="error">{A.err}</Notice>{A.busy && <p className="hint">Đang tải...</p>}</>
  const unassessed = r.result_status === 'UNASSESSED' || !r.risk_level
  return (<>
    <h2>Kết quả kiểm tra được chia sẻ</h2>
    <p className="hint">Kiểm tra lúc {fmt(r.created_at)}. Đây là kết quả tham khảo của hệ thống, không phải kết luận cuối cùng.</p>
    <div className="row">
      {!unassessed && <span><b>Mức rủi ro:</b> <Badge map={RISK} value={r.risk_level} /></span>}
      <span><b>Loại nội dung:</b> <span className="badge gray">{CONTENT[r.content_type]}</span></span>
    </div>
    {r.result_status !== 'COMPLETE' && <Notice kind="warn">Kết quả chưa đầy đủ{r.incomplete_reason ? `: ${r.incomplete_reason}.` : '.'} Không nên hiểu đây là kết luận nội dung an toàn.</Notice>}
    <SchoolNotice n={r.school_notice} />
    {r.text_hidden ? <Notice kind="info">Người chia sẻ đã ẩn văn bản gốc.</Notice> : <Card title="Văn bản đã kiểm tra"><p className="pre">{r.text}</p></Card>}
    <Card title="Giải thích">
      {r.explanation && <p>{r.explanation}</p>}
      <p><b>Luật mẫu khớp:</b> {r.matched_rules?.length ? r.matched_rules.map((m) => m.code).join(', ') : 'không có'}</p>
      {r.evidence?.length > 0 && <ul>{r.evidence.map((e, i) => <li key={i}><Evidence e={e} /></li>)}</ul>}
    </Card>
    <Claims claims={r.claims} />
    <Card title="Tư vấn">{r.advice?.length ? <ul>{r.advice.map((a, i) => <li key={i}>{a}</li>)}</ul> : <p>Chưa có khuyến nghị.</p>}</Card>
    <div className="row no-print"><Btn onClick={() => window.print()}>In / Lưu PDF</Btn></div>
  </>)
}

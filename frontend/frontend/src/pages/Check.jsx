import { useEffect, useState } from 'react'
import { useParams } from 'react-router-dom'
import { api } from '../api.js'
import { useAuth } from '../auth.jsx'
import { RISK, CONTENT as CT } from '../labels.js'
import VideoGuide from '../components/VideoGuide.jsx'
import Mascot from '../components/Mascot.jsx'
import { ClaimsView, EvidenceCard, RiskBanner, Scanning } from '../components/KetQua.jsx'
import { Card, Btn, Field, Notice, SchoolNotice, Select, useAction } from '../components/ui.jsx'

const MAX = 20000 // giới hạn tổng; bài dài hơn 4.000 ký tự được Backend chia đoạn để phân tích

function Highlighted({ text, spans = [] }) {
  const parts = []; let pos = 0
  ;[...spans].sort((a, b) => a.start - b.start).forEach((s, i) => {
    if (s.start < pos) return
    parts.push(text.slice(pos, s.start)); parts.push(<mark key={i}>{text.slice(s.start, s.end)}</mark>); pos = s.end
  })
  parts.push(text.slice(pos)); return <p className="pre">{parts}</p>
}

function ReportWrong({ historyId }) {
  const A = useAction(); const [open, setOpen] = useState(false)
  const [label, setLabel] = useState('NONE'); const [reason, setReason] = useState('')
  if (!open) return <Btn onClick={() => setOpen(true)}>Báo cáo kết quả sai</Btn>
  return (
    <Card title="Báo cáo kết quả sai">
      <Field label="Nhãn đúng theo bạn"><Select map={CT} value={label} onChange={setLabel} /></Field>
      <Field label="Lý do (tùy chọn)"><input value={reason} onChange={(e) => setReason(e.target.value)} placeholder="Giải thích ngắn" /></Field>
      <Notice kind="error">{A.err}</Notice><Notice kind="ok">{A.ok}</Notice>
      <Btn primary disabled={A.busy || !!A.ok} onClick={() => A.run(() => api.contribute({ type: 'WRONG_RESULT', history_id: historyId, suggested_label: label, reason: reason || null }), 'Đã gửi, đóng góp đang chờ duyệt.')}>{A.busy ? 'Đang xử lý...' : 'Gửi'}</Btn>{' '}
      <Btn onClick={() => setOpen(false)}>Đóng</Btn>
    </Card>)
}

function ShareBox({ historyId }) {
  const A = useAction(), D = useAction(); const [hide, setHide] = useState(true); const [s, setS] = useState(null)
  const link = s ? `${window.location.origin}${s.url_path}` : ''
  return (
    <Card title="Chia sẻ kết quả" className="no-print">
      {!s ? <>
        <label className="chk"><input type="checkbox" checked={hide} onChange={(e) => setHide(e.target.checked)} /> Ẩn văn bản gốc (khuyến nghị: người xem chỉ thấy mức rủi ro, giải thích và bằng chứng)</label>
        <Notice kind="error">{A.err}</Notice>
        <Btn primary disabled={A.busy} onClick={async () => { const r = await A.run(() => api.share(historyId, hide)); if (r) setS(r) }}>{A.busy ? 'Đang tạo...' : 'Tạo liên kết chia sẻ'}</Btn></> : <>
        <p>Bất kỳ ai có liên kết đều xem được kết quả (không cần đăng nhập):</p>
        <p className="shared-link"><code>{link}</code></p>
        <Notice kind="error">{D.err}</Notice>
        <Btn onClick={() => navigator.clipboard?.writeText(link)}>Sao chép liên kết</Btn>{' '}
        <Btn onClick={async () => { if (await D.run(async () => { await api.shareRevoke(s.token); return true })) setS(null) }}>Thu hồi liên kết</Btn></>}
    </Card>)
}

export default function Check() {
  const { id } = useParams(); const { role } = useAuth(); const logged = role !== 'ANON'
  const [text, setText] = useState(''); const [res, setRes] = useState(null); const A = useAction()
  useEffect(() => { if (id) A.run(async () => { const r = await api.result(id); setRes(r); setText(r.text) }) }, [id])
  const [link, setLink] = useState(''); const U = useAction(); const [rep, setRep] = useState(null)
  const I = useAction(); const [tab, setTab] = useState('text'); const [kho, setKho] = useState(null)
  useEffect(() => { api.publicKho().then(setKho).catch(() => {}) }, [])
  const onFile = (e) => {
    const f = e.target.files?.[0]; e.target.value = ''
    if (!f) return
    const ten = f.name.toLowerCase()
    const anh = f.type.startsWith('image/'), tep = f.type === 'application/pdf' || ten.endsWith('.pdf') || ten.endsWith('.docx')
    if (!anh && !tep) return I.setErr('Chỉ nhận ảnh, tệp PDF hoặc tệp Word (.docx). Tệp .doc đời cũ hãy lưu lại thành .docx.')
    if (anh && f.size > 5_000_000) return I.setErr('Ảnh quá lớn (tối đa 5 MB).')
    if (!anh && f.size > 10_000_000) return I.setErr('Tệp quá lớn (tối đa 10 MB).')
    const rd = new FileReader()
    rd.onload = async () => {
      const r = await I.run(() => anh ? api.extractImage(rd.result) : api.extractFile(rd.result))
      if (!r) return
      setText(r.text); setRep(null); setTab('text')
      if (anh) return I.setOk('Đã nhận dạng chữ trong ảnh. Hãy kiểm tra lại nội dung (OCR có thể sai) rồi bấm Kiểm tra.')
      I.setOk(['Đã lấy chữ từ tệp.',
        r.pages_total > r.pages_read && `Chỉ đọc ${r.pages_read}/${r.pages_total} trang đầu.`,
        r.used_ocr && 'Có trang phải nhận dạng chữ (OCR) nên có thể sai.',
        r.truncated && `Nội dung được cắt còn ${MAX} ký tự.`,
        'Hãy kiểm tra lại nội dung rồi bấm Kiểm tra.'].filter(Boolean).join(' '))
    }
    rd.readAsDataURL(f)
  }
  const fetchUrl = async () => {
    if (!/^https?:\/\//i.test(link.trim())) return U.setErr('Vui lòng nhập đường dẫn bắt đầu bằng http:// hoặc https://')
    const r = await U.run(() => api.extractUrl(link.trim()))
    if (r) {
      setText(r.text); setRep(r.reputation); setTab('text')
      U.setOk(r.note ? `${r.note}${r.truncated ? ` Nội dung được cắt còn ${MAX} ký tự.` : ''}`
        : r.partial ? 'Chỉ lấy được phần mô tả của trang (có thể chưa đầy đủ, thường gặp với bài mạng xã hội). Hãy đối chiếu với bài gốc và bổ sung nếu cần.'
        : r.truncated ? `Đã lấy bài viết, nội dung được cắt còn ${MAX} ký tự.` : 'Đã lấy bài viết. Bạn có thể chỉnh sửa trước khi kiểm tra.')
    }
  }
  const submit = async (e) => {
    e.preventDefault()
    if (!text.trim()) return A.setErr('Vui lòng nhập văn bản cần kiểm tra.')
    if (text.length > MAX) return A.setErr(`Văn bản vượt quá ${MAX} ký tự.`)
    const r = await A.run(() => api.analyze(text)); if (r) setRes({ ...r, text: r.text ?? text })
  }
  if (A.busy && !res) return <Scanning />
  if (res) return <Result res={res} logged={logged} onAgain={() => { setRes(null); setText(''); setTab('text') }} />
  const TABS = [['text', 'Văn bản'], ['link', 'Đường dẫn'], ['file', 'Ảnh hoặc tệp']]
  return (<>
    <section className="hero">
      <div className="hero-txt">
        <h1>Dừng <span className="hl">3 giây</span> trước khi chia sẻ.</h1>
        <p className="lead">Dán tin, đường dẫn hoặc ảnh chụp. Hệ thống chỉ ra câu nào đáng ngờ và đối chiếu với nguồn chính thống.</p>
        <button type="button" className="vg-teaser" onClick={() => document.getElementById('goc-video')?.scrollIntoView({ behavior: 'smooth', block: 'start' })}><span aria-hidden="true">▶</span> Lần đầu dùng? Xem video hướng dẫn 1 phút</button>
      </div>
      <div className="hero-mascot" aria-hidden="true"><Mascot size={120} mood="ok" /></div>
    </section>
    <div className="tabs" role="tablist" aria-label="Cách nhập nội dung">
      {TABS.map(([k, ten]) => <button key={k} type="button" role="tab" aria-selected={tab === k} className={`tab${tab === k ? ' on' : ''}`} onClick={() => setTab(k)}>{ten}</button>)}
    </div>
    <div className="panel">
      {tab === 'link' && <>
        <div className="row grow">
          <input type="url" aria-label="Đường dẫn bài viết" value={link} onChange={(e) => setLink(e.target.value)} onKeyDown={(e) => { if (e.key === 'Enter') { e.preventDefault(); fetchUrl() } }} placeholder="https://..." style={{ flex: 1 }} />
          <Btn primary type="button" disabled={U.busy} onClick={fetchUrl}>{U.busy ? 'Đang lấy...' : 'Lấy bài viết'}</Btn>
        </div>
        <ul className="chips" aria-label="Nền tảng hỗ trợ">{['Trang báo', 'YouTube', 'TikTok', 'X', 'Threads', 'Instagram', 'Zalo'].map((n) => <li key={n}>{n}</li>)}</ul>
      </>}
      {tab === 'file' && <>
        <label className={`drop${I.busy ? ' busy' : ''}`}>
          <input type="file" accept="image/*,.pdf,.docx,application/pdf,application/vnd.openxmlformats-officedocument.wordprocessingml.document" disabled={I.busy} onChange={onFile} />
          <span className="drop-t">{I.busy ? 'Đang đọc tệp, bản quét nhiều trang có thể mất vài chục giây...' : 'Chọn ảnh chụp màn hình, PDF hoặc Word (.docx)'}</span>
        </label>
      </>}
      {tab === 'text' && (
        <form onSubmit={submit}>
          <textarea rows="9" aria-label="Văn bản cần kiểm tra" value={text} onChange={(e) => setText(e.target.value)} placeholder="Dán nội dung cần kiểm tra vào đây..." />
          <div className="counter">{text.length} / {MAX} ký tự</div>
          <Notice kind="error">{A.err}</Notice>
          <Btn primary disabled={A.busy}>Kiểm tra</Btn>
        </form>)}
    </div>
    <Notice kind="error">{U.err}</Notice><Notice kind="ok">{U.ok}</Notice>
    {rep?.rating === 'WARNED' && <Notice kind="warn">Tên miền <b>{rep.domain}</b> nằm trong danh sách cần cảnh báo{rep.note ? `: ${rep.note}` : '.'}</Notice>}
    {rep?.rating === 'TRUSTED' && <Notice kind="info">Tên miền <b>{rep.domain}</b> nằm trong danh sách nguồn đáng tin cậy{rep.note ? ` (${rep.note})` : ''}. Điều này không đảm bảo từng bài viết đều đúng.</Notice>}
    <Notice kind="error">{I.err}</Notice><Notice kind="ok">{I.ok}</Notice>
    {kho?.articles > 0 && <p className="strip"><b>{kho.articles.toLocaleString('vi-VN')}</b> bài từ báo chính thống, cổng cơ quan và các trường đại học trong kho đối chiếu</p>}
    <VideoGuide /></>)
}

function Result({ res, logged, onAgain }) {
  const unassessed = res.result_status === 'UNASSESSED' || !res.risk_level
  const coClaims = res.claims?.length > 1 && res.claims.every((c) => typeof c.start === 'number')
  return (<>
    <RiskBanner res={res} unassessed={unassessed} />
    {res.result_status === 'INCOMPLETE' && <Notice kind="warn">Kết quả chưa đầy đủ{res.incomplete_reason ? `: ${res.incomplete_reason}.` : '. Một số phần chưa đánh giá được.'} Không nên hiểu đây là kết luận nội dung an toàn.</Notice>}
    {unassessed && <Notice kind="warn">Chưa thể đánh giá văn bản này{res.incomplete_reason ? `: ${res.incomplete_reason}.` : '.'} Thiếu dữ liệu không đồng nghĩa với nội dung an toàn.</Notice>}
    {!logged && <Notice kind="info">Bạn chưa đăng nhập nên kết quả này không được lưu.</Notice>}
    {res.original_text && <Notice kind="info">Văn bản bạn nhập không có dấu nên hệ thống đã tự khôi phục dấu để phân tích (có thể chưa chính xác tuyệt đối). Vị trí tô đậm áp dụng cho văn bản đã khôi phục bên dưới.</Notice>}
    {res.similar_checks && <Notice kind="warn">Nội dung này giống {res.similar_checks.count} lượt kiểm tra trước đó{res.similar_checks.most_common_risk ? <>, phần lớn được đánh giá rủi ro <b>{RISK[res.similar_checks.most_common_risk]?.[0] || 'chưa đánh giá'}</b></> : ''}. Tin này có thể đang được lan truyền lại.</Notice>}
    <SchoolNotice n={res.school_notice} />
    {coClaims
      ? <ClaimsView text={res.text} claims={res.claims} spans={res.spans} />
      : <Card title="Văn bản đã kiểm tra"><Highlighted text={res.text} spans={res.spans} /></Card>}
    {(res.explanation || res.matched_rules?.length > 0 || !coClaims) && <Card title="Giải thích">
      {res.explanation && <p>{res.explanation}</p>}
      {res.spans?.length > 0 && !coClaims && <p><b>Đoạn nghi vấn:</b> {res.spans.map((s, i) => <mark key={i}>{res.text.slice(s.start, s.end)}</mark>)}</p>}
      {res.matched_rules?.length > 0 && <p><b>Luật mẫu khớp:</b> {res.matched_rules.map((r) => `${r.code}${r.content ? ` (${r.content})` : ''}`).join('; ')}</p>}
      {!coClaims && (res.evidence?.length
        ? <><p><b>Bằng chứng đối chiếu:</b></p><div className="evs">{res.evidence.map((e, i) => <EvidenceCard key={i} source={e.source} snippet={e.snippet} />)}</div></>
        : <p>{res.result_status === 'COMPLETE' ? 'Không tìm thấy bằng chứng.' : 'Chưa đối chiếu được bằng chứng.'}</p>)}
    </Card>}
    {res.warning && <Notice kind="warn">{res.warning}</Notice>}
    <Card title="Tư vấn">{res.advice?.length ? <ul>{res.advice.map((a, i) => <li key={i}>{a}</li>)}</ul> : <p>Chưa có khuyến nghị.</p>}</Card>
    <div className="row"><Btn primary onClick={onAgain}>Kiểm tra văn bản khác</Btn>{logged && res.history_id && <ReportWrong historyId={res.history_id} />}<Btn onClick={() => window.print()}>In / Lưu PDF</Btn></div>
    {logged && res.history_id && <ShareBox historyId={res.history_id} />}
  </>)
}

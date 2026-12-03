import { useState } from 'react'
import { CONTENT } from '../labels.js'
import Mascot from './Mascot.jsx'

// ---- Thước đo rủi ro + lời kết luận ngắn, kèm chú gấu đổi nét mặt theo mức ----
const VI_TRI = { LOW: 16, MEDIUM: 50, HIGH: 84 }
const TEN_MUC = { LOW: 'Thấp', MEDIUM: 'Trung bình', HIGH: 'Cao' }
const LOI = {
  LOW: ['ok', 'Chưa thấy dấu hiệu đáng ngờ'],
  MEDIUM: ['warn', 'Có điểm cần kiểm tra lại'],
  HIGH: ['alert', 'Nhiều dấu hiệu đáng ngờ, đừng chia sẻ vội'],
}

export function RiskBanner({ res, unassessed }) {
  const muc = res.risk_level
  const [mood, loi] = unassessed ? ['think', 'Chưa thể đánh giá văn bản này'] : (LOI[muc] || LOI.LOW)
  const chuaDay = !unassessed && res.result_status === 'INCOMPLETE'
  return (
    <section className={`rb ${unassessed ? 'na' : muc.toLowerCase()}`} aria-label="Kết luận">
      <div className="rb-mascot"><Mascot size={72} mood={mood} /></div>
      <div className="rb-main">
        <h2>{loi}{chuaDay && ', nhưng kết quả chưa đầy đủ'}</h2>
        <div className="rb-meta">
          {!unassessed && <span className="rb-level">Mức rủi ro: <b>{TEN_MUC[muc]}</b></span>}
          <span className="rb-chip">{CONTENT[res.content_type]}</span>
        </div>
        {!unassessed && (
          <div className="meter" role="img" aria-label={`Mức rủi ro ${TEN_MUC[muc]}`}>
            <div className="meter-track"><i className="s1" /><i className="s2" /><i className="s3" /></div>
            <span className="meter-pin" style={{ left: `${VI_TRI[muc]}%` }} />
            <div className="meter-lab"><span>Thấp</span><span>Trung bình</span><span>Cao</span></div>
          </div>
        )}
        <p className="rb-note">Kết quả để tham khảo; hãy đối chiếu với nguồn chính thống trước khi chia sẻ.</p>
      </div>
    </section>
  )
}

// ---- Thẻ bằng chứng ----
const host = (u) => { try { return new URL(u).hostname.replace(/^www\./, '') } catch { return null } }
export function EvidenceCard({ source, name, snippet }) {
  const h = /^https?:\/\//i.test(source || '') ? host(source) : null
  return (
    <div className="ev">
      <div className="ev-top"><span className="ev-host">{name || h || 'Nguồn'}</span>{h && name && <span className="ev-dom">{h}</span>}</div>
      {snippet && <p className="ev-sn">{snippet}</p>}
      {h && <a href={source} target="_blank" rel="noreferrer">Mở bài gốc</a>}
    </div>
  )
}

// ---- Văn bản tô theo từng câu; bấm vào câu để xem bằng chứng ----
const KIEU = { SUPPORTED: ['ok', 'Khớp nguồn'], SUSPECT: ['sus', 'Đáng ngờ'], CONTRADICTED: ['sus', 'Mâu thuẫn với nguồn'], UNVERIFIED: ['unv', 'Chưa có nguồn đối chiếu'] }

function danhDau(text, tu, den, spans) {
  // các đoạn nghi vấn do mô hình tô (LIME) nằm giữa tu..den
  const ra = []; let pos = tu
  ;(spans || []).filter((s) => s.end > tu && s.start < den).sort((a, b) => a.start - b.start).forEach((s, i) => {
    const a = Math.max(s.start, pos), b = Math.min(s.end, den)
    if (b <= a) return
    if (a > pos) ra.push(text.slice(pos, a))
    ra.push(<mark key={i}>{text.slice(a, b)}</mark>); pos = b
  })
  if (pos < den) ra.push(text.slice(pos, den))
  return ra
}

export function ClaimsView({ text, claims, spans }) {
  const coViTri = claims?.every((c) => typeof c.start === 'number' && typeof c.end === 'number' && c.end <= text.length)
  const dau = claims?.findIndex((c) => c.status === 'SUSPECT' || c.status === 'CONTRADICTED')
  const [sel, setSel] = useState(dau >= 0 ? dau : null)
  if (!claims || claims.length < 2 || !coViTri) return null
  const ds = [...claims.keys()].sort((a, b) => claims[a].start - claims[b].start)
  const thanh = []; let pos = 0
  ds.forEach((i) => {
    const c = claims[i]
    if (c.start < pos) return
    if (c.start > pos) thanh.push(<span key={`g${i}`}>{danhDau(text, pos, c.start, spans)}</span>)
    const [lop] = KIEU[c.status] || KIEU.UNVERIFIED
    thanh.push(
      <span key={i} role="button" tabIndex={0} className={`cl ${lop}${sel === i ? ' on' : ''}`} aria-pressed={sel === i}
        onClick={() => setSel(sel === i ? null : i)} onKeyDown={(e) => { if (e.key === 'Enter' || e.key === ' ') { e.preventDefault(); setSel(sel === i ? null : i) } }}>
        {danhDau(text, c.start, c.end, spans)}
      </span>)
    pos = c.end
  })
  if (pos < text.length) thanh.push(<span key="cuoi">{danhDau(text, pos, text.length, spans)}</span>)
  const c = sel != null ? claims[sel] : null
  const [lopC, tenC] = c ? (KIEU[c.status] || KIEU.UNVERIFIED) : []
  return (
    <section className="cv card">
      <h3>Từng câu trong văn bản</h3>
      <div className="cv-grid">
        <div className="cv-text">
          <div className="cv-legend"><span className="dot ok" />Khớp nguồn<span className="dot sus" />Đáng ngờ<span className="dot unv" />Chưa có nguồn</div>
          <p className="pre">{thanh}</p>
        </div>
        <aside className="cv-side" aria-live="polite">
          {!c && <p className="cv-empty">Bấm vào một câu được gạch chân để xem hệ thống đã đối chiếu thế nào.</p>}
          {c && <>
            <span className={`cv-badge ${lopC}`}>{tenC}</span>
            <p className="cv-q">{text.slice(c.start, c.end)}</p>
            {c.evidence?.source
              ? <EvidenceCard source={c.evidence.source} name={c.evidence.source_name} snippet={c.evidence.snippet} />
              : <p className="cv-none">Chưa có bài nào trong kho đối chiếu được câu này. Không tìm thấy nguồn không có nghĩa câu đó là sai, chỉ là chưa kiểm chứng được.</p>}
          </>}
        </aside>
      </div>
    </section>
  )
}

// ---- Trạng thái "đang soi": kính lúp quét qua các dòng chữ ----
export function Scanning({ text = 'Đang soi từng câu...' }) {
  return (
    <section className="scan" role="status" aria-live="polite">
      <div className="scan-doc" aria-hidden="true">
        <i style={{ width: '92%' }} /><i style={{ width: '78%' }} /><i style={{ width: '88%' }} /><i style={{ width: '64%' }} /><i style={{ width: '82%' }} />
        <svg className="scan-lens" viewBox="0 0 64 64" width="64" height="64"><circle cx="26" cy="26" r="16" fill="rgba(255,255,255,.55)" stroke="#0d7480" strokeWidth="5" /><path d="M38 38l16 16" stroke="#0d7480" strokeWidth="7" strokeLinecap="round" /></svg>
      </div>
      <div className="scan-txt"><Mascot size={44} mood="think" /><b>{text}</b></div>
    </section>
  )
}

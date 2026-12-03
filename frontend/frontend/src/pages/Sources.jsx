import { useEffect, useState } from 'react'
import { api } from '../api.js'
import { SRC_STATUS } from '../labels.js'
import { Badge, Card, Field, Btn, Notice, confirmAction, useAction } from '../components/ui.jsx'
const LOAI_KHO = { CHINH_THONG: 'Chính thống', KIEM_CHUNG: 'Kiểm chứng' }
function KhoBai() {
  const A = useAction(); const [kho, setKho] = useState(null)
  useEffect(() => { A.run(async () => setKho(await api.corpusSources())) }, [])
  return (
    <Card title="Kho bài đối chiếu đã thu thập"><p className="hint">Các nguồn có bài trong kho mà hệ thống dùng để đối chiếu. Bài chính thống được đối chiếu và suy luận; bài kiểm chứng chỉ hiển thị thêm cho người dùng. Kho được cập nhật theo lịch thu thập hằng ngày và chỉ lưu đoạn văn bản cùng địa chỉ gốc để dẫn nguồn.</p>
      <Notice kind="error">{A.err}</Notice>
      {kho && <><p>Tổng: <strong>{kho.total.CHINH_THONG}</strong> bài chính thống, <strong>{kho.total.KIEM_CHUNG}</strong> bài kiểm chứng ({kho.items.length} nguồn). Cập nhật gần nhất: {kho.items.map((x) => x.last_fetched || '').sort().pop()?.replace('T', ' ') || 'chưa có'}.</p>
        <table><thead><tr><th>Nguồn</th><th>Tên miền</th><th>Loại</th><th>Số bài</th><th>Cập nhật gần nhất</th></tr></thead>
          <tbody>{kho.items.map((x) => <tr key={x.source_id}><td>{x.name}</td><td>{x.host || '-'}</td><td>{LOAI_KHO[x.kind] || x.kind}</td><td>{x.count}</td><td>{(x.last_fetched || '').replace('T', ' ') || '-'}</td></tr>)}
            {!kho.items.length && <tr><td colSpan="5" className="empty">Kho chưa có bài nào.</td></tr>}</tbody></table></>}</Card>
  )
}
function YKienPhu() {
  const A = useAction(), S = useAction(); const [st, setSt] = useState(null)
  useEffect(() => { A.run(async () => setSt(await api.secondOpinion())) }, [])
  const doi = async () => {
    const bat = !st.enabled
    if (bat && !confirmAction('Bật nhánh ý kiến phụ? Khi bật, văn bản của các lượt kiểm tra có kết quả Thấp và chưa được nguồn chính thống xác nhận sẽ được gửi tới nhà cung cấp mô hình ngoài (Google). Hãy bảo đảm điều này phù hợp với chính sách dữ liệu của hệ thống.')) return
    const r = await S.run(() => api.setSecondOpinion(bat), bat ? 'Đã bật.' : 'Đã tắt.'); if (r) setSt(r)
  }
  return (
    <Card title="Ý kiến phụ từ mô hình ngoài"><p className="hint">Mặc định tắt. Khi bật, mô hình ngoài chỉ có thể nâng kết quả từ Thấp lên Trung bình (không bao giờ hạ mức); lỗi hoặc hết hạn mức thì hệ thống vẫn chạy như bình thường.</p>
      <Notice kind="error">{A.err}</Notice><Notice kind="error">{S.err}</Notice><Notice kind="ok">{S.ok}</Notice>
      {st && <p>Trạng thái: <strong>{st.enabled ? 'Đang bật' : 'Đang tắt'}</strong>{st.key_configured ? '' : ' (chưa cấu hình khóa trong ai_service/.env)'} <Btn onClick={doi} disabled={S.busy || (!st.enabled && !st.key_configured)}>{st.enabled ? 'Tắt' : 'Bật'}</Btn></p>}</Card>
  )
}
export default function Sources() {
  const L = useAction(), F = useAction(); const [rows, setRows] = useState([]); const [f, setF] = useState({ id: null, name: '', endpoint: '' })
  const load = () => L.run(async () => setRows((await api.sources()).items || []))
  useEffect(() => { load() }, [])
  const save = async (e) => { e.preventDefault()
    const hopLe = f.id ? /^(https?:\/\/\S+|local:\/\/vifactcheck)$/ : /^https?:\/\/\S+$/ // khớp SourceUpdate / SourceCreate ở Backend
    if (!hopLe.test(f.endpoint)) return F.setErr(f.id ? 'Địa chỉ API phải bắt đầu bằng http://, https:// hoặc là local://vifactcheck.' : 'Địa chỉ API phải bắt đầu bằng http:// hoặc https://.')
    const b = { name: f.name, endpoint: f.endpoint }
    if (await F.run(() => f.id ? api.sourceUpdate(f.id, b) : api.sourceCreate(b), 'Đã lưu nguồn.')) { setF({ id: null, name: '', endpoint: '' }); load() } }
  const toggle = async (s) => { const to = s.status === 'ENABLED' ? 'DISABLED' : 'ENABLED'
    if (confirmAction(to === 'DISABLED' ? `Tắt nguồn ${s.name}?` : `Bật nguồn ${s.name}?`) && await L.run(() => api.sourceUpdate(s.source_id, { name: s.name, endpoint: s.endpoint, status: to }))) load() }
  return (<>
    <h2>Quản lý nguồn đối chiếu</h2><Notice kind="error">{L.err}</Notice>
    <table><thead><tr><th>Tên nguồn</th><th>Địa chỉ giao tiếp API</th><th>Trạng thái</th><th>Thao tác</th></tr></thead>
      <tbody>{rows.map((s) => <tr key={s.source_id}><td>{s.name}</td><td>{s.endpoint}</td><td><Badge map={SRC_STATUS} value={s.status} /></td>
        <td className="acts"><Btn onClick={() => setF({ id: s.source_id, name: s.name, endpoint: s.endpoint })}>Sửa</Btn><Btn onClick={() => toggle(s)}>{s.status === 'ENABLED' ? 'Tắt' : 'Bật'}</Btn></td></tr>)}
        {!rows.length && !L.busy && <tr><td colSpan="4" className="empty">Chưa có nguồn đối chiếu.</td></tr>}</tbody></table>
    <Card title={f.id ? 'Sửa nguồn đối chiếu' : 'Thêm nguồn đối chiếu'}><form onSubmit={save}>
      <div className="row"><Field label="Tên nguồn"><input required value={f.name} onChange={(e) => setF({ ...f, name: e.target.value })} placeholder="Nhập tên" /></Field>
        <Field label="Địa chỉ giao tiếp API"><input required value={f.endpoint} onChange={(e) => setF({ ...f, endpoint: e.target.value })} placeholder="https://..." /></Field></div>
      <Notice kind="error">{F.err}</Notice><Notice kind="ok">{F.ok}</Notice><Btn primary disabled={F.busy}>{F.busy ? 'Đang xử lý...' : f.id ? 'Lưu' : 'Thêm'}</Btn></form></Card><KhoBai /><YKienPhu /></>)
}

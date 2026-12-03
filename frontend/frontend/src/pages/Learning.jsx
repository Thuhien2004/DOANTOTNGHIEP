import { useEffect, useState } from 'react'
import { api } from '../api.js'
import { MODEL_STATUS } from '../labels.js'
import { Badge, Card, Btn, Notice, confirmAction, useAction } from '../components/ui.jsx'
// Chỉ hiển thị các chỉ số do Backend trả về; không tự tính hay tự đặt ngưỡng ở Frontend.
const num = (v) => (v === null || v === undefined ? '–' : Number(v).toFixed(4))
export default function Learning() {
  const L = useAction(), T = useAction(), D = useAction()
  const [ds, setDs] = useState(null); const [vs, setVs] = useState([])
  const load = () => L.run(async () => { setDs(await api.dataset()); setVs((await api.versions()).items || []) })
  useEffect(() => { load() }, [])
  const train = async () => { if (confirmAction('Cập nhật tập huấn luyện và huấn luyện lại?') && await T.run(() => api.train(), 'Đã nhận yêu cầu. Phiên bản ứng viên sẽ xuất hiện khi hoàn tất.')) load() }
  const deploy = async (v) => { if (confirmAction(`Triển khai phiên bản ${v.version_name}?`) && await D.run(() => api.deploy(v.model_version_id), 'Đã triển khai.')) load() }
  const back = async () => { if (confirmAction('Hoàn tác về phiên bản trước?') && await D.run(() => api.rollback(), 'Đã hoàn tác.')) load() }
  return (<>
    <h2>Học liên tục và quản trị mô hình</h2><Notice kind="error">{L.err}</Notice>
    <Card title="Dữ liệu huấn luyện">
      <p>Đóng góp đã duyệt chưa sử dụng: <b>{ds?.unused_approved ?? '–'}</b></p>
      <p>Tập huấn luyện hiện tại: <b>{ds?.current_dataset_version ?? '–'}</b></p>
      <Notice kind="error">{T.err}</Notice><Notice kind="ok">{T.ok}</Notice>
      <Btn primary disabled={T.busy} onClick={train}>{T.busy ? 'Đang xử lý...' : 'Huấn luyện lại'}</Btn></Card>
    <h3>Phiên bản mô hình</h3><p className="hint">Đánh giá trên tập đóng băng, so với phiên bản đang chạy.</p>
    <table><thead><tr><th>Phiên bản</th><th>Macro-F1</th><th>Recall lớp nguy cơ</th><th>ECE</th><th>Kết luận</th><th>Trạng thái</th><th>Thao tác</th></tr></thead>
      <tbody>{vs.map((v) => <tr key={v.model_version_id}><td>{v.version_name}</td><td>{num(v.macro_f1)}</td><td>{num(v.recall_risk)}</td><td>{num(v.ece)}</td>
        <td>{v.passed ? <span className="badge low">Đạt</span> : <span className="badge high">Chưa đạt</span>}</td><td><Badge map={MODEL_STATUS} value={v.status} /></td>
        <td>{v.status === 'CANDIDATE' && <Btn disabled={!v.passed || D.busy} onClick={() => deploy(v)}>Triển khai</Btn>}</td></tr>)}
        {!vs.length && !L.busy && <tr><td colSpan="7" className="empty">Chưa có phiên bản.</td></tr>}</tbody></table>
    <p className="hint">Nút “Triển khai” chỉ bật với phiên bản đạt; triển khai và hoàn tác đều có xác nhận.</p>
    <Notice kind="error">{D.err}</Notice><Notice kind="ok">{D.ok}</Notice>
    <Btn disabled={D.busy} onClick={back}>Hoàn tác về phiên bản trước</Btn></>)
}

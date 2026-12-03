import { useEffect, useState } from 'react'
import Mascot from './Mascot.jsx'

// Thông tin liên hệ: chân trang và bong bóng liên hệ nhanh (gọi, nhắn, Zalo, thư)
const TEN = 'Nguyễn Thị Thu Hiền'
const SDT = '0917874194'
const SDT_HIEN_THI = '0917 874 194'
const MAIL = 'thuhienk2k4@gmail.com'

export function ChanTrang() {
  return (
    <footer className="lh-foot no-print">
      <div className="lh-foot-in">
        <div><strong>Thông tin vui lòng liên hệ</strong>
          <div className="lh-ten">{TEN}</div></div>
        <ul>
          <li>SĐT: <a href={`tel:${SDT}`}>{SDT}</a></li>
          <li>Gmail: <a href={`mailto:${MAIL}`}>{MAIL}</a></li>
        </ul>
      </div>
    </footer>
  )
}

export function BongBongLienHe() {
  const [mo, setMo] = useState(false)
  useEffect(() => {
    const dong = (e) => { if (e.key === 'Escape') setMo(false) }
    window.addEventListener('keydown', dong); return () => window.removeEventListener('keydown', dong)
  }, [])
  return (
    <div className="lh no-print">
      {mo && (
        <div className="lh-panel" role="dialog" aria-label="Liên hệ nhanh">
          <div className="lh-head">
            <span className="lh-ava"><Mascot size={34} /></span>
            <div><strong>{TEN}</strong><small>Xin chào! Cần hỗ trợ cứ nhắn mình nhé</small></div>
            <button type="button" className="lh-x" onClick={() => setMo(false)} aria-label="Đóng">×</button>
          </div>
          <div className="lh-bubble">Bạn gặp lỗi hay muốn góp ý về hệ thống? Chọn cách liên hệ bên dưới, mình sẽ phản hồi sớm nhất có thể.</div>
          <a className="lh-act" href={`tel:${SDT}`}><span>📞</span><b>Gọi điện</b><small>{SDT_HIEN_THI}</small></a>
          <a className="lh-act" href={`sms:${SDT}`}><span>💬</span><b>Nhắn tin SMS</b><small>{SDT_HIEN_THI}</small></a>
          <a className="lh-act" href={`https://zalo.me/${SDT}`} target="_blank" rel="noopener noreferrer"><span>🟦</span><b>Nhắn Zalo</b><small>{SDT_HIEN_THI}</small></a>
          <a className="lh-act" href={`mailto:${MAIL}`}><span>✉️</span><b>Gửi Gmail</b><small>{MAIL}</small></a>
        </div>
      )}
      <button type="button" className={`lh-fab${mo ? ' on' : ''}`} onClick={() => setMo(!mo)} aria-expanded={mo} aria-label="Liên hệ nhanh">
        <Mascot />
        {!mo && <span className="lh-dot" aria-hidden="true" />}
      </button>
    </div>
  )
}

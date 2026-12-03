// Chú gấu thám tử của hệ thống (cùng nhân vật với bong bóng liên hệ và video). `mood` đổi nét mặt theo trạng thái:
// ok (vui), warn (hơi lo), alert (cảnh báo), think (đang nghĩ, chưa đánh giá được).
export default function Mascot({ size = 38, mood = 'ok', className = '' }) {
  const mieng = {
    ok: <path d="M20 32c1.6 2.4 6.4 2.4 8 0" fill="none" stroke="#1f3038" strokeWidth="2" strokeLinecap="round" />,
    warn: <path d="M20 33.5q2-1.6 4 0t4 0" fill="none" stroke="#1f3038" strokeWidth="2" strokeLinecap="round" />,
    alert: <ellipse cx="24" cy="33.2" rx="2.6" ry="3" fill="#1f3038" />,
    think: <circle cx="24" cy="33" r="1.8" fill="#1f3038" />,
  }[mood] || null
  const mat = mood === 'alert' ? { rx: 3.1, ry: 4 } : { rx: 2.6, ry: 3.4 }
  return (
    <svg className={className} width={size} height={size} viewBox="0 0 48 48" aria-hidden="true">
      <circle cx="24" cy="26" r="17" fill="#fff" />
      <circle cx="9" cy="12" r="5" fill="#fff" /><circle cx="39" cy="12" r="5" fill="#fff" />
      <circle cx="9" cy="12" r="2.4" fill="#f7a8c4" /><circle cx="39" cy="12" r="2.4" fill="#f7a8c4" />
      <ellipse cx="17" cy="25" {...mat} fill="#1f3038" /><ellipse cx="31" cy="25" {...mat} fill="#1f3038" />
      <circle cx="17.8" cy="23.6" r="1" fill="#fff" /><circle cx="31.8" cy="23.6" r="1" fill="#fff" />
      {mood === 'alert' && <><path d="M13 19l7 2" stroke="#1f3038" strokeWidth="1.8" strokeLinecap="round" /><path d="M35 19l-7 2" stroke="#1f3038" strokeWidth="1.8" strokeLinecap="round" /></>}
      {mood === 'warn' && <path d="M38 14c2 3 3 4.5 3 6a3 3 0 0 1-6 0c0-1.500 1-3 3-6z" fill="#7fc4d6" />}
      {mood !== 'alert' && <><ellipse cx="12" cy="31" rx="3" ry="2" fill="#f7a8c4" opacity=".8" /><ellipse cx="36" cy="31" rx="3" ry="2" fill="#f7a8c4" opacity=".8" /></>}
      {mieng}
    </svg>
  )
}

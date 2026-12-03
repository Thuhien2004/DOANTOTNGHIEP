// Biểu tượng hệ thống: khiên bảo vệ + kính lúp có dấu kiểm (kiểm chứng). Cùng một hình với favicon và biểu tượng ứng dụng.
export default function Logo({ size = 36 }) {
  return (
    <svg width={size} height={size} viewBox="0 0 512 512" role="img" aria-label="Kiểm Tra Tin" className="logo-svg">
      <defs>
        <linearGradient id="lg-nen" x1="0.1" y1="0" x2="0.9" y2="1">
          <stop offset="0" stopColor="#1fa3b0" /><stop offset="0.55" stopColor="#0d7480" /><stop offset="1" stopColor="#0a4b54" />
        </linearGradient>
        <linearGradient id="lg-khien" x1="0" y1="0" x2="0" y2="1">
          <stop offset="0" stopColor="#ffffff" /><stop offset="1" stopColor="#dcecef" />
        </linearGradient>
      </defs>
      <rect width="512" height="512" rx="112" fill="url(#lg-nen)" />
      <path d="M256 92 L388 138 V246 C388 330 332 394 256 424 C180 394 124 330 124 246 V138 Z" fill="url(#lg-khien)" />
      <g fill="none" stroke="#0d7480" strokeLinecap="round" strokeLinejoin="round">
        <circle cx="240" cy="232" r="62" strokeWidth="22" />
        <path d="M212 234 L233 255 L271 211" strokeWidth="18" />
        <path d="M286 278 L330 322" strokeWidth="26" />
      </g>
      <circle cx="378" cy="104" r="9" fill="#f2b84b" />
    </svg>
  )
}

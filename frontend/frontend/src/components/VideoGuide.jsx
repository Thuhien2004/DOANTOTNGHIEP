import { useState } from 'react'

// Góc hướng dẫn trên trang Kiểm tra: hai video (truyền thông và hướng dẫn sử dụng). Video chỉ được tải khi người dùng bấm phát (preload="none"),
// nên không làm chậm trang và không tốn dung lượng của người không xem.
const VIDEOS = [
  {
    id: 'tt', tag: 'Truyền thông', time: '0:15', src: '/video/dung-3-giay-kiem-chung.mp4', poster: '/video/dung-3-giay-kiem-chung.jpg',
    title: 'Dừng 3 giây kiểm chứng',
    desc: 'Một tin lan đi chỉ mất vài giây, nhưng người đọc có thể phải mang hậu quả rất lâu. Cùng chú thám tử kính lúp học cách dừng lại trước khi bấm chia sẻ.',
  },
  {
    id: 'hd', tag: 'Hướng dẫn · 1 phút', time: '1:00', src: '/video/huong-dan-su-dung.mp4', poster: '/video/huong-dan-su-dung.jpg',
    title: 'Dùng Kiểm Tra Tin trong 60 giây',
    desc: 'Từ lúc dán tin đến lúc biết câu nào đáng ngờ, bạn chỉ cần một phút. Xem trước để thao tác trúng ngay lần đầu.',
    steps: ['Nhập tin', 'Xem mức rủi ro', 'Đọc từng câu', 'Mở nguồn đối chiếu', 'Lưu và chia sẻ'],
  },
]

export default function VideoGuide() {
  const [playing, setPlaying] = useState(null)
  return (
    <section id="goc-video" className="vg no-print" aria-labelledby="vg-t">
      <div className="vg-head">
        <span className="vg-eyebrow">Góc hướng dẫn</span>
        <h3 id="vg-t">Xem nhanh, kiểm tra chắc tay</h3>
        <p>Hai video ngắn: một để nhớ vì sao cần dừng lại kiểm chứng, một để biết cách dùng hệ thống chỉ trong một phút.</p>
      </div>
      <div className="vg-grid">
        {VIDEOS.map((v) => (
          <article className="vg-card" key={v.id}>
            <div className="vg-media">
              {playing === v.id
                ? <video src={v.src} poster={v.poster} controls autoPlay playsInline preload="auto" onEnded={() => setPlaying(null)} aria-label={v.title} />
                : <button type="button" className="vg-poster" style={{ backgroundImage: `url(${v.poster})` }} onClick={() => setPlaying(v.id)} aria-label={`Phát video: ${v.title}`}>
                    <span className="vg-play" aria-hidden="true" />
                    <span className="vg-tag">{v.tag}</span>
                    <span className="vg-time">{v.time}</span>
                  </button>}
            </div>
            <div className="vg-body">
              <h4>{v.title}</h4>
              <p>{v.desc}</p>
              {v.steps && <ol className="vg-steps">{v.steps.map((s) => <li key={s}>{s}</li>)}</ol>}
            </div>
          </article>
        ))}
      </div>
      <p className="hint">Kết quả của hệ thống chỉ để tham khảo; hãy luôn đối chiếu với nguồn chính thống trước khi chia sẻ.</p>
    </section>
  )
}

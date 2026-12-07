// Hiển thị kết quả bằng textContent (không dùng innerHTML) để nội dung từ trang web không thể chèn mã.
export function veKetQua(goc, t) {
  goc.replaceChildren()
  if (t.dang) { goc.textContent = 'Đang kiểm tra, vui lòng đợi...'; return }
  if (!t.ok) {
    const p = document.createElement('p'); p.className = 'loi'; p.textContent = t.loi; goc.append(p); return
  }
  if (t.tieuDe) { const h = document.createElement('h3'); h.textContent = t.tieuDe; goc.append(h) }
  const dl = document.createElement('dl')
  for (const [k, v] of t.dong) {
    const dt = document.createElement('dt'); dt.textContent = k
    const dd = document.createElement('dd'); dd.textContent = v
    if (k === 'Mức rủi ro') dd.className = 'muc-' + (v === 'Cao' ? 'cao' : v === 'Trung bình' ? 'vua' : 'thap')
    dl.append(dt, dd)
  }
  goc.append(dl)
}

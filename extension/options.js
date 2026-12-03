import { MAC_DINH, chuanHoaGoc } from './chung.js'

const $ = (id) => document.getElementById(id)
const { goc } = await chrome.storage.sync.get('goc')
$('goc').value = goc || MAC_DINH
$('luu').addEventListener('click', async () => {
  const g = chuanHoaGoc($('goc').value)
  if (!g) { $('tb').textContent = 'Địa chỉ không hợp lệ (cần bắt đầu bằng http:// hoặc https://).'; return }
  const cap = await chrome.permissions.request({ origins: [`${g}/*`] })
  if (!cap) { $('tb').textContent = 'Chưa được cấp quyền truy cập địa chỉ này.'; return }
  await chrome.storage.sync.set({ goc: g })
  $('tb').textContent = 'Đã lưu.'
})

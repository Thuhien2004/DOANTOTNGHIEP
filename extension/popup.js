import { MAC_DINH, kiemTra, tomTat } from './chung.js'
import { veKetQua } from './hienthi.js'

const $ = (id) => document.getElementById(id)
async function chay(dauVao) {
  const nut = [$('kiem-tra'), $('trang-nay')]
  nut.forEach((n) => { n.disabled = true })
  $('kq').textContent = 'Đang kiểm tra...'
  try {
    const { goc } = await chrome.storage.sync.get('goc')
    const kq = await kiemTra(dauVao, goc || MAC_DINH)
    veKetQua($('kq'), { ok: true, dong: tomTat(kq), tieuDe: kq.tieuDe })
  } catch (e) {
    veKetQua($('kq'), { ok: false, loi: e.message })
  } finally {
    nut.forEach((n) => { n.disabled = false })
  }
}
$('kiem-tra').addEventListener('click', () => chay($('vao').value))
$('trang-nay').addEventListener('click', async () => {
  const [tab] = await chrome.tabs.query({ active: true, currentWindow: true })
  chay(tab?.url || '')
})
$('cai-dat').addEventListener('click', (e) => { e.preventDefault(); chrome.runtime.openOptionsPage() })

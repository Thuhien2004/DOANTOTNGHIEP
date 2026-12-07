import { veKetQua } from './hienthi.js'

const ve = (t) => veKetQua(document.getElementById('kq'), t || { ok: false, loi: 'Chưa có kết quả.' })

chrome.storage.onChanged.addListener((doi, vung) => {
  if (vung === 'local' && doi.ketQuaCuoi) ve(doi.ketQuaCuoi.newValue)
})
const { ketQuaCuoi } = await chrome.storage.local.get('ketQuaCuoi')
ve(ketQuaCuoi)

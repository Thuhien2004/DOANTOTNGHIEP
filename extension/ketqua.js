import { veKetQua } from './hienthi.js'

const { ketQuaCuoi } = await chrome.storage.local.get('ketQuaCuoi')
veKetQua(document.getElementById('kq'), ketQuaCuoi || { ok: false, loi: 'Chưa có kết quả.' })

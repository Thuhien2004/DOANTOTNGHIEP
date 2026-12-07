import { MAC_DINH, kiemTra, tomTat } from './chung.js'

const MENU_VAN_BAN = 'kiem-tra-van-ban'
const MENU_LIEN_KET = 'kiem-tra-lien-ket'

chrome.runtime.onInstalled.addListener(() => {
  chrome.contextMenus.create({ id: MENU_VAN_BAN, title: 'Kiểm tra văn bản đã chọn', contexts: ['selection'] })
  chrome.contextMenus.create({ id: MENU_LIEN_KET, title: 'Kiểm tra bài viết của liên kết này', contexts: ['link'] })
})

async function layGoc() {
  const { goc } = await chrome.storage.sync.get('goc')
  return goc || MAC_DINH
}

const luuTrangThai = (trangThai) => chrome.storage.local.set({ ketQuaCuoi: trangThai })

chrome.contextMenus.onClicked.addListener(async (info) => {
  const dauVao = info.menuItemId === MENU_VAN_BAN ? info.selectionText : info.linkUrl
  // Mở cửa sổ ngay vì phân tích có thể mất hơn 10 giây
  await luuTrangThai({ dang: true })
  await chrome.windows.create({ url: chrome.runtime.getURL('ketqua.html'), type: 'popup', width: 440, height: 620 })
  try {
    const kq = await kiemTra(dauVao, await layGoc())
    await luuTrangThai({ ok: true, dong: tomTat(kq), tieuDe: kq.tieuDe, nguon: kq.nguon })
  } catch (e) {
    await luuTrangThai({ ok: false, loi: e.message })
  }
})

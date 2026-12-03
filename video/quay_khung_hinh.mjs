import puppeteer from 'puppeteer-core'
import fs from 'node:fs'
import path from 'node:path'

// node quay.mjs xem 2.5,9,19   -> chụp vài khung thử (PNG)
// node quay.mjs tat-ca         -> quay toàn bộ 60 giây, 24 khung hình/giây (JPEG)
const [, , cheDo, ds] = process.argv
const HTML = 'file:///C:/Users/Dell/Desktop/DOANTOTNGHIEP/video/kiem_tra_tin.html'
const RA = 'C:/Users/Dell/AppData/Local/Temp/claude/1f0d03df5d647bac/8dd92505-579a-4d62-99b2-3bfb4a2f400f/scratchpad/video_khung'
fs.mkdirSync(RA, { recursive: true })
const browser = await puppeteer.launch({ executablePath: 'C:\\Program Files\\Google\\Chrome\\Application\\chrome.exe', headless: 'new', defaultViewport: { width: 1280, height: 720, deviceScaleFactor: 1 } })
const page = await browser.newPage()
const loi = []
page.on('pageerror', (e) => loi.push(String(e)))
page.on('console', (m) => { if (m.type() === 'error') loi.push(m.text()) })
await page.goto(HTML, { waitUntil: 'networkidle0', timeout: 30000 }).catch(() => {})
await page.evaluate(() => document.fonts.ready)
await new Promise((r) => setTimeout(r, 800))
console.log('font:', await page.evaluate(() => document.fonts.check('700 24px "Be Vietnam Pro"')))
if (cheDo === 'xem') {
  for (const t of ds.split(',').map(Number)) {
    await page.evaluate((x) => window.draw(x), t)
    await page.screenshot({ path: `${RA}/xem_${String(t).replace('.', '_')}.png` })
  }
} else {
  const FPS = 24, TONG = 60
  const t0 = Date.now()
  for (let i = 0; i < FPS * TONG; i++) {
    await page.evaluate((x) => window.draw(x), i / FPS)
    await page.screenshot({ path: `${RA}/f_${String(i).padStart(5, '0')}.jpg`, type: 'jpeg', quality: 92 })
    if (i % 240 === 0) console.log('khung', i, `${((Date.now() - t0) / 1000).toFixed(0)}s`)
  }
}
console.log('Loi JS:', loi.length ? loi.slice(0, 5) : 'khong co')
await browser.close()

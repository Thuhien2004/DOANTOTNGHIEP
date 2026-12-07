"""Bot Telegram: người dùng gửi (hoặc chuyển tiếp) tin nhắn nghi ngờ, bot trả kết quả kiểm tra rút gọn.

Chạy:
    set TELEGRAM_BOT_TOKEN=<token từ @BotFather>
    set TINGIA_API_URL=http://localhost:8000
    set TINGIA_API_KEY=<khóa API do quản trị viên tạo ở trang Khóa API>
    python bot/telegram_bot.py

Bot chỉ dùng thư viện chuẩn. Trong nhóm chat, bot chỉ trả lời lệnh /kiemtra (kèm nội dung hoặc trả lời một tin nhắn).
"""
import json
import logging
import os
import re
import time
import urllib.error
import urllib.request

log = logging.getLogger("tingia.bot")
GIOI_HAN_TELEGRAM = 4096
TOI_THIEU_KY_TU = 15
SO_LAN_GUI = 5
MUC = {"LOW": "Thấp", "MEDIUM": "Trung bình", "HIGH": "Cao"}
BIEU_TUONG = {"LOW": "🟢", "MEDIUM": "🟡", "HIGH": "🔴"}
LOAI = {"FAKE_NEWS": "Tin giả", "TOXIC": "Nội dung độc hại", "BOTH": "Tin giả và nội dung độc hại", "NONE": "Không phát hiện"}
DUONG_DAN = re.compile(r"https?://\S+", re.I)
TRO_GIUP = (
    "Xin chào! Hãy gửi hoặc chuyển tiếp cho tôi một đoạn tin nhắn hoặc đường dẫn bài viết, "
    "tôi sẽ kiểm tra nguy cơ tin giả và nội dung độc hại.\n\n"
    "Lưu ý: kết quả chỉ mang tính tham khảo, không phải kết luận cuối cùng. "
    "Trong nhóm chat, hãy dùng /kiemtra <nội dung> hoặc trả lời một tin nhắn bằng /kiemtra."
)


class LoiApi(Exception):
    def __init__(self, ma: int, thong_diep: str) -> None:
        super().__init__(thong_diep)
        self.ma = ma


class MayChu:
    """Gọi API của hệ thống. Tách riêng để kiểm thử không cần mạng."""

    def __init__(self, goc: str, khoa_api: str, timeout: int = 60) -> None:
        self.goc, self.khoa, self.timeout = goc.rstrip("/"), khoa_api, timeout

    def _post(self, duong: str, body: dict, tieu_de: dict | None = None) -> dict:
        yc = urllib.request.Request(
            f"{self.goc}{duong}", data=json.dumps(body, ensure_ascii=False).encode("utf-8"),
            headers={"Content-Type": "application/json", **(tieu_de or {})}, method="POST")
        try:
            with urllib.request.urlopen(yc, timeout=self.timeout) as p:
                return json.loads(p.read().decode("utf-8"))
        except urllib.error.HTTPError as e:
            try:
                ct = json.loads(e.read().decode("utf-8")).get("detail")
            except (ValueError, AttributeError):
                ct = None
            raise LoiApi(e.code, ct if isinstance(ct, str) else f"Máy chủ trả về lỗi {e.code}.")
        except (urllib.error.URLError, OSError):
            raise LoiApi(0, "Không kết nối được máy chủ kiểm tra.")

    def lay_bai(self, url: str) -> dict:
        return self._post("/api/analyze/url", {"url": url})

    def phan_tich(self, van_ban: str) -> dict:
        return self._post("/api/v1/analyze", {"text": van_ban}, {"X-API-Key": self.khoa})


def dinh_dang(kq: dict, tieu_de: str | None = None, uy_tin: dict | None = None) -> str:
    dong = []
    if tieu_de:
        dong.append(f"📰 {tieu_de}")
    if kq.get("risk_level"):
        dong.append(f"{BIEU_TUONG.get(kq['risk_level'], '')} Mức rủi ro: {MUC.get(kq['risk_level'], kq['risk_level'])}")
    dong.append(f"Loại nội dung: {LOAI.get(kq.get('content_type'), kq.get('content_type'))}")
    if kq.get("result_status") == "UNASSESSED" or not kq.get("risk_level"):
        dong.append("⚠️ Chưa thể đánh giá văn bản này. Thiếu dữ liệu không đồng nghĩa với nội dung an toàn.")
    elif kq.get("result_status") == "INCOMPLETE":
        dong.append(f"⚠️ Kết quả chưa đầy đủ{': ' + kq['incomplete_reason'] if kq.get('incomplete_reason') else ''}. "
                    "Không nên hiểu đây là kết luận nội dung an toàn.")
    if uy_tin:
        dong.append(f"🌐 Tên miền {uy_tin['domain']}: {'cần cảnh báo' if uy_tin['rating'] == 'WARNED' else 'nguồn đáng tin cậy'}"
                    f"{' (' + uy_tin['note'] + ')' if uy_tin.get('note') else ''}")
    if kq.get("original_text"):
        dong.append("ℹ️ Tin nhắn không có dấu nên đã được tự khôi phục dấu để phân tích.")
    if kq.get("similar_checks"):
        dong.append(f"🔁 Nội dung này giống {kq['similar_checks']['count']} lượt kiểm tra trước đó.")
    if kq.get("explanation"):
        dong.append(f"\n{kq['explanation']}")
    for b in (kq.get("evidence") or [])[:2]:
        dong.append(f"• {b.get('source')}")
    for a in (kq.get("advice") or [])[:2]:
        dong.append(f"💡 {a}")
    thong_bao = "\n".join(dong)
    return thong_bao if len(thong_bao) <= GIOI_HAN_TELEGRAM else thong_bao[:GIOI_HAN_TELEGRAM - 1] + "…"


def _loi_than_thien(e: LoiApi) -> str:
    if e.ma == 429:
        return "Bạn (hoặc bot) đã gửi quá nhiều yêu cầu. Vui lòng thử lại sau ít phút."
    if e.ma in (0, 502, 503):
        return "Hệ thống kiểm tra đang tạm thời không khả dụng. Vui lòng thử lại sau."
    if e.ma in (401, 403):
        return "Bot chưa được cấp quyền truy cập hệ thống kiểm tra. Vui lòng báo quản trị viên."
    return str(e)


def tach_noi_dung(tin: dict, la_nhom: bool) -> str | None:
    """Lấy nội dung cần kiểm tra từ tin nhắn; None nếu bot không cần trả lời."""
    van_ban = (tin.get("text") or tin.get("caption") or "").strip()
    la_lenh = van_ban.startswith("/kiemtra")
    if la_lenh:
        van_ban = re.sub(r"^/kiemtra(@\w+)?", "", van_ban).strip()
        if not van_ban:  # trả lời một tin nhắn khác bằng /kiemtra
            goc = tin.get("reply_to_message") or {}
            van_ban = (goc.get("text") or goc.get("caption") or "").strip()
    elif la_nhom:
        return None
    return van_ban


def xu_ly_tin_nhan(tin: dict, api: MayChu) -> str | None:
    """Trả nội dung cần gửi lại, hoặc None nếu bỏ qua tin nhắn này."""
    la_nhom = (tin.get("chat") or {}).get("type") in ("group", "supergroup")
    van_ban = tach_noi_dung(tin, la_nhom)
    if van_ban is None:
        return None
    if van_ban.startswith(("/start", "/help")) or (not van_ban and not la_nhom):
        return TRO_GIUP
    if not van_ban:
        return "Hãy gõ /kiemtra kèm nội dung, hoặc trả lời một tin nhắn bằng /kiemtra."
    tieu_de = uy_tin = None
    try:
        m = DUONG_DAN.search(van_ban)
        if m and len(m.group(0)) >= len(van_ban) * 0.8:  # tin nhắn gần như chỉ là một đường dẫn
            bai = api.lay_bai(m.group(0))
            van_ban, tieu_de, uy_tin = bai["text"], bai.get("title"), bai.get("reputation")
        elif len(van_ban) < TOI_THIEU_KY_TU:
            return f"Nội dung quá ngắn để kiểm tra (cần ít nhất {TOI_THIEU_KY_TU} ký tự)."
        return dinh_dang(api.phan_tich(van_ban), tieu_de, uy_tin)
    except LoiApi as e:
        log.warning("Lỗi API %s: %s", e.ma, e)
        return _loi_than_thien(e)


class Telegram:
    def __init__(self, token: str) -> None:
        self.goc = f"https://api.telegram.org/bot{token}"

    def goi(self, phuong_thuc: str, tham_so: dict, timeout: int = 70) -> dict:
        yc = urllib.request.Request(f"{self.goc}/{phuong_thuc}", data=json.dumps(tham_so).encode("utf-8"),
                                    headers={"Content-Type": "application/json"}, method="POST")
        with urllib.request.urlopen(yc, timeout=timeout) as p:
            return json.loads(p.read().decode("utf-8"))

    def lay_cap_nhat(self, offset: int) -> list[dict]:
        return self.goi("getUpdates", {"offset": offset, "timeout": 50, "allowed_updates": ["message"]})["result"]

    def gui(self, chat_id: int, noi_dung: str, tra_loi: int | None = None) -> None:
        tham_so = {"chat_id": chat_id, "text": noi_dung, "disable_web_page_preview": True}
        if tra_loi:
            tham_so["reply_to_message_id"] = tra_loi
        for lan in range(1, SO_LAN_GUI + 1):
            try:
                self.goi("sendMessage", tham_so, timeout=30)
                return
            except urllib.error.HTTPError:  # Telegram đã nhận và từ chối: gửi lại cũng vô ích
                raise
            except OSError:  # đường truyền bị ngắt giữa chừng
                if lan == SO_LAN_GUI:
                    raise
                time.sleep(lan)


def vong_lap(tg, api: MayChu, mot_lan: bool = False) -> None:
    offset = 0
    while True:
        try:
            cap_nhat = tg.lay_cap_nhat(offset)
        except (urllib.error.URLError, OSError, ValueError) as e:
            log.warning("Không lấy được cập nhật từ Telegram (%s), thử lại sau 5 giây", e)
            time.sleep(0 if mot_lan else 5)
            if mot_lan:
                return
            continue
        for u in cap_nhat:
            offset = u["update_id"] + 1
            tin = u.get("message")
            if not tin:
                continue
            try:
                tra_loi = xu_ly_tin_nhan(tin, api)
                if tra_loi:
                    tg.gui(tin["chat"]["id"], tra_loi, tin.get("message_id") if tin["chat"].get("type") != "private" else None)
            except Exception:  # một tin lỗi không được làm sập bot
                log.exception("Lỗi khi xử lý tin nhắn")
        if mot_lan:
            return


def main() -> None:
    logging.basicConfig(level=logging.INFO, format="%(asctime)s %(levelname)s %(message)s")
    token, khoa = os.environ.get("TELEGRAM_BOT_TOKEN"), os.environ.get("TINGIA_API_KEY")
    if not token or not khoa:
        raise SystemExit("Thiếu biến môi trường TELEGRAM_BOT_TOKEN hoặc TINGIA_API_KEY.")
    api = MayChu(os.environ.get("TINGIA_API_URL", "http://localhost:8000"), khoa)
    log.info("Bot đang chạy...")
    vong_lap(Telegram(token), api)


if __name__ == "__main__":
    main()

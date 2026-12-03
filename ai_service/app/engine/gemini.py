"""Thử nghiệm: hỏi Google Gemini ý kiến thứ hai về một đoạn văn bản (chỉ để so sánh với PhoBERT, KHÔNG nằm trong pipeline chính).

- Gửi văn bản sang máy chủ Google: chỉ dùng khi người vận hành tự đặt GEMINI_API_KEY trong ai_service/.env; để trống thì không dùng.
- Kết quả là ý kiến tham khảo của mô hình bên ngoài, có thể sai hoặc thay đổi giữa các lần hỏi; không đổi mức rủi ro của hệ thống.
- Khóa gửi qua tiêu đề x-goog-api-key (không đưa vào địa chỉ để khỏi lọt vào nhật ký)."""
import hashlib
import json
import logging
import threading
import urllib.error
import urllib.request
from pathlib import Path

URL = "https://generativelanguage.googleapis.com/v1beta/models/{model}:generateContent"
MAC_DINH_MO_HINH = "gemini-3.5-flash"
DO_DAI_TOI_DA = 4000
HUONG_DAN = (
    "Bạn là trợ lý kiểm tra tin tức tiếng Việt cho một hệ thống nghiên cứu. Đọc đoạn văn bản và đánh giá nguy cơ TIN GIẢ. "
    "Chỉ dựa trên kiến thức chung của bạn; bạn KHÔNG có quyền truy cập báo hay trang chính thức, nên nếu không thể kiểm chứng một khẳng định "
    "hãy nói 'chưa thể kiểm chứng' thay vì đoán. Không bịa nguồn, không bịa số liệu. Chú ý các câu nêu thay đổi về quyền lợi, nghĩa vụ, tiền bạc "
    "của trường học hay cơ quan nhưng không dẫn nguồn. Trả về JSON đúng dạng: "
    '{"risk": "LOW|MEDIUM|HIGH", "suspicious_sentences": ["câu nguyên văn"], "reason": "giải thích ngắn bằng tiếng Việt, tối đa 3 câu", '
    '"unverifiable": true}'
)


def hoi(van_ban: str, khoa: str, mo_hinh: str = MAC_DINH_MO_HINH, han_cho: float = 40.0) -> dict:
    """Trả {risk, suspicious_sentences, reason, unverifiable}. Lỗi mạng, hạn mức hoặc định dạng thì ném ngoại lệ (người gọi tự xử lý)."""
    yc = {
        "systemInstruction": {"parts": [{"text": HUONG_DAN}]},
        "contents": [{"role": "user", "parts": [{"text": van_ban[:DO_DAI_TOI_DA]}]}],
        "generationConfig": {"temperature": 0, "responseMimeType": "application/json"},
    }
    req = urllib.request.Request(URL.format(model=mo_hinh), data=json.dumps(yc).encode("utf-8"), method="POST",
                                 headers={"Content-Type": "application/json", "x-goog-api-key": khoa})
    try:
        with urllib.request.urlopen(req, timeout=han_cho) as ph:
            du_lieu = json.loads(ph.read().decode("utf-8"))
    except urllib.error.HTTPError as e:
        raise RuntimeError(f"Gemini trả lỗi HTTP {e.code}") from None  # không kèm nội dung phản hồi để khỏi lộ khóa hay dữ liệu
    chu = du_lieu["candidates"][0]["content"]["parts"][0]["text"]
    kq = json.loads(chu)
    if kq.get("risk") not in ("LOW", "MEDIUM", "HIGH"):
        raise ValueError("Gemini trả về định dạng không hợp lệ")
    return kq


# ---------------------------------------------------------------------------------------------------------------------
# Nhánh phụ trong pipeline: mặc định TẮT; quản trị viên bật/tắt khi chạy (trạng thái lưu trong data/cau_hinh_gemini.json).
# Chỉ được hỏi khi kết quả của hệ thống đang là mức Thấp và bài chưa được nguồn chính thống xác nhận toàn bộ, nên chỉ một phần văn bản
# rời khỏi hệ thống. Ý kiến chỉ có thể nâng Thấp lên Trung bình khi mô hình ngoài cho mức Cao; không bao giờ hạ mức.
log = logging.getLogger(__name__)
TEP_CAU_HINH = Path(__file__).resolve().parents[3] / "data" / "cau_hinh_gemini.json"
DO_DAI_TOI_THIEU_HOI = 30
HAN_CHO_PIPELINE = 15.0
DUNG_LUONG_BO_NHO_DEM = 500


class YKienPhu:
    def __init__(self, khoa: str, mo_hinh: str = MAC_DINH_MO_HINH, tep: Path = TEP_CAU_HINH) -> None:
        self.khoa, self.mo_hinh, self.tep = khoa, mo_hinh, tep
        self._dem: dict[str, dict | None] = {}
        self._khoa_dem = threading.Lock()
        self._bat = self._doc()

    def _doc(self) -> bool:
        try:
            return bool(json.loads(self.tep.read_text(encoding="utf-8")).get("enabled"))
        except (OSError, ValueError):
            return False

    @property
    def co_khoa(self) -> bool:
        return bool(self.khoa)

    @property
    def bat(self) -> bool:
        return self._bat and self.co_khoa

    def dat(self, bat: bool) -> None:
        self._bat = bool(bat)
        self.tep.parent.mkdir(parents=True, exist_ok=True)
        self.tep.write_text(json.dumps({"enabled": self._bat}), encoding="utf-8")

    def hoi(self, van_ban: str) -> dict | None:
        """Ý kiến của mô hình ngoài, hoặc None nếu tắt, văn bản quá ngắn hay có lỗi (lỗi chỉ ghi nhật ký, không làm hỏng việc phân tích)."""
        if not self.bat or len(van_ban.strip()) < DO_DAI_TOI_THIEU_HOI:
            return None
        ma = hashlib.sha256(van_ban.encode("utf-8")).hexdigest()
        with self._khoa_dem:
            if ma in self._dem:
                return self._dem[ma]
        try:
            kq = hoi(van_ban, self.khoa, self.mo_hinh, HAN_CHO_PIPELINE)
        except Exception as loi:
            log.warning("Ý kiến phụ không dùng được: %s", type(loi).__name__)
            return None  # lỗi không được lưu đệm để lần sau còn thử lại
        with self._khoa_dem:
            if len(self._dem) >= DUNG_LUONG_BO_NHO_DEM:
                self._dem.pop(next(iter(self._dem)))
            self._dem[ma] = kq
        return kq

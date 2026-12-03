"""Schema dữ liệu cho kiểm tra văn bản của người dùng (mục 5.2.2, 5.4)."""
from pydantic import BaseModel, Field


class AnalyzeTextRequest(BaseModel):
    text: str = Field(max_length=100000)  # chặn thô ở tầng schema; giới hạn nghiệp vụ nằm ở kiem_tra_van_ban


class ExtractUrlRequest(BaseModel):
    url: str = Field(min_length=1, max_length=2000)


class ExtractUrlResult(BaseModel):
    url: str
    title: str
    text: str
    truncated: bool
    partial: bool = False  # chỉ lấy được phần mô tả/trích đoạn của trang, không phải toàn bài
    reputation: dict | None = None  # uy tín tên miền do quản trị viên khai báo
    platform: str | None = None  # YOUTUBE, TIKTOK, X, THREADS, INSTAGRAM, ZALO khi link thuộc nền tảng được hỗ trợ
    video: bool = False  # nền tảng video: chỉ lấy tiêu đề và mô tả, không phân tích nội dung video
    note: str | None = None  # lời nhắn về phạm vi nội dung đã lấy


class ImageRequest(BaseModel):
    image_base64: str = Field(min_length=10, max_length=7_500_000)  # ảnh <= 5 MB sau khi giải mã


class ImageTextResult(BaseModel):
    text: str
    truncated: bool


class FileRequest(BaseModel):
    file_base64: str = Field(min_length=10, max_length=14_000_000)  # tệp <= 10 MB sau khi giải mã


class FileTextResult(BaseModel):
    text: str
    truncated: bool
    kind: str  # "pdf" | "docx" | "anh"
    pages_read: int | None = None
    pages_total: int | None = None
    used_ocr: bool = False


class AnalyzeResult(BaseModel):
    text: str
    risk_level: str | None
    content_type: str
    result_status: str
    incomplete_reason: str | None = None
    spans: list[dict] = []
    explanation: str | None = None
    matched_rules: list[dict] = []
    evidence: list[dict] = []
    claims: list[dict] = []  # phân tích từng câu của văn bản nhiều câu: câu nào nghi vấn, khớp nguồn hay chưa có nguồn
    warning: str | None = None
    advice: list[str] = []
    history_id: int | None = None
    similar_checks: dict | None = None  # số liệu tổng hợp về các lượt kiểm tra trước giống văn bản này
    original_text: str | None = None  # văn bản người dùng nhập, khi hệ thống đã khôi phục dấu
    school_notice: dict | None = None  # đã/chưa đối chiếu được với thông báo chính thức của trường (xem thong_bao_truong)

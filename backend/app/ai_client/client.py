"""Client gọi Dịch vụ AI qua HTTP, có timeout và chuyển lỗi thành phản hồi rõ ràng (mục 5.4.1, 5.4.3)."""
import json
import urllib.error
import urllib.request

from fastapi import HTTPException, status

from app.core.config import get_settings

TIMEOUT_GIAY = 30
KHOA_BAT_BUOC = {"risk_level", "content_type", "result_status"}
DU_LIEU_HONG = "Dịch vụ phân tích trả về dữ liệu không hợp lệ"


def phan_tich(van_ban: str) -> dict:
    url = get_settings().ai_service_url.rstrip("/") + "/ai/analyze"
    yeu_cau = urllib.request.Request(
        url,
        data=json.dumps({"text": van_ban}, ensure_ascii=False).encode("utf-8"),
        headers={"Content-Type": "application/json"},
        method="POST",
    )
    try:
        with urllib.request.urlopen(yeu_cau, timeout=TIMEOUT_GIAY) as phan_hoi:
            du_lieu = json.loads(phan_hoi.read().decode("utf-8"))
    except urllib.error.HTTPError:
        raise HTTPException(status.HTTP_502_BAD_GATEWAY, "Dịch vụ phân tích trả về lỗi")
    except (TimeoutError, urllib.error.URLError, ConnectionError):
        raise HTTPException(
            status.HTTP_503_SERVICE_UNAVAILABLE,
            "Dịch vụ phân tích đang tạm thời không khả dụng. Vui lòng thử lại sau.",
        )
    except ValueError:
        raise HTTPException(status.HTTP_502_BAD_GATEWAY, DU_LIEU_HONG)
    if not isinstance(du_lieu, dict) or not KHOA_BAT_BUOC <= set(du_lieu):
        raise HTTPException(status.HTTP_502_BAD_GATEWAY, DU_LIEU_HONG)
    return du_lieu


TIMEOUT_NAP_LUAT_GIAY = 10


def nap_lai_luat(danh_sach: list[dict]) -> dict:
    """Đẩy toàn bộ luật đang áp dụng sang Dịch vụ AI (mục 5.4.4)."""
    url = get_settings().ai_service_url.rstrip("/") + "/ai/rules/reload"
    yeu_cau = urllib.request.Request(
        url,
        data=json.dumps({"rules": danh_sach}, ensure_ascii=False).encode("utf-8"),
        headers={"Content-Type": "application/json"},
        method="POST",
    )
    try:
        with urllib.request.urlopen(yeu_cau, timeout=TIMEOUT_NAP_LUAT_GIAY) as phan_hoi:
            return json.loads(phan_hoi.read().decode("utf-8"))
    except urllib.error.HTTPError:
        raise HTTPException(status.HTTP_502_BAD_GATEWAY, "Dịch vụ phân tích từ chối danh sách luật")
    except (TimeoutError, urllib.error.URLError, ConnectionError):
        raise HTTPException(
            status.HTTP_503_SERVICE_UNAVAILABLE,
            "Dịch vụ phân tích đang tạm thời không khả dụng. Vui lòng thử lại sau.",
        )
    except ValueError:
        raise HTTPException(status.HTTP_502_BAD_GATEWAY, DU_LIEU_HONG)


def cau_hinh_nguon(bat: bool) -> dict:
    """Báo cho Dịch vụ AI biết nguồn đối chiếu cục bộ đang bật hay tắt (mục 5.4.4)."""
    url = get_settings().ai_service_url.rstrip("/") + "/ai/evidence/config"
    yeu_cau = urllib.request.Request(
        url,
        data=json.dumps({"enabled": bat}).encode("utf-8"),
        headers={"Content-Type": "application/json"},
        method="POST",
    )
    try:
        with urllib.request.urlopen(yeu_cau, timeout=TIMEOUT_NAP_LUAT_GIAY) as phan_hoi:
            return json.loads(phan_hoi.read().decode("utf-8"))
    except urllib.error.HTTPError:
        raise HTTPException(status.HTTP_502_BAD_GATEWAY, "Dịch vụ phân tích từ chối cấu hình nguồn đối chiếu")
    except (TimeoutError, urllib.error.URLError, ConnectionError):
        raise HTTPException(
            status.HTTP_503_SERVICE_UNAVAILABLE,
            "Dịch vụ phân tích đang tạm thời không khả dụng. Vui lòng thử lại sau.",
        )
    except ValueError:
        raise HTTPException(status.HTTP_502_BAD_GATEWAY, DU_LIEU_HONG)


def y_kien_phu(bat: bool | None = None) -> dict:
    """Đọc (bat=None) hoặc đặt trạng thái nhánh ý kiến phụ của Dịch vụ AI: {enabled, key_configured?}."""
    url = get_settings().ai_service_url.rstrip("/") + "/ai/gemini/config"
    if bat is None:
        yeu_cau = urllib.request.Request(url, method="GET")
    else:
        yeu_cau = urllib.request.Request(url, data=json.dumps({"enabled": bat}).encode("utf-8"),
                                         headers={"Content-Type": "application/json"}, method="POST")
    try:
        with urllib.request.urlopen(yeu_cau, timeout=TIMEOUT_NAP_LUAT_GIAY) as phan_hoi:
            return json.loads(phan_hoi.read().decode("utf-8"))
    except urllib.error.HTTPError as e:
        if e.code == status.HTTP_409_CONFLICT:
            raise HTTPException(status.HTTP_409_CONFLICT, "Chưa cấu hình khóa cho nhánh ý kiến phụ")
        raise HTTPException(status.HTTP_502_BAD_GATEWAY, "Dịch vụ phân tích từ chối cấu hình")
    except (TimeoutError, urllib.error.URLError, ConnectionError):
        raise HTTPException(status.HTTP_503_SERVICE_UNAVAILABLE,
                            "Dịch vụ phân tích đang tạm thời không khả dụng. Vui lòng thử lại sau.")
    except ValueError:
        raise HTTPException(status.HTTP_502_BAD_GATEWAY, DU_LIEU_HONG)


TIMEOUT_NAP_MO_HINH_GIAY = 180  # nạp hai mô hình PhoBERT và dựng lại chỉ mục bằng chứng có thể mất vài chục giây


def nap_mo_hinh(ten_thu_muc: str) -> dict:
    """Bảo Dịch vụ AI nạp mô hình tin giả trong thư mục models/<ten_thu_muc> (triển khai hoặc hoàn tác phiên bản)."""
    url = get_settings().ai_service_url.rstrip("/") + "/ai/model/load"
    yeu_cau = urllib.request.Request(
        url, data=json.dumps({"fake_model": ten_thu_muc}).encode("utf-8"),
        headers={"Content-Type": "application/json"}, method="POST",
    )
    try:
        with urllib.request.urlopen(yeu_cau, timeout=TIMEOUT_NAP_MO_HINH_GIAY) as phan_hoi:
            return json.loads(phan_hoi.read().decode("utf-8"))
    except urllib.error.HTTPError as e:
        if e.code == status.HTTP_404_NOT_FOUND:
            raise HTTPException(status.HTTP_409_CONFLICT, "Dịch vụ phân tích không tìm thấy thư mục mô hình của phiên bản này")
        raise HTTPException(status.HTTP_502_BAD_GATEWAY, "Dịch vụ phân tích không nạp được mô hình của phiên bản này")
    except (TimeoutError, urllib.error.URLError, ConnectionError):
        raise HTTPException(status.HTTP_503_SERVICE_UNAVAILABLE,
                            "Dịch vụ phân tích đang tạm thời không khả dụng. Vui lòng thử lại sau.")
    except ValueError:
        raise HTTPException(status.HTTP_502_BAD_GATEWAY, DU_LIEU_HONG)

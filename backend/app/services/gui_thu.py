"""Gửi thư (quên mật khẩu, xác thực email). Chưa cấu hình SMTP thì chỉ ghi nội dung thư vào nhật ký máy chủ (chế độ phát triển).

Không bao giờ trả mã trong phản hồi API: người nhận thư mới là người sở hữu địa chỉ email.
"""
import logging
import smtplib
from email.message import EmailMessage

from app.core.config import get_settings

log = logging.getLogger(__name__)


def gui(den: str, tieu_de: str, noi_dung: str) -> None:
    cfg = get_settings()
    if not cfg.smtp_host:
        log.warning("[THƯ GIẢ LẬP] Tới: %s | %s\n%s", den, tieu_de, noi_dung)
        return
    thu = EmailMessage()
    thu["From"], thu["To"], thu["Subject"] = cfg.smtp_from or cfg.smtp_user, den, tieu_de
    thu.set_content(noi_dung)
    try:
        with smtplib.SMTP(cfg.smtp_host, cfg.smtp_port, timeout=15) as s:
            s.starttls()
            if cfg.smtp_user:
                s.login(cfg.smtp_user, cfg.smtp_password)
            s.send_message(thu)
    except (smtplib.SMTPException, OSError):
        # Lỗi gửi thư không được làm lộ việc email có tồn tại hay không, nên chỉ ghi nhật ký
        log.exception("Không gửi được thư tới %s", den[:1] + "***")

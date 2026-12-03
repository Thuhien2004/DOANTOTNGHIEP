"""Hậu trường huấn luyện cho vòng học liên tục (mục 5.4.4).

Hậu trường nhận thư mục dữ liệu vào và thư mục kết quả, trả về đường dẫn mô hình ứng viên, số đo và kết luận đạt hay chưa
(theo tiêu chí Bảng 3.9.2.1, do mã huấn luyện tính). Backend chỉ điều phối, không tự huấn luyện."""
import json
import subprocess
from dataclasses import dataclass
from pathlib import Path
from typing import Protocol


class LoiHuanLuyen(Exception):
    """Hậu trường không tạo được kết quả hợp lệ."""


@dataclass
class KetQuaHuanLuyen:
    model_path: str
    evaluation: dict
    passed: bool


class HauTruong(Protocol):
    def chay(self, thu_muc_vao: Path, thu_muc_ra: Path, phien_ban_dang_chay: str | None) -> KetQuaHuanLuyen: ...


def doc_ket_qua(tep: Path) -> KetQuaHuanLuyen:
    try:
        du_lieu = json.loads(tep.read_text(encoding="utf-8"))
    except (OSError, ValueError):
        raise LoiHuanLuyen("Không đọc được ket_qua.json của tiến trình huấn luyện")
    hop_le = (
        isinstance(du_lieu, dict)
        and isinstance(du_lieu.get("model_path"), str)
        and 0 < len(du_lieu["model_path"]) <= 500
        and isinstance(du_lieu.get("evaluation"), dict)
        and isinstance(du_lieu.get("passed"), bool)
    )
    if not hop_le:
        raise LoiHuanLuyen("ket_qua.json thiếu hoặc sai các khóa model_path, evaluation, passed")
    return KetQuaHuanLuyen(du_lieu["model_path"], du_lieu["evaluation"], du_lieu["passed"])


class HauTruongTienTrinh:
    """Chạy một lệnh riêng: <lệnh> --du-lieu <thư mục vào> --dau-ra <thư mục ra> --dang-chay <mã bản đang chạy>.
    Lệnh phải ghi ket_qua.json vào thư mục ra. Không dùng shell; đường dẫn trong lệnh không được chứa khoảng trắng
    khi cấu hình dạng chuỗi."""

    def __init__(self, lenh: str | list[str], gioi_han_giay: int):
        self.lenh = lenh.split() if isinstance(lenh, str) else list(lenh)
        self.gioi_han_giay = gioi_han_giay

    def chay(self, thu_muc_vao: Path, thu_muc_ra: Path, phien_ban_dang_chay: str | None) -> KetQuaHuanLuyen:
        thu_muc_ra.mkdir(parents=True, exist_ok=True)
        tep = thu_muc_ra / "ket_qua.json"
        if tep.exists():
            tep.unlink()
        lenh = [*self.lenh, "--du-lieu", str(thu_muc_vao), "--dau-ra", str(thu_muc_ra),
                "--dang-chay", phien_ban_dang_chay or ""]
        try:
            kq = subprocess.run(lenh, capture_output=True, text=True, encoding="utf-8", errors="replace",
                                timeout=self.gioi_han_giay, check=False)
        except subprocess.TimeoutExpired:
            raise LoiHuanLuyen("Tiến trình huấn luyện vượt quá thời gian cho phép")
        except OSError as loi:
            raise LoiHuanLuyen(f"Không chạy được lệnh huấn luyện: {loi}")
        if kq.returncode != 0:
            raise LoiHuanLuyen(f"Tiến trình huấn luyện kết thúc với mã {kq.returncode}: {(kq.stderr or '')[-300:]}")
        return doc_ket_qua(tep)

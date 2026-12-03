"""Kho mô hình: nạp một lần, dùng chung cho mọi yêu cầu (mục 5.4.1)."""
import json
import threading
import time

from app.config import Settings
from app.engine.phobert import PhoBERTClassifier


class KhoMoHinh:
    def __init__(self) -> None:
        self._khoa = threading.Lock()
        self.tin_gia: PhoBERTClassifier | None = None
        self.doc_hai: PhoBERTClassifier | None = None
        self.platt_tin_gia: tuple[float, float] | None = None
        self.platt_doc_hai: tuple[float, float] | None = None
        self.tau1: float | None = None
        self.tau2: float | None = None
        self.ten_mo_hinh: str | None = None

    @property
    def da_nap(self) -> bool:
        return self.tin_gia is not None and self.doc_hai is not None

    def nap(self, settings: Settings, ten_thu_muc: str | None = None) -> dict:
        import torch

        ten_fake = ten_thu_muc or settings.fake_model_name
        ten_tox = settings.toxic_model_name
        dir_fake = settings.thu_muc_mo_hinh(ten_fake)
        dir_tox = settings.thu_muc_mo_hinh(ten_tox)
        tep_nguong = settings.thu_muc_ket_qua() / "risk_thresholds.json"
        if not dir_fake.exists() or not dir_tox.exists() or not tep_nguong.exists():
            raise FileNotFoundError("Không tìm thấy thư mục mô hình hoặc tệp ngưỡng")
        nguong = json.loads(tep_nguong.read_text(encoding="utf-8"))
        thiet_bi = settings.chon_thiet_bi()

        bat_dau = time.perf_counter()
        moi_fake = PhoBERTClassifier(str(dir_fake), thiet_bi)
        moi_tox = PhoBERTClassifier(str(dir_tox), thiet_bi)
        giay = time.perf_counter() - bat_dau

        platt_doc_hai = nguong["platt_doc_hai"]
        tep_hieu_chuan = dir_tox / "hieu_chuan.json"  # Platt riêng của mô hình độc hại này (đi kèm thư mục mô hình)
        if tep_hieu_chuan.exists():
            platt_doc_hai = json.loads(tep_hieu_chuan.read_text(encoding="utf-8"))["platt_doc_hai"]

        platt_tin_gia = nguong["platt_tin_gia"]
        tep_hieu_chuan_fake = dir_fake / "hieu_chuan.json"  # Platt riêng của mô hình tin giả này
        if tep_hieu_chuan_fake.exists():
            platt_tin_gia = json.loads(tep_hieu_chuan_fake.read_text(encoding="utf-8"))["platt_tin_gia"]

        with self._khoa:  # nạp xong mới hoán đổi, dịch vụ không bị gián đoạn
            self.tin_gia = moi_fake
            self.doc_hai = moi_tox
            self.platt_tin_gia = (float(platt_tin_gia[0]), float(platt_tin_gia[1]))
            self.platt_doc_hai = (float(platt_doc_hai[0]), float(platt_doc_hai[1]))
            self.tau1, self.tau2 = float(nguong["tau1"]), float(nguong["tau2"])
            self.ten_mo_hinh = f"{ten_fake}+{ten_tox}"

        if thiet_bi == "cuda":
            torch.cuda.empty_cache()
        vram = torch.cuda.memory_allocated() / 1e6 if thiet_bi == "cuda" else None
        return {"loaded": True, "model": self.ten_mo_hinh, "device": thiet_bi,
                "load_seconds": round(giay, 2), "vram_mb": None if vram is None else round(vram, 1)}

    def giai_phong(self) -> None:
        import torch

        with self._khoa:
            self.tin_gia = None
            self.doc_hai = None
            self.ten_mo_hinh = None
        if torch.cuda.is_available():
            torch.cuda.empty_cache()

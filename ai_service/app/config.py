"""Cấu hình Dịch vụ AI: đường dẫn mô hình và kết quả (mục 5.4.1)."""
from functools import lru_cache
from pathlib import Path

from pydantic_settings import BaseSettings, SettingsConfigDict

AI_DIR = Path(__file__).resolve().parents[1]


class Settings(BaseSettings):
    model_config = SettingsConfigDict(env_file=AI_DIR / ".env", extra="ignore", protected_namespaces=())

    model_dir: str = "../models"
    result_dir: str = "../results"
    fake_model_name: str = "deploy_fake"
    toxic_model_name: str = "deploy_toxic"
    nli_model_name: str = "vfc_nli_phobert_deploy"
    vfc_data_dir: str = "../data/raw/vifactcheck_data"
    device: str = "auto"
    tu_nap_mo_hinh: bool = True  # TU_NAP_MO_HINH=false để không tự nạp mô hình khi khởi động
    nguon_ngoai_dir: str = "../data/nguon_ngoai"  # kho bài đã thu thập từ các nguồn chính thống và kiểm chứng
    nguon_ngoai_bat: bool = True
    google_factcheck_key: str = ""  # GOOGLE_FACTCHECK_KEY trong ai_service/.env; để trống thì không dùng nguồn này
    google_factcheck_language: str = "vi"
    gemini_api_key: str = ""  # GEMINI_API_KEY trong ai_service/.env; để trống thì không có nhánh ý kiến phụ
    gemini_model: str = "gemini-3.5-flash"

    def _tuyet_doi(self, duong_dan: str) -> Path:
        p = Path(duong_dan)
        return p if p.is_absolute() else (AI_DIR / p).resolve()

    def thu_muc_mo_hinh(self, ten: str | None = None) -> Path:
        goc = self._tuyet_doi(self.model_dir)
        if ten is None:
            return goc
        dich = (goc / ten).resolve()
        if not dich.is_relative_to(goc):
            raise ValueError("Đường dẫn mô hình nằm ngoài thư mục cho phép")
        return dich

    def thu_muc_nguon_ngoai(self) -> Path:
        return self._tuyet_doi(self.nguon_ngoai_dir)

    def thu_muc_ket_qua(self) -> Path:
        return self._tuyet_doi(self.result_dir)

    def thu_muc_du_lieu_vfc(self) -> Path:
        return self._tuyet_doi(self.vfc_data_dir)

    def chon_thiet_bi(self) -> str:
        if self.device != "auto":
            return self.device
        import torch
        return "cuda" if torch.cuda.is_available() else "cpu"


@lru_cache
def get_settings() -> Settings:
    return Settings()

"""Nạp và chạy mô hình PhoBERT phân loại, mã hóa giống lúc huấn luyện (mục 4.4, 4.9.2)."""
import threading

import numpy as np

DO_DAI_TOI_DA = 256


def logit(p):
    p = np.clip(np.asarray(p, dtype=float), 1e-6, 1 - 1e-6)
    return np.log(p / (1 - p))


def platt(p, a: float, b: float):
    """Hiệu chỉnh Platt: sigmoid(a * logit(p) + b)."""
    return 1.0 / (1.0 + np.exp(-(a * logit(p) + b)))


class PhoBERTClassifier:
    def __init__(self, thu_muc: str, thiet_bi: str) -> None:
        import torch
        from transformers import AutoModelForSequenceClassification, AutoTokenizer

        self._torch = torch
        self.thiet_bi = thiet_bi
        self._khoa = threading.Lock()
        self.tok = AutoTokenizer.from_pretrained(thu_muc)
        self.model = (
            AutoModelForSequenceClassification.from_pretrained(thu_muc, dtype=torch.float32)
            .to(thiet_bi)
            .eval()
        )

    def ma_hoa(self, van_ban: str) -> list[int]:
        """[CLS] + tối đa (độ dài - 2) token đầu của văn bản đã tách từ + [SEP]."""
        from pyvi import ViTokenizer

        t = self.tok
        ids = t.encode(ViTokenizer.tokenize(str(van_ban)), add_special_tokens=False)[: DO_DAI_TOI_DA - 2]
        return [t.cls_token_id] + ids + [t.sep_token_id]

    def xac_suat(self, van_ban: str) -> np.ndarray:
        """Xác suất softmax theo từng lớp của một văn bản."""
        torch = self._torch
        x = torch.tensor([self.ma_hoa(van_ban)], dtype=torch.long, device=self.thiet_bi)
        with self._khoa, torch.no_grad():
            logits = self.model(input_ids=x, attention_mask=torch.ones_like(x)).logits
        return torch.softmax(logits.float(), dim=-1)[0].cpu().numpy()

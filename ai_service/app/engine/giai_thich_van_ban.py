"""Giải thích bằng LIME mức đơn vị cho nhánh có điểm >= tau1 (mục 4.8, 5.4.3).
Đơn vị: âm tiết (độc hại) hoặc câu (tin giả). Dùng cùng cách che và hồi quy với giai_thich.py đã đo trên ViHOS."""
import numpy as np

from app.engine.giai_thich import doan_nghi_van, don_vi_am_tiet, don_vi_cau, lime_don_vi
from app.engine.phobert import platt

K_AM_TIET = 3
K_CAU = 2
SO_MAU_LIME = 300
KICH_THUOC_LO = 32


def _xac_suat_lo(clf, texts: list[str]) -> np.ndarray:
    """Xác suất softmax của nhiều văn bản, chạy theo lô để nhanh hơn gọi từng câu."""
    torch = clf._torch
    ket = []
    for i in range(0, len(texts), KICH_THUOC_LO):
        seqs = [clf.ma_hoa(t) for t in texts[i:i + KICH_THUOC_LO]]
        do_dai = max(len(s) for s in seqs)
        ids = torch.full((len(seqs), do_dai), clf.tok.pad_token_id, dtype=torch.long)
        mask = torch.zeros((len(seqs), do_dai), dtype=torch.long)
        for j, s in enumerate(seqs):
            ids[j, : len(s)] = torch.tensor(s, dtype=torch.long)
            mask[j, : len(s)] = 1
        ids, mask = ids.to(clf.thiet_bi), mask.to(clf.thiet_bi)
        with clf._khoa, torch.no_grad():
            logits = clf.model(input_ids=ids, attention_mask=mask).logits
        ket.append(torch.softmax(logits.float(), dim=-1).cpu().numpy())
    return np.concatenate(ket, axis=0)


def giai_thich_nhanh(clf, van_ban: str, la_doc_hai: bool, platt_params: tuple[float, float]) -> dict:
    """Trả về các khoảng ký tự (start, end) của đoạn nghi vấn trong văn bản gốc."""
    if la_doc_hai:
        don_vi, k = don_vi_am_tiet(van_ban), K_AM_TIET

        def diem(texts):
            xs = _xac_suat_lo(clf, texts)
            return platt(xs[:, 1] + xs[:, 2], *platt_params)
    else:
        don_vi, k = don_vi_cau(van_ban), K_CAU

        def diem(texts):
            xs = _xac_suat_lo(clf, texts)
            return platt(xs[:, 1], *platt_params)

    if not don_vi:
        return {"spans": []}
    chu = [u for u, _, _ in don_vi]
    he_so, _ = lime_don_vi(chu, diem, so_mau=SO_MAU_LIME)
    chon = sorted(doan_nghi_van(chu, he_so, k=k))
    return {"spans": [{"start": don_vi[i][1], "end": don_vi[i][2]} for i in chon]}

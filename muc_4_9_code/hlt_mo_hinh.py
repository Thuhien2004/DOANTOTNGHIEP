"""Mục 4.9.2: huấn luyện và dự đoán PhoBERT cho học liên tục (bước 3 của Bảng 3.9.1.1).

Cấu hình giống mục 4.4 và 4.5: phobert-base-v2, tách từ pyvi, cắt 254 token đầu cộng hai token đặc biệt, AdamW tốc độ học 2e-5,
weight decay 0,01, batch 16, khởi động 10%, cắt gradient 1,0, fp16, hàm mất mát cân bằng lớp. Khác biệt duy nhất ở huấn luyện tiếp:
bắt đầu từ phiên bản đang chạy, số epoch cố định và không chọn epoch (không có tập nào ngoài tập đóng băng để chọn mà không rò rỉ).
Phiên bản mô hình lưu ở dạng fp16 và được đánh giá bằng đúng tệp đã lưu.
"""
from __future__ import annotations

import math
import os
import random
from typing import Callable, Sequence

import numpy as np

MODEL = "vinai/phobert-base-v2"
DO_DAI_TOI_DA = 256


def dat_seed(seed: int) -> None:
    import torch
    random.seed(seed); np.random.seed(seed); torch.manual_seed(seed); torch.cuda.manual_seed_all(seed)


def nap_tokenizer(duong_dan: str = MODEL):
    from transformers import AutoTokenizer
    return AutoTokenizer.from_pretrained(duong_dan)


def ma_hoa(tok, van_ban: Sequence[str], do_dai: int = DO_DAI_TOI_DA) -> list[list[int]]:
    """[CLS] + tối đa do_dai - 2 token đầu của văn bản đã tách từ + [SEP]."""
    from pyvi import ViTokenizer
    return [[tok.cls_token_id] + tok.encode(ViTokenizer.tokenize(str(s)), add_special_tokens=False)[:do_dai - 2] + [tok.sep_token_id]
            for s in van_ban]


def _gom(tok, lo):
    import torch
    m = max(len(x) for x in lo)
    ids = torch.full((len(lo), m), tok.pad_token_id, dtype=torch.long)
    att = torch.zeros((len(lo), m), dtype=torch.long)
    for i, x in enumerate(lo):
        ids[i, :len(x)] = torch.tensor(x); att[i, :len(x)] = 1
    return ids, att


def khoi_tao(so_lop: int, thiet_bi: str = "cuda"):
    """Mô hình mới từ phobert-base-v2 (dùng cho phiên bản gốc)."""
    from transformers import AutoModelForSequenceClassification
    return AutoModelForSequenceClassification.from_pretrained(MODEL, num_labels=so_lop).to(thiet_bi)


def nap(thu_muc: str, thiet_bi: str = "cuda"):
    """Nạp mô hình đã lưu (fp16 trên đĩa, nâng lên fp32 trong bộ nhớ)."""
    import torch
    from transformers import AutoModelForSequenceClassification
    return AutoModelForSequenceClassification.from_pretrained(thu_muc, torch_dtype=torch.float32).to(thiet_bi)


def luu_fp16(model, tok, thu_muc: str) -> None:
    """Lưu bản fp16 (nhỏ một nửa); mô hình đang huấn luyện không bị đổi kiểu."""
    import copy
    os.makedirs(thu_muc, exist_ok=True)
    copy.deepcopy(model).half().save_pretrained(thu_muc)
    tok.save_pretrained(thu_muc)


def du_doan(model, tok, ma: list[list[int]], thiet_bi: str = "cuda", bs: int = 128) -> np.ndarray:
    """Xác suất softmax, kích thước (số mẫu, số lớp); gom mẫu cùng độ dài cho nhanh."""
    import torch
    model.eval()
    thu_tu = np.argsort([len(x) for x in ma])
    ra = None
    with torch.no_grad():
        for s in range(0, len(thu_tu), bs):
            idx = thu_tu[s:s + bs]
            ids, att = _gom(tok, [ma[i] for i in idx])
            with torch.autocast(thiet_bi, dtype=torch.float16, enabled=thiet_bi == "cuda"):
                lo = model(input_ids=ids.to(thiet_bi), attention_mask=att.to(thiet_bi)).logits
            p = torch.softmax(lo.float(), dim=-1).cpu().numpy()
            if ra is None:
                ra = np.zeros((len(ma), p.shape[1]), dtype=np.float32)
            ra[idx] = p
    return ra


def huan_luyen(model, tok, ma: list[list[int]], nhan: Sequence[int], so_lop: int, so_epoch: int, seed: int,
               toc_do_hoc: float = 2e-5, bs: int = 16, thiet_bi: str = "cuda",
               cham_diem: Callable[[object], float] | None = None, kien_nhan: int = 2) -> dict:
    """Huấn luyện tại chỗ. Nếu có `cham_diem` (hàm nhận mô hình, trả điểm trên tập kiểm định): dừng sớm với kiên nhẫn
    `kien_nhan` và nạp lại epoch tốt nhất (như 4.4 và 4.5); nếu không: chạy đủ số epoch, giữ epoch cuối.
    Trả về {"epoch_chon", "loss", "diem"} (loss và điểm theo từng epoch)."""
    import torch
    from torch.utils.data import DataLoader
    from transformers import get_linear_schedule_with_warmup
    dat_seed(seed)
    y = np.asarray(nhan)
    dem = np.bincount(y, minlength=so_lop)
    trong_so = torch.tensor(len(y) / (so_lop * np.maximum(dem, 1)), dtype=torch.float).to(thiet_bi)
    ham_mat = torch.nn.CrossEntropyLoss(weight=trong_so)
    opt = torch.optim.AdamW(model.parameters(), lr=toc_do_hoc, weight_decay=0.01)
    so_buoc = so_epoch * math.ceil(len(y) / bs)
    sch = get_linear_schedule_with_warmup(opt, int(0.1 * so_buoc), so_buoc)
    scaler = torch.amp.GradScaler("cuda", enabled=thiet_bi == "cuda")
    g = torch.Generator(); g.manual_seed(seed)
    dl = DataLoader(list(zip(ma, y.tolist())), batch_size=bs, shuffle=True, generator=g,
                    collate_fn=lambda b: (*_gom(tok, [x[0] for x in b]), torch.tensor([x[1] for x in b])))
    tot_nhat, trang_thai_nhat, epoch_nhat, kem = -1e9, None, 0, 0
    nhat_ky = {"loss": [], "diem": []}
    for ep in range(so_epoch):
        model.train(); tong = 0.0
        for ids, att, nh in dl:
            opt.zero_grad()
            with torch.autocast(thiet_bi, dtype=torch.float16, enabled=thiet_bi == "cuda"):
                lo = model(input_ids=ids.to(thiet_bi), attention_mask=att.to(thiet_bi)).logits
            mat = ham_mat(lo.float(), nh.to(thiet_bi))
            scaler.scale(mat).backward(); scaler.unscale_(opt)
            torch.nn.utils.clip_grad_norm_(model.parameters(), 1.0)
            scaler.step(opt); scaler.update(); sch.step(); tong += mat.item()
        nhat_ky["loss"].append(tong / len(dl))
        if cham_diem is None:
            continue
        diem = float(cham_diem(model)); nhat_ky["diem"].append(diem)
        if diem > tot_nhat:
            tot_nhat, epoch_nhat, kem = diem, ep + 1, 0
            trang_thai_nhat = {k: v.detach().cpu().clone() for k, v in model.state_dict().items()}
        else:
            kem += 1
            if kem >= kien_nhan:
                break
    if cham_diem is not None:
        model.load_state_dict(trang_thai_nhat)
    nhat_ky["epoch_chon"] = epoch_nhat if cham_diem is not None else so_epoch
    return nhat_ky


class HauTruongPhoBERT:
    """Hậu trường huấn luyện dùng PhoBERT, cắm vào hlt_mo_phong.MoPhong (cùng giao diện với hậu trường giả khi kiểm thử).

    Mỗi mô hình (tin_gia: 2 lớp, doc_hai: 3 lớp) lưu ở một thư mục riêng của phiên bản."""
    SO_LOP = {"tin_gia": 2, "doc_hai": 3}

    def __init__(self, so_epoch_goc: int = 5, so_epoch_tiep: int = 2, thiet_bi: str = "cuda") -> None:
        self.tok = nap_tokenizer()
        self.so_epoch_goc, self.so_epoch_tiep, self.thiet_bi = so_epoch_goc, so_epoch_tiep, thiet_bi

    def ma_hoa(self, van_ban):
        return ma_hoa(self.tok, van_ban)

    def huan_luyen(self, mo_hinh: str, thu_muc_nguon: str | None, ma, nhan, ma_kiem_dinh, y_kiem_dinh, seed: int, thu_muc_dich: str) -> dict:
        """Phiên bản gốc (thu_muc_nguon = None): từ phobert-base-v2, dừng sớm trên tập kiểm định. Huấn luyện tiếp: từ thư mục nguồn,
        số epoch cố định, không chọn epoch. Lưu kết quả vào thu_muc_dich và trả về nhật ký huấn luyện."""
        import torch
        from hlt_danh_gia import diem_dung_som
        k = self.SO_LOP[mo_hinh]
        goc = thu_muc_nguon is None
        model = khoi_tao(k, self.thiet_bi) if goc else nap(thu_muc_nguon, self.thiet_bi)
        cham = (lambda m: diem_dung_som(mo_hinh, y_kiem_dinh, du_doan(m, self.tok, ma_kiem_dinh, self.thiet_bi))) if goc else None
        nhat_ky = huan_luyen(model, self.tok, ma, nhan, k, self.so_epoch_goc if goc else self.so_epoch_tiep, seed,
                             thiet_bi=self.thiet_bi, cham_diem=cham)
        luu_fp16(model, self.tok, thu_muc_dich)
        del model; torch.cuda.empty_cache()
        return nhat_ky

    def du_doan(self, thu_muc: str, ma) -> np.ndarray:
        import torch
        model = nap(thu_muc, self.thiet_bi)
        p = du_doan(model, self.tok, ma, self.thiet_bi)
        del model; torch.cuda.empty_cache()
        return p

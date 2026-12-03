"""Mục 4.6: giao diện đối chiếu bằng chứng (chỉ đọc), khớp Chương 3 (mục 3.4.4, Bảng 3.5.1.1, mục 3.6).

Luồng: tách văn bản thành đơn vị -> truy vấn Nguồn đối chiếu -> nếu điểm >= tau thì suy luận (nhận định, đoạn) ->
gộp thành một trong bốn trạng thái. Chỉ đọc dữ liệu từ nguồn; không ghi ngược.

Trạng thái (mục 3.6): "phù hợp", "mâu thuẫn", "không tìm thấy bằng chứng", "chưa đối chiếu được".
Ánh xạ: Supported -> phù hợp; Refuted -> mâu thuẫn; NEI hoặc điểm truy hồi < tau -> không tìm thấy bằng chứng;
lỗi nguồn hoặc lỗi mô hình -> chưa đối chiếu được.
"""
import numpy as np
import vfcutil as V

PHU_HOP, MAU_THUAN = "phù hợp", "mâu thuẫn"
KHONG_THAY, CHUA_DOI_CHIEU = "không tìm thấy bằng chứng", "chưa đối chiếu được"
NHAN_NLI = V.LABELS                         # ["Supported", "Refuted", "NEI"]
ANH_XA = {"Supported": PHU_HOP, "Refuted": MAU_THUAN, "NEI": KHONG_THAY}
MAX_TU = 62                                 # văn bản dài hơn thì tách câu (p95 độ dài nhận định trong ViFactCheck)


class NguonDoiChieu:
    """Giao diện một nguồn đối chiếu (chỉ đọc). Mỗi nguồn là một bộ chuyển đổi (tương ứng một dòng bảng sources)."""
    ten = "?"

    def tim(self, truy_van):
        """Nhận danh sách truy vấn; trả về danh sách cùng độ dài, mỗi phần tử là dict
        {"url", "doan", "diem"} (diem trong [0, 1], cao hơn là liên quan hơn) hoặc None nếu không có kết quả."""
        raise NotImplementedError


class NguonCucBo(NguonDoiChieu):
    """Chỉ mục cục bộ dựng từ ViFactCheck, truy hồi BM25 mức đoạn (vfcutil.Index)."""
    ten = "Chỉ mục cục bộ (ViFactCheck, BM25)"

    def __init__(self, index):
        self.ix = index

    def tim(self, truy_van):
        top, raw, nrm = self.ix.search(truy_van)
        return [{"url": str(self.ix.P.url.values[i]), "doan": str(self.ix.P.text.values[i]), "diem": float(n)}
                for i, n in zip(top, nrm)]


class SuyLuanNLI:
    """PhoBERT đã tinh chỉnh: (nhận định, đoạn bằng chứng) -> xác suất [Supported, Refuted, NEI].
    Mã hóa giống lúc huấn luyện (Cell 7): pyvi, [CLS] nhận định [SEP][SEP] bằng chứng [SEP], tối đa 256 token."""
    L, MAXC = 256, 128

    def __init__(self, ckpt, device=None):
        import torch
        from transformers import AutoTokenizer, AutoModelForSequenceClassification
        self.torch = torch
        self.dev = device or ("cuda" if torch.cuda.is_available() else "cpu")
        self.tok = AutoTokenizer.from_pretrained(ckpt)
        self.model = AutoModelForSequenceClassification.from_pretrained(ckpt).to(self.dev).eval()

    def _ids(self, a, b):
        from pyvi import ViTokenizer
        enc = lambda s: self.tok.encode(ViTokenizer.tokenize(str(s)), add_special_tokens=False)
        a, b = enc(a)[:self.MAXC], enc(b)
        b = b[:self.L - 4 - len(a)]
        t = self.tok
        return [t.cls_token_id] + a + [t.sep_token_id] * 2 + b + [t.sep_token_id]

    def du_doan(self, cap, bs=32):
        torch = self.torch
        ids = [self._ids(a, b) for a, b in cap]
        out = np.zeros((len(ids), 3), dtype=np.float32)
        order = np.argsort([len(x) for x in ids])
        with torch.no_grad():
            for s in range(0, len(order), bs):
                idx = order[s:s + bs]
                m = max(len(ids[i]) for i in idx)
                x = torch.full((len(idx), m), self.tok.pad_token_id, dtype=torch.long)
                att = torch.zeros((len(idx), m), dtype=torch.long)
                for r, i in enumerate(idx):
                    x[r, :len(ids[i])] = torch.tensor(ids[i]); att[r, :len(ids[i])] = 1
                lo = self.model(input_ids=x.to(self.dev), attention_mask=att.to(self.dev)).logits
                out[idx] = torch.softmax(lo.float(), dim=-1).cpu().numpy()
        return out


def tach_don_vi(van_ban):
    """Văn bản đủ ngắn: một đơn vị. Văn bản dài: mỗi câu một đơn vị (CHƯA được đánh giá riêng, xem hạn chế)."""
    van_ban = str(van_ban).strip()
    if not van_ban:
        return []
    return [van_ban] if len(van_ban.split()) <= MAX_TU else V.split_sents(van_ban)


def gop(nhan_don_vi):
    """Gộp nhãn các đơn vị: có mâu thuẫn thì mâu thuẫn; không thì có phù hợp thì phù hợp; còn lại không tìm thấy."""
    if MAU_THUAN in nhan_don_vi:
        return MAU_THUAN
    if PHU_HOP in nhan_don_vi:
        return PHU_HOP
    return KHONG_THAY


def doi_chieu(van_ban, nguon, nli, tau):
    """Trả về dict: trang_thai, bang_chung (danh sách theo đơn vị), tau, nguon, ly_do (chỉ khi chưa đối chiếu được)."""
    base = {"nguon": getattr(nguon, "ten", "?"), "tau": tau}
    try:
        don_vi = tach_don_vi(van_ban)
        if not don_vi:
            raise ValueError("văn bản rỗng")
        kq = nguon.tim(don_vi)
        if len(kq) != len(don_vi):
            raise ValueError("nguồn trả về sai số lượng kết quả")
        du = [i for i, k in enumerate(kq) if k is not None and k["diem"] >= tau]
        xs = nli.du_doan([(don_vi[i], kq[i]["doan"]) for i in du]) if du else np.zeros((0, 3))
    except Exception as e:                                   # nguồn hoặc mô hình lỗi: không suy ra gì (Bảng 3.5.1.1)
        return {**base, "trang_thai": CHUA_DOI_CHIEU, "ly_do": f"{type(e).__name__}: {e}", "bang_chung": []}

    xs_map = dict(zip(du, xs))
    bang_chung, nhan = [], []
    for i, u in enumerate(don_vi):
        k = kq[i]
        if i in xs_map:
            p = xs_map[i]; ket = NHAN_NLI[int(np.argmax(p))]; n = ANH_XA[ket]
            bang_chung.append({"don_vi": u, "nhan": n, "ket_luan_nli": ket, "url": k["url"], "doan": k["doan"],
                               "diem": round(k["diem"], 3), "xac_suat": {NHAN_NLI[j]: round(float(p[j]), 3) for j in range(3)}})
        else:
            n = KHONG_THAY
            bang_chung.append({"don_vi": u, "nhan": n, "ket_luan_nli": None, "url": None, "doan": None,
                               "diem": None if k is None else round(k["diem"], 3), "xac_suat": None})
        nhan.append(n)
    return {**base, "trang_thai": gop(nhan), "bang_chung": bang_chung}

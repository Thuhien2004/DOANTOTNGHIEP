"""Đối chiếu bằng chứng (mục 3.4.4, 3.6, 4.6, 5.4.2): truy hồi BM25 trên chỉ mục cục bộ ViFactCheck,
suy luận NLI (nhận định, đoạn) rồi gộp thành một trong bốn trạng thái. Chỉ đọc, không ghi ngược nguồn.
Chuyển từ code/doichieu.py và code/vfcutil.py, giữ nguyên cấu hình đã đo ở mục 4.6."""
import json
import logging
import pickle
import re
import threading
import time
import unicodedata
from pathlib import Path

import numpy as np

log = logging.getLogger(__name__)

PHU_HOP, MAU_THUAN = "phù hợp", "mâu thuẫn"
KHONG_THAY, CHUA_DOI_CHIEU = "không tìm thấy bằng chứng", "chưa đối chiếu được"
NHAN_NLI = ["Supported", "Refuted", "NEI"]
ANH_XA = {"Supported": PHU_HOP, "Refuted": MAU_THUAN, "NEI": KHONG_THAY}
MAX_TU = 62  # văn bản dài hơn thì tách câu (p95 độ dài nhận định trong ViFactCheck)
# Cổng "có thể kiểm chứng": câu quá ngắn (lời chửi, câu cảm thán) hay chỉ trùng vài từ thường gặp với đoạn nguồn thì không phải một khẳng định để đối chiếu.
# BM25 chuẩn hóa theo truy vấn nên câu 2-3 từ dễ đạt ngưỡng; nếu không chặn thì NLI có thể gán "mâu thuẫn" với một bài hoàn toàn không liên quan.
TU_TOI_THIEU_DOI_CHIEU = 5
TU_CHUNG_TOI_THIEU = 2
TU_DUNG = frozenset("và là của có không được cho với này những các một trong đã sẽ mày tao tôi bạn anh em ông bà nó ấy thì mà nhưng như cũng để khi ra vào lên xuống rất quá đi nữa hơn nhiều còn ở từ đến hay hoặc cái con thằng đồ".split())


def _tu_noi_dung(van_ban: str) -> set[str]:
    return {w for w in re.findall(r"\w+", _chuan(van_ban)) if w not in TU_DUNG}


def co_the_doi_chieu(don_vi: str, doan_nguon: str) -> bool:
    """Đơn vị đủ dài và chia sẻ ít nhất TU_CHUNG_TOI_THIEU từ nội dung (không tính từ thông dụng, đại từ) với đoạn nguồn."""
    if len(str(don_vi).split()) < TU_TOI_THIEU_DOI_CHIEU:
        return False
    return len(_tu_noi_dung(don_vi) & _tu_noi_dung(doan_nguon)) >= TU_CHUNG_TOI_THIEU
W, STRIDE = 3, 1  # đoạn = 3 câu liên tiếp, bước 1 câu
K1, B = 0.9, 0.5


def _chuan(van_ban: str) -> str:
    return re.sub(r"\s+", " ", unicodedata.normalize("NFC", str(van_ban))).strip().lower()


def _tach_cau(van_ban: str) -> list[str]:
    return [x for x in re.split(r"(?<=[.!?])\s+", str(van_ban)) if x.strip()]


def _cua_so(ngu_canh: str) -> list[str]:
    cau = _tach_cau(ngu_canh)
    if len(cau) <= W:
        return [" ".join(cau)]
    return [" ".join(cau[i:i + W]) for i in range(0, len(cau) - W + 1, STRIDE)]


def _tach_tu(van_ban: str) -> str:
    from pyvi import ViTokenizer

    return " ".join(w for w in ViTokenizer.tokenize(_chuan(van_ban)).split() if re.search(r"\w", w))


def _cau_tron_ven(van_ban: str) -> list[str]:
    """Các câu đã chuẩn hóa, bỏ dấu kết câu, để so khớp nguyên văn."""
    return [c for c in (x.strip(" .!?…") for x in _tach_cau(_chuan(van_ban))) if c]


def la_trich_nguyen_van(don_vi: str, doan_nguon: str) -> bool:
    """Mọi câu của đơn vị đều trùng TRỌN VẸN một câu trong đoạn nguồn (không tính hoa thường, khoảng trắng, dấu kết câu).
    So cả câu chứ không so chuỗi con: "Tin đồn rằng X là sai" không làm cho "X" được coi là trích nguyên văn."""
    cau_nguon = set(_cau_tron_ven(doan_nguon))
    cau = _cau_tron_ven(don_vi)
    return bool(cau) and all(c in cau_nguon for c in cau)


class ChiMucBM25Chung:
    """BM25 mức đoạn: lớp cơ sở dùng chung cho chỉ mục ViFactCheck và chỉ mục nguồn ngoài (cùng K1, B đã đo)."""

    ten = "?"
    url: np.ndarray
    text: np.ndarray

    def _xay_bm25(self, da_tach: list[str]) -> None:
        import scipy.sparse as sp
        from sklearn.feature_extraction.text import CountVectorizer

        self.cv = CountVectorizer(tokenizer=str.split, token_pattern=None, lowercase=False)
        X = self.cv.fit_transform(da_tach).tocsr().astype(np.float32)
        dl = np.asarray(X.sum(1)).ravel()
        avgdl = dl.mean()
        df = np.asarray((X > 0).sum(0)).ravel()
        N = X.shape[0]
        self.idf = np.log(1 + (N - df + 0.5) / (df + 0.5)).astype(np.float32)
        c = X.tocoo()
        w = self.idf[c.col] * c.data * (K1 + 1) / (c.data + K1 * (1 - B + B * dl[c.row] / avgdl))
        self.Wt = sp.csr_matrix((w.astype(np.float32), (c.row, c.col)), shape=X.shape).T.tocsr()

    def _chon_top(self, S: np.ndarray, toi_da: np.ndarray) -> np.ndarray:
        """Chỉ số đoạn được chọn cho mỗi truy vấn (mặc định: đoạn điểm cao nhất)."""
        return S.argmax(1)

    def tim(self, truy_van: list[str]) -> list[dict]:
        """Với mỗi truy vấn: đoạn hạng 1 và điểm chuẩn hóa theo mức tối đa của truy vấn, trong [0, 1]."""
        Q = self.cv.transform([_tach_tu(q) for q in truy_van])
        Q.data[:] = 1
        S = (Q @ self.Wt).toarray()
        toi_da = np.asarray(Q @ (self.idf * (K1 + 1))).ravel()
        top = self._chon_top(S, toi_da)
        tho = S[np.arange(len(S)), top]
        chuan = tho / np.maximum(toi_da, 1e-9)
        return [{"url": str(self.url[i]), "doan": str(self.text[i]), "diem": float(d)}
                for i, d in zip(top, chuan)]


class ChiMucBM25(ChiMucBM25Chung):
    """Chỉ mục BM25 mức đoạn dựng từ ba tệp CSV của ViFactCheck (cột Url, Context).
    Dùng lại bộ đệm tách từ results/vfc_passages_tok_W3S1.pkl nếu có (thứ tự đoạn phải khớp)."""

    def __init__(self, thu_muc_du_lieu: Path, thu_muc_ket_qua: Path) -> None:
        import pandas as pd

        tep =[thu_muc_du_lieu / f"{t}.csv" for t in ("train", "dev", "test")]
        thieu = [t.name for t in tep if not t.exists()]
        if thieu:
            raise FileNotFoundError("Thiếu tệp dữ liệu ViFactCheck: " + ", ".join(thieu))
        tat_ca = pd.concat([pd.read_csv(t, usecols=["Url", "Context"]) for t in tep], ignore_index=True)
        bai = tat_ca.drop_duplicates("Url")[["Url", "Context"]].sort_values("Url").reset_index(drop=True)
        dong = [(u, i, p) for u, c in zip(bai.Url, bai.Context) for i, p in enumerate(_cua_so(c))]
        P = pd.DataFrame(dong, columns=["url", "j", "text"])

        bo_dem = thu_muc_ket_qua / f"vfc_passages_tok_W{W}S{STRIDE}.pkl"
        if bo_dem.exists():
            with open(bo_dem, "rb") as f:
                da_tach = pickle.load(f)
            if len(da_tach) != len(P):
                raise ValueError("Bộ đệm tách từ không khớp số đoạn; dữ liệu ViFactCheck khác với lúc đo")
        else:
            da_tach = [_tach_tu(t) for t in P.text]
            try:
                with open(bo_dem, "wb") as f:
                    pickle.dump(da_tach, f)
            except OSError:
                log.warning("Không ghi được bộ đệm tách từ", exc_info=True)

        self.url = P.url.values
        self.text = P.text.values
        self.so_doan = len(P)
        self._xay_bm25(da_tach)

    ten = "Chỉ mục cục bộ (ViFactCheck, BM25)"


class SuyLuanNLI:
    """PhoBERT đã tinh chỉnh: (nhận định, đoạn bằng chứng) -> xác suất [Supported, Refuted, NEI].
    Mã hóa giống lúc huấn luyện: pyvi, [CLS] nhận định [SEP][SEP] bằng chứng [SEP], tối đa 256 token."""

    L, MAXC = 256, 128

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

    def _ma_hoa(self, a: str, b: str) -> list[int]:
        from pyvi import ViTokenizer

        def enc(s):
            return self.tok.encode(ViTokenizer.tokenize(str(s)), add_special_tokens=False)

        a, b = enc(a)[:self.MAXC], enc(b)
        b = b[:self.L - 4 - len(a)]
        t = self.tok
        return [t.cls_token_id] + a + [t.sep_token_id] * 2 + b + [t.sep_token_id]

    def du_doan(self, cap: list[tuple[str, str]], bs: int = 32) -> np.ndarray:
        torch = self._torch
        ids = [self._ma_hoa(a, b) for a, b in cap]
        out = np.zeros((len(ids), 3), dtype=np.float32)
        thu_tu = np.argsort([len(x) for x in ids])
        with self._khoa, torch.no_grad():
            for s in range(0, len(thu_tu), bs):
                idx = thu_tu[s:s + bs]
                m = max(len(ids[i]) for i in idx)
                x = torch.full((len(idx), m), self.tok.pad_token_id, dtype=torch.long)
                att = torch.zeros((len(idx), m), dtype=torch.long)
                for r, i in enumerate(idx):
                    x[r, :len(ids[i])] = torch.tensor(ids[i])
                    att[r, :len(ids[i])] = 1
                lo = self.model(input_ids=x.to(self.thiet_bi), attention_mask=att.to(self.thiet_bi)).logits
                out[idx] = torch.softmax(lo.float(), dim=-1).cpu().numpy()
        return out


def tach_don_vi(van_ban: str) -> list[str]:
    """Văn bản đủ ngắn: một đơn vị. Văn bản dài: mỗi câu một đơn vị (chưa được đánh giá riêng)."""
    van_ban = str(van_ban).strip()
    if not van_ban:
        return []
    return [van_ban] if len(van_ban.split()) <= MAX_TU else _tach_cau(van_ban)


def gop(nhan_don_vi: list[str]) -> str:
    """Có mâu thuẫn thì mâu thuẫn; không thì có phù hợp thì phù hợp; còn lại không tìm thấy bằng chứng."""
    if MAU_THUAN in nhan_don_vi:
        return MAU_THUAN
    if PHU_HOP in nhan_don_vi:
        return PHU_HOP
    return KHONG_THAY


def doi_chieu(van_ban: str, nguon, nli, tau: float) -> dict:
    """Trả về dict: trang_thai, bang_chung (theo đơn vị), tau, nguon, ly_do (chỉ khi chưa đối chiếu được)."""
    return doi_chieu_cac_don_vi(None, nguon, nli, tau, van_ban)


def doi_chieu_cac_don_vi(don_vi: list[str] | None, nguon, nli, tau: float, van_ban: str = "") -> dict:
    """Như doi_chieu nhưng nhận sẵn danh sách đơn vị (ví dụ từng câu khẳng định); don_vi = None thì tách từ `van_ban`."""
    co_ban = {"nguon": getattr(nguon, "ten", "?"), "tau": tau}
    try:
        if don_vi is None:
            don_vi = tach_don_vi(van_ban)
        if not don_vi:
            raise ValueError("văn bản rỗng")
        kq = nguon.tim(don_vi)
        if len(kq) != len(don_vi):
            raise ValueError("nguồn trả về sai số lượng kết quả")
        du = [i for i, k in enumerate(kq) if k is not None and k["diem"] >= tau and co_the_doi_chieu(don_vi[i], k["doan"])]
        xs = nli.du_doan([(don_vi[i], kq[i]["doan"]) for i in du]) if du else np.zeros((0, 3))
    except Exception as loi:  # nguồn hoặc mô hình lỗi: không suy ra gì (Bảng 3.5.1.1)
        log.warning("Đối chiếu bằng chứng lỗi", exc_info=True)
        return {**co_ban, "trang_thai": CHUA_DOI_CHIEU, "ly_do": type(loi).__name__, "bang_chung": []}

    xs_map = dict(zip(du, xs))
    bang_chung, nhan = [], []
    for i, u in enumerate(don_vi):
        k = kq[i]
        if i in xs_map:
            p = xs_map[i]
            ket = NHAN_NLI[int(np.argmax(p))]
            n = ANH_XA[ket]
            # Mô hình NLI có lúc gán "mâu thuẫn" cho chính câu chép từ bài nguồn; câu trùng nguyên văn thì không thể mâu thuẫn với nguồn đó.
            nguyen_van = n == MAU_THUAN and la_trich_nguyen_van(u, k["doan"])
            if nguyen_van:
                n = PHU_HOP
            bang_chung.append({"don_vi": u, "nhan": n, "ket_luan_nli": ket, "trich_nguyen_van": nguyen_van,
                               "url": k["url"], "doan": k["doan"],
                               "diem": round(k["diem"], 3),
                               "xac_suat": {NHAN_NLI[j]: round(float(p[j]), 3) for j in range(3)}})
        else:
            n = KHONG_THAY
            bang_chung.append({"don_vi": u, "nhan": n, "ket_luan_nli": None, "url": None, "doan": None,
                               "diem": None if k is None else round(k["diem"], 3), "xac_suat": None})
        nhan.append(n)
    return {**co_ban, "trang_thai": gop(nhan), "bang_chung": bang_chung}


class KhoBangChung:
    """Giữ chỉ mục BM25 và mô hình NLI, nạp một lần, dùng chung cho mọi yêu cầu."""

    def __init__(self) -> None:
        self._khoa = threading.Lock()
        self.nguon = None  # ChiMucBM25, hoặc NguonGop khi có thêm nguồn chính thống
        self.vfc: ChiMucBM25 | None = None
        self.kiem_chung = None  # ChiMucNgoai các bài kiểm chứng (chỉ hiển thị)
        self.chinh_thong = None  # ChiMucNgoai các bài chính thống (để gắn nhãn nguồn cho bằng chứng)
        self.nli: SuyLuanNLI | None = None
        self.tau: float | None = None
        self.so_bai_ngoai = {"CHINH_THONG": 0, "KIEM_CHUNG": 0}

    @property
    def da_nap(self) -> bool:
        return self.nguon is not None and self.nli is not None

    def nap(self, settings) -> dict:
        thu_muc_nli = settings.thu_muc_mo_hinh(settings.nli_model_name)
        tep_tau = settings.thu_muc_ket_qua() / "vfc_not_found_threshold.json"
        if not thu_muc_nli.exists() or not tep_tau.exists():
            raise FileNotFoundError("Không tìm thấy mô hình NLI hoặc tệp ngưỡng")
        tau = float(json.loads(tep_tau.read_text(encoding="utf-8"))["tau"])

        bat_dau = time.perf_counter()
        chi_muc = ChiMucBM25(settings.thu_muc_du_lieu_vfc(), settings.thu_muc_ket_qua())
        nli = SuyLuanNLI(str(thu_muc_nli), settings.chon_thiet_bi())
        giay = time.perf_counter() - bat_dau

        with self._khoa:  # nạp xong mới hoán đổi
            self.vfc, self.nli, self.tau = chi_muc, nli, tau
        ngoai = self.nap_nguon_ngoai(settings)
        return {"loaded": True, "passages": chi_muc.so_doan, "tau": tau, "load_seconds": round(giay, 2), **ngoai}

    def nap_nguon_ngoai(self, settings) -> dict:
        """Dựng lại chỉ mục từ kho bài đã thu thập (không nạp lại mô hình). Lỗi thì giữ ViFactCheck như cũ."""
        from app.engine import nguon_ngoai

        if self.vfc is None:
            raise RuntimeError("Chưa nạp chỉ mục ViFactCheck")
        chinh_thong = kiem_chung = None
        if settings.nguon_ngoai_bat:
            try:
                chinh_thong, kiem_chung = nguon_ngoai.dung_chi_muc(settings.thu_muc_nguon_ngoai() / "corpus.jsonl")
            except Exception:
                log.exception("Không dựng được chỉ mục nguồn ngoài; chỉ dùng ViFactCheck")
                chinh_thong = kiem_chung = None
        if chinh_thong is not None:
            chinh_thong.nguong_uu_tien = self.tau  # nguồn ưu tiên chỉ thắng khi đã đạt ngưỡng "có bằng chứng"
        nguon = nguon_ngoai.NguonGop([self.vfc, chinh_thong]) if chinh_thong else self.vfc
        with self._khoa:
            self.nguon, self.kiem_chung, self.chinh_thong = nguon, kiem_chung, chinh_thong
            self.so_bai_ngoai = {"CHINH_THONG": chinh_thong.so_bai if chinh_thong else 0,
                                 "KIEM_CHUNG": kiem_chung.so_bai if kiem_chung else 0}
        return {"external_articles": dict(self.so_bai_ngoai)}

    def ten_nguon(self, url: str) -> str | None:
        """Tên nguồn (ví dụ Trường ĐH Kỹ thuật Công nghiệp Thái Nguyên) nếu địa chỉ thuộc kho bài chính thống đã thu thập."""
        with self._khoa:
            ct = self.chinh_thong
        m = ct.meta.get(url) if ct is not None else None
        return (m[1] or None) if m else None

    def tim_kiem_chung(self, van_ban: str) -> list[dict]:
        with self._khoa:
            kc = self.kiem_chung
        return kc.tim_kiem_chung(van_ban) if kc is not None else []

    def doi_chieu(self, van_ban: str) -> dict:
        with self._khoa:
            nguon, nli, tau = self.nguon, self.nli, self.tau
        if nguon is None or nli is None:
            return {"nguon": "?", "tau": tau, "trang_thai": CHUA_DOI_CHIEU, "ly_do": "chua_nap", "bang_chung": []}
        return doi_chieu(van_ban, nguon, nli, tau)

    def doi_chieu_cac_cau(self, cau: list[str]) -> dict:
        """Đối chiếu riêng từng câu (mỗi câu một đơn vị), kết quả `bang_chung` cùng thứ tự với `cau`."""
        with self._khoa:
            nguon, nli, tau = self.nguon, self.nli, self.tau
        if nguon is None or nli is None:
            return {"nguon": "?", "tau": tau, "trang_thai": CHUA_DOI_CHIEU, "ly_do": "chua_nap", "bang_chung": []}
        return doi_chieu_cac_don_vi(list(cau), nguon, nli, tau)

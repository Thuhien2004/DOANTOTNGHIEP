"""Tiện ích mục 4.6 (đối chiếu bằng chứng): kho đoạn, BM25, đáp án mức đoạn, bootstrap theo bài.
Cấu hình khớp Cell 5: đoạn = 3 câu liên tiếp, bước 1 câu; tách từ pyvi; BM25 k1 = 0,9, b = 0,5."""
import os, re, pickle, unicodedata
import numpy as np, pandas as pd, scipy.sparse as sp
from sklearn.feature_extraction.text import CountVectorizer
from sklearn.metrics import f1_score, confusion_matrix

BASE = os.environ.get("DOAN_BASE", "/content/drive/MyDrive/DOANTOTNGHIEP")
RAW = f"{BASE}/data/raw/vifactcheck_data"
RES = f"{BASE}/results"
W, STRIDE, GOLD_COV = 3, 1, 0.5
K1, B = 0.9, 0.5
LABELS = ["Supported", "Refuted", "NEI"]          # nhãn 0, 1, 2 (theo thẻ dữ liệu)


def norm(s):
    return re.sub(r"\s+", " ", unicodedata.normalize("NFC", str(s))).strip().lower()


def split_sents(t):
    return [x for x in re.split(r"(?<=[.!?])\s+", str(t)) if x.strip()]


def windows(ctx):
    s = split_sents(ctx)
    if len(s) <= W:
        return [" ".join(s)]
    return [" ".join(s[i:i + W]) for i in range(0, len(s) - W + 1, STRIDE)]


def tok(t):
    from pyvi import ViTokenizer
    return " ".join(w for w in ViTokenizer.tokenize(norm(t)).split() if re.search(r"\w", w))


def grams(t, n=4):
    w = norm(t).split(); n = min(n, max(len(w), 1))
    return {" ".join(w[i:i + n]) for i in range(max(len(w) - n + 1, 0))}


def cover(evidence, passage):
    """Tỷ lệ cụm 4 từ của Evidence có trong đoạn."""
    ge = grams(evidence)
    return len(ge & grams(passage)) / max(len(ge), 1)


def load_splits():
    return {k: pd.read_csv(f"{RAW}/{k}.csv") for k in ["train", "dev", "test"]}


class Index:
    """Chỉ mục BM25 mức đoạn. Dựng giống hệt Cell 5 (cùng thứ tự đoạn nên dùng lại được bộ đệm)."""

    def __init__(self, splits, k1=K1, b=B):
        ALL = pd.concat(list(splits.values()), ignore_index=True)
        art = ALL.drop_duplicates("Url")[["Url", "Context"]].sort_values("Url").reset_index(drop=True)
        rows = [(u, i, p) for u, c in zip(art.Url, art.Context) for i, p in enumerate(windows(c))]
        P = pd.DataFrame(rows, columns=["url", "j", "text"])
        self.starts = P.reset_index().groupby("url", sort=False)["index"].min().values
        self.url2a = {u: a for a, u in enumerate(P.url.drop_duplicates())}
        P["a"] = P.url.map(self.url2a)
        cache = f"{RES}/vfc_passages_tok_W{W}S{STRIDE}.pkl"
        if os.path.exists(cache):
            P["tok"] = pickle.load(open(cache, "rb"))
            assert len(P["tok"]) == len(P), "Bộ đệm không khớp số đoạn"
        else:
            os.makedirs(RES, exist_ok=True)
            P["tok"] = [tok(t) for t in P.text]
            pickle.dump(list(P.tok), open(cache, "wb"))
        self.P = P
        self.cv = CountVectorizer(tokenizer=str.split, token_pattern=None, lowercase=False)
        X = self.cv.fit_transform(P.tok).tocsr().astype(np.float32)
        dl = np.asarray(X.sum(1)).ravel(); avgdl = dl.mean()
        df = np.asarray((X > 0).sum(0)).ravel(); N = X.shape[0]
        self.idf = np.log(1 + (N - df + 0.5) / (df + 0.5)).astype(np.float32)
        c = X.tocoo()
        w = self.idf[c.col] * c.data * (k1 + 1) / (c.data + k1 * (1 - b + b * dl[c.row] / avgdl))
        self.Wt = sp.csr_matrix((w.astype(np.float32), (c.row, c.col)), shape=X.shape).T.tocsr()
        self.k1 = k1

    def search(self, queries, exclude_urls=None):
        """Trả về (chỉ số đoạn hạng 1, điểm thô, điểm chuẩn hóa theo mức tối đa của truy vấn).
        exclude_urls: danh sách Url (mỗi truy vấn một Url) bị loại khỏi kết quả của truy vấn đó."""
        Q = self.cv.transform([tok(q) for q in queries]); Q.data[:] = 1
        S = (Q @ self.Wt).toarray()
        qmax = np.asarray(Q @ (self.idf * (self.k1 + 1))).ravel()
        if exclude_urls is not None:
            for i, u in enumerate(exclude_urls):
                a = self.url2a[u]
                lo = self.starts[a]; hi = self.starts[a + 1] if a + 1 < len(self.starts) else S.shape[1]
                S[i, lo:hi] = 0.0
        top = S.argmax(1); raw = S[np.arange(len(S)), top]
        return top, raw, raw / np.maximum(qmax, 1e-9)


def macro_f1(y, p):
    return f1_score(y, p, labels=[0, 1, 2], average="macro", zero_division=0)


def per_class_f1(y, p):
    return f1_score(y, p, labels=[0, 1, 2], average=None, zero_division=0)


def cluster_boot(fn, y, p, urls, B=1000, seed=0):
    """Giá trị fn(y, p) và KTC 95% bootstrap theo bài (nhận định cùng bài không độc lập)."""
    y = np.asarray(y); p = np.asarray(p)
    u, inv = np.unique(np.asarray(urls), return_inverse=True)
    groups = [np.where(inv == g)[0] for g in range(len(u))]
    rng = np.random.default_rng(seed); vals = []
    for _ in range(B):
        idx = np.concatenate([groups[g] for g in rng.integers(0, len(u), len(u))])
        vals.append(fn(y[idx], p[idx]))
    vals = np.array(vals)
    return fn(y, p), np.percentile(vals, 2.5, axis=0), np.percentile(vals, 97.5, axis=0)

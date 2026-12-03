
import numpy as np
from sklearn.metrics import (f1_score, precision_score, recall_score,
                             precision_recall_fscore_support, average_precision_score)
from evalutil import ece   # ECE nhị phân đã dùng ở mục 4.4

LABELS = [0, 1, 2]                          # 0 bình thường, 1 xúc phạm, 2 thù ghét
GRID = np.round(np.arange(0.01, 1.0, 0.01), 2)
SHOW3 = ["macro_f1_3", "f1_xuc_pham", "f1_thu_ghet", "recall_tox", "precision_tox", "pr_auc", "ece"]
SHOWB = ["macro_f1_bin", "recall_tox", "precision_tox", "pr_auc", "ece"]

def p_toxic(P):
    """Điểm độc hại pT = P(xúc phạm) + P(thù ghét)."""
    return np.asarray(P)[:, 1:].sum(axis=1)

def best_thr_bin(y_bin, p):
    """Ngưỡng của pT tối đa hóa Macro-F1 nhị phân (chỉ gọi với dữ liệu dev)."""
    y_bin = np.asarray(y_bin); p = np.asarray(p)
    scores = [f1_score(y_bin, (p >= t).astype(int), average="macro") for t in GRID]
    return float(GRID[int(np.argmax(scores))])

def metrics_bin(y_bin, p, thr):
    y_bin = np.asarray(y_bin); p = np.asarray(p)
    pred = (p >= thr).astype(int)
    return {
        "macro_f1_bin": f1_score(y_bin, pred, average="macro", zero_division=0),
        "recall_tox": recall_score(y_bin, pred, zero_division=0),
        "precision_tox": precision_score(y_bin, pred, zero_division=0),
        "pr_auc": average_precision_score(y_bin, p),
        "ece": ece(y_bin, p),
    }

def metrics3(y, P, thr):
    y = np.asarray(y); P = np.asarray(P)
    _, rc, f1, _ = precision_recall_fscore_support(y, P.argmax(axis=1), labels=LABELS, zero_division=0)
    out = {"macro_f1_3": float(f1.mean()), "f1_xuc_pham": float(f1[1]), "f1_thu_ghet": float(f1[2]),
           "recall_xuc_pham": float(rc[1]), "recall_thu_ghet": float(rc[2])}
    out.update(metrics_bin((y > 0).astype(int), p_toxic(P), thr))
    return out

def bootstrap(fn, y, S, B=1000, seed=0):
    """Khoảng tin cậy 95% theo bootstrap. fn(y_mẫu, S_mẫu) trả về dict độ đo."""
    y = np.asarray(y); S = np.asarray(S)
    rng = np.random.default_rng(seed); n = len(y); acc = {}
    for _ in range(B):
        i = rng.integers(0, n, n)
        if (y[i] > 0).sum() == 0:
            continue
        for k, v in fn(y[i], S[i]).items():
            acc.setdefault(k, []).append(v)
    return {k: (float(np.percentile(v, 2.5)), float(np.percentile(v, 97.5))) for k, v in acc.items()}

def _row(name, thr, m, ci, keys):
    row = {"setting": name, "thr": round(thr, 2)}
    for k in keys:
        row[k] = f"{m[k]:.3f} [{ci[k][0]:.3f}-{ci[k][1]:.3f}]"
    return row

def report3(name, y, P, thr):
    """Báo cáo 3 lớp (ViHSD): Macro-F1, F1 từng lớp nguy cơ, độ đo nhị phân của pT."""
    fn = lambda ys, Ps: metrics3(ys, Ps, thr)
    return _row(name, thr, fn(y, P), bootstrap(fn, y, P), SHOW3)

def report_bin(name, y_bin, p, thr):
    """Báo cáo nhị phân (ViCTSD ngoài miền)."""
    fn = lambda ys, ps: metrics_bin(ys, ps, thr)
    return _row(name, thr, fn(y_bin, p), bootstrap(fn, y_bin, p), SHOWB)

def _core(y, P):
    return (f1_score(y, P.argmax(axis=1), labels=LABELS, average="macro", zero_division=0),
            average_precision_score((y > 0).astype(int), p_toxic(P)))

def paired_delta(y, Pa, Pb, B=2000, seed=0):
    """Hiệu (a - b) của Macro-F1 3 lớp và PR-AUC(pT) trên cùng mẫu bootstrap."""
    y = np.asarray(y); Pa = np.asarray(Pa); Pb = np.asarray(Pb)
    rng = np.random.default_rng(seed); n = len(y); d = [[], []]
    for _ in range(B):
        i = rng.integers(0, n, n)
        if (y[i] > 0).sum() == 0:
            continue
        a, b = _core(y[i], Pa[i]), _core(y[i], Pb[i])
        for j in range(2):
            d[j].append(a[j] - b[j])
    return {k: (float(np.mean(v)), float(np.percentile(v, 2.5)), float(np.percentile(v, 97.5)))
            for k, v in zip(["macro_f1_3", "pr_auc"], d)}

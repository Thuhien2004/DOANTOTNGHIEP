
import numpy as np
from sklearn.metrics import f1_score, recall_score, precision_score, average_precision_score

def ece(y, p, bins=10):
    y = np.asarray(y); p = np.asarray(p)
    pred = (p >= 0.5).astype(int)
    conf = np.where(p >= 0.5, p, 1 - p)
    acc = (pred == y).astype(float)
    idx = np.minimum(((conf - 0.5) / 0.5 * bins).astype(int), bins - 1)
    e = 0.0
    for b in range(bins):
        m = idx == b
        if m.any():
            e += m.mean() * abs(acc[m].mean() - conf[m].mean())
    return e

def metrics(y, p, thr):
    y = np.asarray(y); pred = (np.asarray(p) >= thr).astype(int)
    return {
        "macro_f1": f1_score(y, pred, average="macro"),
        "recall_1": recall_score(y, pred, pos_label=1, zero_division=0),
        "precision_1": precision_score(y, pred, pos_label=1, zero_division=0),
        "pr_auc": average_precision_score(y, p),
        "ece": ece(y, p),
    }

def best_thr(y, p):
    grid = np.arange(0.05, 0.951, 0.01)
    scores = [f1_score(y, (np.asarray(p) >= t).astype(int), average="macro") for t in grid]
    return float(grid[int(np.argmax(scores))])

def bootstrap(y, p, thr, B=1000, seed=0):
    y = np.asarray(y); p = np.asarray(p)
    rng = np.random.default_rng(seed)
    out = {k: [] for k in ["macro_f1", "recall_1", "precision_1", "pr_auc", "ece"]}
    n = len(y)
    for _ in range(B):
        i = rng.integers(0, n, n)
        if y[i].sum() == 0:
            continue
        m = metrics(y[i], p[i], thr)
        for k in out:
            out[k].append(m[k])
    return {k: (float(np.percentile(v, 2.5)), float(np.percentile(v, 97.5))) for k, v in out.items()}

def report(name, y, p, thr):
    m = metrics(y, p, thr); ci = bootstrap(y, p, thr)
    row = {"setting": name, "thr": round(thr, 2)}
    for k in m:
        row[k] = f"{m[k]:.3f} [{ci[k][0]:.3f}-{ci[k][1]:.3f}]"
    return row

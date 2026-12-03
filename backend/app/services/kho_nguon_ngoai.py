"""Thống kê kho bài đối chiếu đã thu thập (data/nguon_ngoai/corpus.jsonl) để quản trị viên xem có những nguồn nào, bao nhiêu bài, cập nhật khi nào.
Chỉ đọc; số liệu lấy thẳng từ tệp nên luôn khớp với kho mà Dịch vụ AI nạp (sau lần nạp lại gần nhất)."""
import json
import threading
import urllib.parse
from collections import Counter, defaultdict
from pathlib import Path

TEP_MAC_DINH = Path(__file__).resolve().parents[3] / "data" / "nguon_ngoai" / "corpus.jsonl"
LOAI = ("CHINH_THONG", "KIEM_CHUNG")
_khoa = threading.Lock()
_nho: dict = {"tep": None, "mtime": None, "kq": None}


def _doc(tep: Path) -> dict:
    nhom: dict[str, dict] = defaultdict(lambda: {"count": 0, "last": "", "hosts": Counter(), "name": "", "kind": ""})
    tong = Counter()
    if tep.exists():
        for dong in tep.read_text(encoding="utf-8").splitlines():
            try:
                b = json.loads(dong)
                if b["loai"] not in LOAI:
                    continue
                n = nhom[b.get("source_id") or "khac"]
            except (ValueError, KeyError, TypeError):
                continue
            n["count"] += 1
            n["name"] = b.get("source_name") or n["name"] or b.get("source_id") or "Khác"
            n["kind"] = b["loai"]
            n["last"] = max(n["last"], str(b.get("fetched_at") or ""))
            host = urllib.parse.urlsplit(str(b.get("url") or "")).hostname
            if host:
                n["hosts"][host] += 1
            tong[b["loai"]] += 1
    items = [{"source_id": k, "name": v["name"], "host": v["hosts"].most_common(1)[0][0] if v["hosts"] else None,
              "kind": v["kind"], "count": v["count"], "last_fetched": v["last"] or None} for k, v in nhom.items()]
    items.sort(key=lambda x: (x["kind"] != "CHINH_THONG", -x["count"]))
    return {"items": items, "total": {k: tong.get(k, 0) for k in LOAI}}


def thong_ke(tep: Path | None = None) -> dict:
    """Có đệm theo thời điểm sửa tệp để mỗi lần mở trang không phải đọc lại hàng nghìn dòng."""
    tep = tep or TEP_MAC_DINH
    try:
        mt = tep.stat().st_mtime
    except OSError:
        mt = None
    with _khoa:
        if _nho["tep"] == tep and _nho["mtime"] == mt and _nho["kq"] is not None:
            return _nho["kq"]
    kq = _doc(tep)
    with _khoa:
        _nho.update(tep=tep, mtime=mt, kq=kq)
    return kq

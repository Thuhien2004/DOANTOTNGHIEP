"""Nguồn bổ sung: Google Fact Check Tools API (chỉ đọc). Kết quả chỉ được hiển thị thêm làm bằng chứng,
không đổi mức rủi ro và không qua bước suy luận NLI (nhận xét của nguồn là chữ tự do, không phải ba nhãn)."""
import json
import urllib.parse
import urllib.request

URL = "https://factchecktools.googleapis.com/v1alpha1/claims:search"
DO_DAI_TRUY_VAN = 200
DO_DAI_TRICH_DAN = 300


def _cat_truy_van(van_ban: str) -> str:
    q = " ".join(str(van_ban).split())
    if len(q) <= DO_DAI_TRUY_VAN:
        return q
    return q[:DO_DAI_TRUY_VAN].rsplit(" ", 1)[0] or q[:DO_DAI_TRUY_VAN]


def tim(van_ban: str, khoa: str, ngon_ngu: str = "vi", toi_da: int = 3, han_cho: float = 5.0) -> list[dict[str, str]]:
    """Trả danh sách {source, snippet}; rỗng nếu không có bài kiểm chứng. Lỗi mạng hoặc HTTP thì ném ngoại lệ."""
    tham_so = urllib.parse.urlencode({"query": _cat_truy_van(van_ban), "languageCode": ngon_ngu,
                                      "pageSize": toi_da, "key": khoa})
    with urllib.request.urlopen(f"{URL}?{tham_so}", timeout=han_cho) as ph:
        du_lieu = json.loads(ph.read().decode("utf-8"))
    ket_qua: list[dict[str, str]] = []
    for yc in du_lieu.get("claims", []) or []:
        for dg in yc.get("claimReview", []) or []:
            url = dg.get("url")
            if not url:
                continue
            ben = (dg.get("publisher") or {}).get("name") or (dg.get("publisher") or {}).get("site") or ""
            nhan = dg.get("textualRating") or ""
            noi_dung = yc.get("text") or dg.get("title") or ""
            mo_ta = f"[Google Fact Check] {ben}: {nhan} - {noi_dung}".strip()
            ket_qua.append({"source": url, "snippet": mo_ta[:DO_DAI_TRICH_DAN]})
            if len(ket_qua) >= toi_da:
                return ket_qua
    return ket_qua

"""Phân tích từng câu khẳng định của văn bản nhiều câu (ví dụ tin về trường nửa thật nửa giả).

Mô hình chấm cả đoạn một lần nên câu bịa bị các câu thật xung quanh pha loãng, và phần đối chiếu gộp "có một câu phù hợp thì cả đoạn phù hợp".
Module này chấm và đối chiếu RIÊNG từng câu rồi trả về danh sách `claims` cho giao diện, và gộp điểm theo cách A2 (đã đo trên 150 đoạn nửa thật nửa giả
và 915 bài báo chính thống, xem scripts/do_gop_diem_tung_cau.py): câu có điểm cao chỉ nâng điểm tin giả của cả đoạn khi điểm cả đoạn đã đạt tau1,
nên bài báo dài không bị báo nhầm thêm chỉ vì một câu nhiễu.
"""
import logging

from app.engine.bang_chung import CHUA_DOI_CHIEU, MAU_THUAN, PHU_HOP, _tach_cau
from app.engine.phobert import platt

log = logging.getLogger(__name__)
TU_TOI_THIEU = 5  # câu ngắn hơn không đủ nội dung để chấm riêng
SO_CAU_TOI_DA = 20
SO_CAU_DOI_CHIEU_TOI_DA = 10  # đối chiếu bằng chứng tốn hơn chấm điểm nên giới hạn thấp hơn
DO_DAI_TRICH_DAN = 300
MUC = ("LOW", "MEDIUM", "HIGH")


def cac_cau_co_vi_tri(van_ban: str) -> list[dict]:
    """[{start, end, text}] theo vị trí trong văn bản gốc; bỏ câu quá ngắn; tối đa SO_CAU_TOI_DA câu đầu."""
    ra, con_tro = [], 0
    for c in _tach_cau(van_ban):
        c = c.strip()
        dau = van_ban.find(c, con_tro)
        if dau < 0:
            continue
        con_tro = dau + len(c)
        if len(c.split()) >= TU_TOI_THIEU:
            ra.append({"start": dau, "end": dau + len(c), "text": c})
    return ra[:SO_CAU_TOI_DA]


def gop_diem_tin_gia(p_doan: float | None, diem_cau: list[float | None], tau1: float) -> float | None:
    """Cách A2: câu cao nhất chỉ nâng điểm cả đoạn khi điểm cả đoạn đã đạt tau1; ngược lại giữ điểm cả đoạn."""
    hop_le = [d for d in diem_cau if d is not None]
    if p_doan is None or not hop_le or p_doan < tau1:
        return p_doan
    return max(p_doan, max(hop_le))


def muc_theo_diem(p: float | None, tau1: float, tau2: float) -> str | None:
    if p is None:
        return None
    return MUC[0] if p < tau1 else (MUC[1] if p < tau2 else MUC[2])


def trang_thai_cau(muc: str | None, nhan_bang_chung: str | None) -> tuple[str, str | None]:
    """(trạng thái, mức sau khi xét bằng chứng). Trạng thái: CONTRADICTED | SUSPECT | SUPPORTED | UNVERIFIED.
    Bằng chứng mâu thuẫn nâng một mức (như mức chung của hệ thống); bằng chứng phù hợp không hạ mức."""
    if nhan_bang_chung == MAU_THUAN:
        return "CONTRADICTED", MUC[min(MUC.index(muc or MUC[0]) + 1, 2)]
    if muc == MUC[2] or (muc == MUC[1] and nhan_bang_chung != PHU_HOP):
        return "SUSPECT", muc
    if nhan_bang_chung == PHU_HOP:
        return "SUPPORTED", muc
    return "UNVERIFIED", muc


def phan_tich_tung_cau(kho, kho_bc, van_ban: str, doi_chieu_bat: bool = True, bang_chung_san: list[dict] | None = None) -> dict | None:
    """None nếu văn bản chỉ có một câu đủ dài (không có gì để tách). Ngược lại {claims, diem_cau, diem_cao_nhat}.
    bang_chung_san: các mục `bang_chung` đã có từ đối chiếu cả đoạn (văn bản dài vốn đã được đối chiếu theo từng câu): dùng lại, không tính lại."""
    cau = cac_cau_co_vi_tri(van_ban)
    if len(cau) < 2:
        return None

    diem = []
    for c in cau:
        try:
            tho = float(kho.tin_gia.xac_suat(c["text"])[1])
            diem.append(float(platt(tho, *kho.platt_tin_gia)))
        except Exception:
            log.exception("Lỗi khi chấm điểm tin giả cho một câu")
            diem.append(None)

    nhan, bang_chung = [None] * len(cau), [None] * len(cau)
    san = {str(b["don_vi"]).strip(): b for b in (bang_chung_san or []) if b.get("don_vi")}
    for i, c in enumerate(cau):
        if c["text"] in san:
            nhan[i], bang_chung[i] = san[c["text"]]["nhan"], san[c["text"]]
    chua = [i for i in range(min(len(cau), SO_CAU_DOI_CHIEU_TOI_DA)) if bang_chung[i] is None]
    ham = getattr(kho_bc, "doi_chieu_cac_cau", None)
    if chua and doi_chieu_bat and kho_bc is not None and getattr(kho_bc, "da_nap", False) and ham is not None:
        try:
            ket = ham([cau[i]["text"] for i in chua])
            if ket["trang_thai"] != CHUA_DOI_CHIEU and len(ket["bang_chung"]) == len(chua):
                for i, b in zip(chua, ket["bang_chung"], strict=True):
                    nhan[i], bang_chung[i] = b["nhan"], b
        except Exception:
            log.exception("Lỗi khi đối chiếu bằng chứng từng câu")

    ten_nguon = getattr(kho_bc, "ten_nguon", None)
    claims = []
    for c, d, n, b in zip(cau, diem, nhan, bang_chung, strict=True):
        muc = muc_theo_diem(d, kho.tau1, kho.tau2)
        trang_thai, muc_cuoi = trang_thai_cau(muc, n)
        bc = {"label": n or CHUA_DOI_CHIEU, "source": None, "snippet": None, "source_name": None}
        if b is not None and b.get("url") and n in (PHU_HOP, MAU_THUAN):  # chỉ dẫn nguồn khi NLI kết luận được; "không đủ thông tin" thì không hiện bài không liên quan
            bc.update(source=b["url"], snippet=(b.get("doan") or "")[:DO_DAI_TRICH_DAN],
                      source_name=ten_nguon(b["url"]) if callable(ten_nguon) else None)
        claims.append({"start": c["start"], "end": c["end"], "text": c["text"], "p_fake": None if d is None else round(d, 4),
                       "level": muc_cuoi, "status": trang_thai, "evidence": bc})
    hop_le = [d for d in diem if d is not None]
    return {"claims": claims, "diem_cau": diem, "diem_cao_nhat": max(hop_le) if hop_le else None}


def tom_tat(claims: list[dict]) -> str:
    """Một câu tóm tắt cho phần giải thích, ví dụ: Phân tích từng câu (4 câu): 2 câu nghi vấn, 1 câu khớp nguồn, 1 câu chưa có nguồn đối chiếu."""
    dem = {k: sum(1 for c in claims if c["status"] == k) for k in ("CONTRADICTED", "SUSPECT", "SUPPORTED", "UNVERIFIED")}
    phan = []
    if dem["CONTRADICTED"]:
        phan.append(f"{dem['CONTRADICTED']} câu mâu thuẫn với nguồn")
    if dem["SUSPECT"]:
        phan.append(f"{dem['SUSPECT']} câu nghi vấn")
    if dem["SUPPORTED"]:
        phan.append(f"{dem['SUPPORTED']} câu khớp nguồn")
    if dem["UNVERIFIED"]:
        phan.append(f"{dem['UNVERIFIED']} câu chưa có nguồn đối chiếu")
    return f"Phân tích từng câu ({len(claims)} câu): " + ", ".join(phan) + "."


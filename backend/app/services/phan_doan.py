"""Chia bài dài thành các đoạn để phân tích riêng rồi gộp kết quả (đoạn rủi ro nhất quyết định kết quả chung)."""
import re

TOI_DA_MOI_DOAN = 4000  # Dịch vụ AI chỉ nhận tối đa 5.000 ký tự mỗi lần
TOI_DA_SO_DOAN = 6
MUC = {None: -1, "LOW": 0, "MEDIUM": 1, "HIGH": 2}
SO_BANG_CHUNG_TOI_DA = 5
SO_CAU_TOI_DA = 40  # tổng số câu khẳng định trả về cho cả bài
RANH_GIOI = re.compile(r"\n+|(?<=[.!?])\s+")


def chia_doan(van_ban: str, toi_da: int = TOI_DA_MOI_DOAN) -> list[tuple[int, int]]:
    """Các khoảng [bắt đầu, kết thúc) phủ kín văn bản, mỗi đoạn <= toi_da, ưu tiên cắt ở xuống dòng hoặc cuối câu."""
    khoang, dau, n = [], 0, len(van_ban)
    while dau < n:
        cuoi = min(n, dau + toi_da)
        if cuoi < n:
            ranh = [m.end() for m in RANH_GIOI.finditer(van_ban, dau + toi_da // 2, cuoi)]
            cuoi = ranh[-1] if ranh else cuoi
        khoang.append((dau, cuoi))
        dau = cuoi
    return khoang


def _loai(cac_loai: set[str]) -> str:
    if "BOTH" in cac_loai or {"FAKE_NEWS", "TOXIC"} <= cac_loai:
        return "BOTH"
    return next(iter(cac_loai & {"FAKE_NEWS", "TOXIC"}), "NONE")


def gop(ket_qua: list[dict], khoang: list[tuple[int, int]]) -> dict:
    """Gộp kết quả các đoạn thành một kết quả có cùng cấu trúc với kết quả của Dịch vụ AI."""
    co_diem = [i for i, k in enumerate(ket_qua) if k["risk_level"] is not None]
    if not co_diem:
        return {**ket_qua[0], "details": {**(ket_qua[0].get("details") or {}), "so_doan": len(ket_qua)}}
    nang_nhat = max(co_diem, key=lambda i: MUC[ket_qua[i]["risk_level"]])
    trang_thai = "INCOMPLETE" if any(k["result_status"] != "COMPLETE" for k in ket_qua) else "COMPLETE"
    spans, luat, bang_chung, thieu, cau = [], {}, [], [], []
    for (dau, _), k in zip(khoang, ket_qua, strict=True):
        cau += [{**c, "start": c["start"] + dau, "end": c["end"] + dau} for c in k.get("claims", [])]
        spans += [{**s, "start": s["start"] + dau, "end": s["end"] + dau} for s in k.get("spans", [])]
        for r in k.get("matched_rules", []):
            luat.setdefault(r["code"], r)
        for b in k.get("evidence", []):
            if all(b.get("source") != x.get("source") for x in bang_chung):
                bang_chung.append(b)
        thieu += [t for t in (k.get("details") or {}).get("ly_do_thieu", []) if t not in thieu]
    dau, cuoi = khoang[nang_nhat]
    chi_tiet = dict(ket_qua[nang_nhat].get("details") or {})
    chi_tiet["ly_do_thieu"] = thieu
    chi_tiet["so_doan"] = len(ket_qua)
    chi_tiet["cac_doan"] = [
        {"start": a, "end": b, "risk_level": k["risk_level"], "content_type": k["content_type"]}
        for (a, b), k in zip(khoang, ket_qua, strict=True)
    ]
    giai_thich = ket_qua[nang_nhat].get("explanation") or ""
    ghi_chu = f"Bài dài được chia thành {len(ket_qua)} đoạn; đoạn có rủi ro cao nhất bắt đầu ở ký tự {dau + 1}."
    return {
        "risk_level": ket_qua[nang_nhat]["risk_level"],
        "content_type": _loai({k["content_type"] for k in ket_qua if k["risk_level"] in ("MEDIUM", "HIGH")}),
        "result_status": trang_thai,
        "details": chi_tiet,
        "spans": sorted(spans, key=lambda s: s["start"]),
        "explanation": f"{giai_thich} {ghi_chu}".strip(),
        "matched_rules": list(luat.values()),
        "evidence": bang_chung[:SO_BANG_CHUNG_TOI_DA],
        "claims": cau[:SO_CAU_TOI_DA],
    }

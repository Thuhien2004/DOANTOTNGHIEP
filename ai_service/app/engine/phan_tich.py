"""Pipeline phân tích (mục 3.5.1, 3.6, 5.4.2, 5.4.3): hai nhánh tin giả và độc hại, luật mẫu, đối chiếu
bằng chứng, gộp bằng Noisy-OR; giải thích bằng LIME cho nhánh có điểm >= tau1, chỉ khi mức Trung bình hoặc Cao.
Một nhánh lỗi thì bị bỏ khỏi Noisy-OR và kết quả chưa đầy đủ; mọi nhánh lỗi và không luật khớp thì chưa thể đánh giá.
Kết quả COMPLETE khi hai nhánh, luật mẫu và đối chiếu bằng chứng đều chạy được."""
import logging

from app.engine.bang_chung import KHONG_THAY, PHU_HOP, KhoBangChung
from app.engine.chen_noi_dung import tim_cau_chen_them
from app.engine.giai_thich_van_ban import giai_thich_nhanh
from app.engine.kho import KhoMoHinh
from app.engine.luat import KhoLuat
from app.engine.phobert import platt
from app.engine.rui_ro import CA_HAI, CHUA_DC, DOC_HAI, KHONG, MAU_THUAN, TIN_GIA, xac_dinh_muc
from app.engine.tung_cau import gop_diem_tin_gia, phan_tich_tung_cau, tom_tat

log = logging.getLogger(__name__)
MUC_EN = {"Thấp": "LOW", "Trung bình": "MEDIUM", "Cao": "HIGH"}
LOAI_EN = {TIN_GIA: "FAKE_NEWS", DOC_HAI: "TOXIC", CA_HAI: "BOTH", KHONG: "NONE"}
MUC_CAN_GIAI_THICH = {"Trung bình", "Cao"}
SO_BANG_CHUNG_TOI_DA = 3
DO_DAI_TRICH_DAN = 300


def _nhanh_tin_gia(kho: KhoMoHinh, van_ban: str) -> tuple[float, float]:
    tho = float(kho.tin_gia.xac_suat(van_ban)[1])
    return tho, float(platt(tho, *kho.platt_tin_gia))


def _nhanh_doc_hai(kho: KhoMoHinh, van_ban: str) -> tuple[float, float]:
    xs = kho.doc_hai.xac_suat(van_ban)
    tho = float(xs[1] + xs[2])  # pT = P(xúc phạm) + P(thù ghét), như p_toxic trong evalutil3
    return tho, float(platt(tho, *kho.platt_doc_hai))


def _chay(ten: str, ham, kho: KhoMoHinh, van_ban: str):
    """Trả (điểm thô, điểm hiệu chỉnh, trạng thái); nhánh lỗi thì (None, None, 'loi')."""
    try:
        tho, hieu_chinh = ham(kho, van_ban)
        return tho, hieu_chinh, "ok"
    except Exception:
        log.exception("Nhánh %s bị lỗi", ten)
        return None, None, "loi"


def phan_tich(kho: KhoMoHinh, van_ban: str, kho_luat: KhoLuat | None = None,
              kho_bc: KhoBangChung | None = None, nguon_bat: bool | None = True, y_kien_phu=None) -> dict:
    if not kho.da_nap:
        return {"risk_level": None, "content_type": "NONE", "result_status": "UNASSESSED",
                "details": {"ly_do": "mo_hinh_chua_nap"}, "spans": [], "explanation": None,
                "matched_rules": [], "evidence": []}

    p_f_raw, p_f, tt_f = _chay("tin_gia", _nhanh_tin_gia, kho, van_ban)
    p_t_raw, p_t, tt_t = _chay("doc_hai", _nhanh_doc_hai, kho, van_ban)

    luat_khop, tt_luat = [], "chua_nap"
    if kho_luat is not None and kho_luat.da_nap:
        try:
            luat_khop, tt_luat = kho_luat.khop(van_ban), "ok"
        except Exception:
            log.exception("Lỗi khi khớp luật mẫu")
            tt_luat = "loi"

    if p_f is None and p_t is None and not luat_khop:
        return {"risk_level": None, "content_type": "NONE", "result_status": "UNASSESSED",
                "details": {"ly_do": "tat_ca_nhanh_loi",
                            "branches": {"fake_news": tt_f, "toxic": tt_t, "rules": tt_luat}},
                "spans": [], "explanation": None, "matched_rules": [], "evidence": []}

    # Đối chiếu bằng chứng: chưa nạp hoặc lỗi thì "chưa đối chiếu được", không suy ra đúng hay sai.
    ket_bc, doi_chieu = None, CHUA_DC
    if nguon_bat is None:
        tt_bc = "chua_cau_hinh"
    elif not nguon_bat:
        tt_bc = "tat"
    elif kho_bc is not None and kho_bc.da_nap:
        ket_bc = kho_bc.doi_chieu(van_ban)
        doi_chieu = ket_bc["trang_thai"]
        tt_bc = "loi" if doi_chieu == CHUA_DC else "ok"
    else:
        tt_bc = "chua_nap"

    # Văn bản nhiều câu: chấm và đối chiếu riêng từng câu; câu cao nhất nâng điểm tin giả của cả đoạn khi cả đoạn đã đạt tau1 (cách A2)
    tung_cau, p_f_doan = None, p_f
    if tt_f == "ok":
        try:
            san = ket_bc["bang_chung"] if ket_bc is not None and len(ket_bc["bang_chung"]) > 1 else None
            tung_cau = phan_tich_tung_cau(kho, kho_bc, van_ban, bool(nguon_bat), san)
        except Exception:
            log.exception("Lỗi khi phân tích từng câu; giữ kết quả theo cả đoạn")
        if tung_cau is not None:
            p_f = gop_diem_tin_gia(p_f, tung_cau["diem_cau"], kho.tau1)

    luat_cho_muc = [{"ma": l["ma"], "loai": l["loai"], "muc_toi_thieu": l["muc_toi_thieu"]} for l in luat_khop]
    kq = xac_dinh_muc(p_f, p_t, doi_chieu, luat_cho_muc, kho.tau1, kho.tau2)

    # Bài có phần khớp nguồn chính thống nhưng kèm một câu nêu thay đổi quyền lợi/tiền bạc không có nguồn nào xác nhận: nâng lên Trung bình
    chen = tim_cau_chen_them(tung_cau["claims"]) if tung_cau is not None else []
    if chen:
        for i in chen:
            tung_cau["claims"][i]["status"], tung_cau["claims"][i]["level"] = "SUSPECT", "MEDIUM"
        if kq["muc"] == "Thấp":
            kq["muc"], kq["loai"] = "Trung bình", TIN_GIA

    # Nhánh phụ (mặc định tắt): chỉ hỏi khi kết quả đang Thấp và bài chưa được nguồn chính thống xác nhận toàn bộ; chỉ nâng Thấp lên Trung bình
    y_kien, lai_do_y_kien = None, None
    da_xac_nhan = doi_chieu == PHU_HOP or (tung_cau is not None and all(c["status"] == "SUPPORTED" for c in tung_cau["claims"]))
    if y_kien_phu is not None and kq["muc"] == "Thấp" and not da_xac_nhan:
        y_kien = y_kien_phu.hoi(van_ban)
        if y_kien is not None and y_kien.get("risk") == "HIGH":
            kq["muc"], kq["loai"] = "Trung bình", TIN_GIA
            lai_do_y_kien = str(y_kien.get("reason") or "").strip()[:400]

    ly_do_thieu = list(kq["ly_do_thieu"])
    if tt_luat != "ok":
        ly_do_thieu.append("khớp luật mẫu")

    spans_lime, nhan, trang_thai_gt = [], [], "khong_chay"
    if kq["muc"] in MUC_CAN_GIAI_THICH and kq["loai"] != KHONG:
        try:
            if p_t is not None and p_t >= kho.tau1:
                spans_lime += giai_thich_nhanh(kho.doc_hai, van_ban, True, kho.platt_doc_hai)["spans"]
                nhan.append("nội dung độc hại")
            if p_f is not None and p_f >= kho.tau1:
                spans_lime += giai_thich_nhanh(kho.tin_gia, van_ban, False, kho.platt_tin_gia)["spans"]
                nhan.append("tin giả")
            trang_thai_gt = "ok"
        except Exception:
            log.exception("Lỗi khi giải thích bằng LIME")
            spans_lime, nhan, trang_thai_gt = [], [], "loi"

    spans_luat = [s for l in luat_khop for s in l["spans"]]
    spans = sorted(spans_lime + spans_luat, key=lambda s: s["start"])

    evidence = []
    if ket_bc is not None:
        co_url = [b for b in ket_bc["bang_chung"] if b.get("url") and b["nhan"] in (PHU_HOP, MAU_THUAN)]  # chỉ bằng chứng NLI kết luận được
        for b in sorted(co_url, key=lambda b: b["nhan"] != MAU_THUAN)[:SO_BANG_CHUNG_TOI_DA]:
            evidence.append({"source": b["url"], "snippet": b["doan"][:DO_DAI_TRICH_DAN]})

    cau = []
    if spans_lime:
        cau.append(f"Các đoạn được tô là phần làm tăng điểm {' và '.join(nhan)} của mô hình.")
    if chen:
        cau.append("Bài có câu khớp nguồn chính thống, nhưng " + (f"{len(chen)} câu khác" if len(chen) > 1 else "một câu khác")
                   + " nêu thay đổi về quyền lợi, nghĩa vụ hoặc tiền bạc mà không nguồn nào xác nhận. Đây là dấu hiệu thường gặp của "
                   "tin nửa thật nửa giả, hãy kiểm tra lại câu được đánh dấu với nguồn chính thức của trường hoặc cơ quan.")
    if lai_do_y_kien:
        cau.append(lai_do_y_kien)
    if luat_khop:
        cau.append("Văn bản khớp luật mẫu: " + ", ".join(l["ma"] for l in luat_khop) + ".")
    if doi_chieu == MAU_THUAN:
        cau.append("Đối chiếu bằng chứng cho kết quả: mâu thuẫn.")
    elif tung_cau is not None:
        cau.append(tom_tat(tung_cau["claims"]))  # nhiều câu: nói rõ từng loại thay vì "phù hợp" chung cho cả đoạn
    elif doi_chieu == PHU_HOP:
        cau.append("Đối chiếu bằng chứng cho kết quả: phù hợp.")
    elif doi_chieu == KHONG_THAY:
        cau.append("Không tìm thấy bằng chứng để đối chiếu.")

    return {
        "risk_level": MUC_EN[kq["muc"]],
        "content_type": LOAI_EN[kq["loai"]],
        "result_status": "INCOMPLETE" if ly_do_thieu else "COMPLETE",
        "details": {
            "model": kho.ten_mo_hinh,
            "p_fake_raw": p_f_raw,
            "p_fake": p_f,
            "p_fake_doan": p_f_doan,
            "p_fake_cau_cao_nhat": None if tung_cau is None else tung_cau["diem_cao_nhat"],
            "p_toxic_raw": p_t_raw,
            "p_toxic": p_t,
            "p_combined": kq["p"],
            "tau1": kho.tau1,
            "tau2": kho.tau2,
            "doi_chieu": {"trang_thai": doi_chieu,
                          "nguon": None if ket_bc is None else ket_bc.get("nguon"),
                          "tau": None if ket_bc is None else ket_bc.get("tau"),
                          "ly_do": None if ket_bc is None else ket_bc.get("ly_do")},
            "cau_chen_them": chen,
            "y_kien_ngoai": None if y_kien is None else y_kien.get("risk"),
            "ly_do_thieu": ly_do_thieu,
            "branches": {"fake_news": tt_f, "toxic": tt_t, "rules": tt_luat,
                         "explain": trang_thai_gt, "evidence": tt_bc},
        },
        "spans": spans,
        "explanation": " ".join(cau) or None,
        "matched_rules": [{"code": l["ma"], "content": l["noi_dung"]} for l in luat_khop],
        "evidence": evidence,
        "claims": [] if tung_cau is None else tung_cau["claims"],
    }

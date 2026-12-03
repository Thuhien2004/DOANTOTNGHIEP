"""Nguồn đối chiếu ngoài: đọc kho bài, chỉ mục chính thống/kiểm chứng, gộp nguồn, nạp lại, hiển thị bài kiểm chứng."""
import json

import pytest
from app import main
from app.config import Settings
from app.engine import nguon_ngoai as ng
from app.engine.bang_chung import KhoBangChung
from fastapi.testclient import TestClient

BAI = [
    {"url": "https://bao.vn/luat-nuoi-con-nuoi", "title": "Quốc hội thông qua Luật Nuôi con nuôi sửa đổi",
     "text": "Luật Nuôi con nuôi sửa đổi được thông qua với đa số đại biểu tán thành. Luật quy định điều kiện nuôi con nuôi.",
     "source_id": "bao", "source_name": "Báo A", "loai": "CHINH_THONG"},
    {"url": "https://tingia.vn/vac-xin", "title": "Bác bỏ tin vắc xin cúm gây vô sinh",
     "text": "Thông tin vắc xin cúm mùa gây vô sinh vĩnh viễn là sai sự thật. Bộ Y tế khẳng định vắc xin an toàn.",
     "source_id": "tingia", "source_name": "Trung tâm xử lý tin giả", "loai": "KIEM_CHUNG"},
    {"url": "https://tingia.vn/hiv", "title": "Bác tin nhiều cán bộ nhiễm HIV",
     "text": "Tin đồn nhiều cán bộ nhiễm HIV sau khi mua dâm là bịa đặt, cơ quan chức năng đã xác minh.",
     "source_id": "tingia", "source_name": "Trung tâm xử lý tin giả", "loai": "KIEM_CHUNG"},
]


@pytest.fixture
def tep(tmp_path):
    p = tmp_path / "corpus.jsonl"
    dong = [json.dumps(b, ensure_ascii=False) for b in BAI]
    p.write_text("\n".join([*dong, "{hỏng", '{"url": "x"}', json.dumps({**BAI[0], "loai": "LA"})]), encoding="utf-8")
    return p


def test_doc_kho_bo_qua_dong_hong_va_loai_la(tep, tmp_path):
    assert len(ng.doc_kho(tep)) == 3
    assert ng.doc_kho(tmp_path / "khong-co.jsonl") == []


def test_dung_chi_muc_tach_theo_loai(tep):
    chinh_thong, kiem_chung = ng.dung_chi_muc(tep)
    assert chinh_thong.so_bai == 1 and kiem_chung.so_bai == 2


def test_dung_chi_muc_rong(tmp_path):
    assert ng.dung_chi_muc(tmp_path / "khong-co.jsonl") == (None, None)


def test_truy_hoi_dung_bai(tep):
    chinh_thong, _ = ng.dung_chi_muc(tep)
    h = chinh_thong.tim(["Quốc hội thông qua Luật Nuôi con nuôi sửa đổi với đa số tán thành"])[0]
    assert h["url"] == "https://bao.vn/luat-nuoi-con-nuoi" and h["diem"] > 0.5


def test_tim_kiem_chung_co_nguon_va_dung_bai(tep):
    _, kc = ng.dung_chi_muc(tep)
    kq = kc.tim_kiem_chung("Vắc xin cúm mùa gây vô sinh vĩnh viễn ở phần lớn người tiêm")
    assert kq and kq[0]["source"] == "https://tingia.vn/vac-xin"
    assert kq[0]["snippet"].startswith("[Trung tâm xử lý tin giả]")
    assert all(len(k["snippet"]) <= ng.DO_DAI_TRICH_DAN for k in kq)


def test_tim_kiem_chung_khong_lien_quan_thi_rong(tep):
    _, kc = ng.dung_chi_muc(tep)
    assert kc.tim_kiem_chung("Giá vàng hôm nay tăng mạnh tại thị trường trong nước") == []
    assert kc.tim_kiem_chung("   ") == []


def test_nguon_gop_lay_diem_cao_nhat(tep):
    chinh_thong, kiem_chung = ng.dung_chi_muc(tep)
    gop = ng.NguonGop([kiem_chung, chinh_thong])
    kq = gop.tim(["Quốc hội thông qua Luật Nuôi con nuôi sửa đổi", "Vắc xin cúm gây vô sinh"])
    assert kq[0]["url"] == "https://bao.vn/luat-nuoi-con-nuoi"
    assert kq[1]["url"] == "https://tingia.vn/vac-xin"
    assert "+" in gop.ten


def test_kho_nap_nguon_ngoai_va_tat_bang_co(tep, tmp_path):
    chinh_thong, _ = ng.dung_chi_muc(tep)
    kho = KhoBangChung()
    kho.vfc = chinh_thong  # thay thế cho chỉ mục ViFactCheck (cùng giao diện)
    cfg = Settings(nguon_ngoai_dir=str(tmp_path))
    (tmp_path / "corpus.jsonl").write_text(tep.read_text(encoding="utf-8"), encoding="utf-8")
    assert kho.nap_nguon_ngoai(cfg) == {"external_articles": {"CHINH_THONG": 1, "KIEM_CHUNG": 2}}
    assert isinstance(kho.nguon, ng.NguonGop) and kho.tim_kiem_chung("Vắc xin cúm gây vô sinh vĩnh viễn")
    tat = Settings(nguon_ngoai_dir=str(tmp_path), nguon_ngoai_bat=False)
    assert kho.nap_nguon_ngoai(tat)["external_articles"] == {"CHINH_THONG": 0, "KIEM_CHUNG": 0}
    assert kho.nguon is chinh_thong and kho.tim_kiem_chung("Vắc xin cúm gây vô sinh vĩnh viễn") == []


def test_kho_hong_khong_lam_mat_vfc(tmp_path):
    (tmp_path / "corpus.jsonl").write_bytes(b"\xff\xfe\x00 khong phai utf-8")
    kho = KhoBangChung()
    kho.vfc = object()
    assert kho.nap_nguon_ngoai(Settings(nguon_ngoai_dir=str(tmp_path)))["external_articles"] == {"CHINH_THONG": 0, "KIEM_CHUNG": 0}
    assert kho.nguon is kho.vfc


def test_them_kiem_chung_vao_ket_qua(monkeypatch):
    monkeypatch.setattr(main.kho_bc, "tim_kiem_chung",
                        lambda vb: [{"source": "https://tingia.vn/a", "snippet": "[TT] bác bỏ", "diem": 0.9}])
    kq = {"result_status": "COMPLETE", "evidence": [{"source": "x", "snippet": "y"}], "details": {}}
    main._them_kiem_chung(kq, "văn bản")
    assert [e["source"] for e in kq["evidence"]] == ["x", "https://tingia.vn/a"]
    assert kq["evidence"][1].keys() == {"source", "snippet"} and kq["details"]["kiem_chung_ngoai"] == "ok"


def test_them_kiem_chung_bo_qua_khi_nguon_tat_hoac_chua_danh_gia_va_khong_vo_khi_loi(monkeypatch):
    def loi(vb):
        raise RuntimeError("hỏng")

    monkeypatch.setattr(main.kho_bc, "tim_kiem_chung", loi)
    chua = {"result_status": "UNASSESSED", "evidence": [], "details": {}}
    main._them_kiem_chung(chua, "vb")
    assert chua["evidence"] == [] and "kiem_chung_ngoai" not in chua["details"]
    kq = {"result_status": "COMPLETE", "evidence": [], "details": {}}
    main._them_kiem_chung(kq, "vb")
    assert kq["evidence"] == [] and kq["details"]["kiem_chung_ngoai"] == "loi"
    main.cau_hinh_nguon["bat"] = False
    try:
        tat = {"result_status": "COMPLETE", "evidence": [], "details": {}}
        main._them_kiem_chung(tat, "vb")
        assert "kiem_chung_ngoai" not in tat["details"]
    finally:
        main.cau_hinh_nguon["bat"] = None


def test_gop_tieu_de_moi_dong_la_mot_ranh_gioi_cau():
    assert ng._gop_tieu_de("Lịch tuần", "Thứ 2 | Họp\nThứ 3 | Nghỉ lễ.") == "Lịch tuần. Thứ 2 | Họp. Thứ 3 | Nghỉ lễ."
    assert ng._gop_tieu_de("Thông báo A", "Thông báo A (mục Học phí). Nội dung nằm trong tệp đính kèm.") == \
        "Thông báo A (mục Học phí). Nội dung nằm trong tệp đính kèm."  # văn bản đã bắt đầu bằng tiêu đề: không lặp
    assert ng._gop_tieu_de("", "Chỉ có nội dung") == "Chỉ có nội dung."


def test_truy_hoi_dung_hang_lich_cua_truong(tmp_path):
    lich = {"url": "https://tnut.edu.vn/lich-tuan-dz1.html", "title": "Lịch tuần từ 23/11/2026 đến 29/11/2026",
            "text": "LỊCH CÔNG TÁC\nThứ 2 23/11/2026 | 14h00 | Làm việc với công ty cổ phần cơ khí Phổ Yên | Hiệu trưởng\n"
                    "Thứ 3 24/11/2026 | Nghỉ ngày Văn hóa Việt Nam năm 2026\nThứ 4 25/11/2026 | 08h00 | Họp Ban Thường trực",
            "source_id": "tnut", "source_name": "Trường ĐH Kỹ thuật Công nghiệp Thái Nguyên (tnut.edu.vn)", "loai": "CHINH_THONG"}
    (tmp_path / "corpus.jsonl").write_text(json.dumps(lich, ensure_ascii=False), encoding="utf-8")
    ct, _ = ng.dung_chi_muc(tmp_path / "corpus.jsonl")
    h = ct.tim(["Trường cho sinh viên nghỉ học ngày 24/11/2026 nhân Ngày Văn hóa Việt Nam"])[0]
    assert h["url"] == lich["url"] and "Nghỉ ngày Văn hóa" in h["doan"] and h["diem"] > 0.4


def _kho_uu_tien(tmp_path):
    truong = {"url": "https://tnut.edu.vn/hoc-phi", "title": "Thông báo gia hạn nộp học phí học kỳ 1 năm học 2026-2027",
              "text": "Nhà trường gia hạn thời gian nộp học phí cho sinh viên.", "source_id": "tnut",
              "source_name": "Trường ĐH KTCN Thái Nguyên", "loai": "CHINH_THONG", "uu_tien": True}
    bao = {"url": "https://bao.vn/hoc-phi", "title": "Nhiều trường gia hạn nộp học phí học kỳ 1 năm học 2026-2027",
           "text": "Gia hạn nộp học phí học kỳ 1 năm học 2026-2027 giúp sinh viên. Việc gia hạn nộp học phí học kỳ 1 năm học 2026-2027 "
                   "được nhiều trường đại học áp dụng cho sinh viên.", "source_id": "bao", "source_name": "Báo A", "loai": "CHINH_THONG"}
    (tmp_path / "corpus.jsonl").write_text("\n".join(json.dumps(b, ensure_ascii=False) for b in (truong, bao)), encoding="utf-8")
    return ng.dung_chi_muc(tmp_path / "corpus.jsonl")[0]


def test_nguon_uu_tien_thang_khi_du_lien_quan(tmp_path, monkeypatch):
    ct = _kho_uu_tien(tmp_path)
    q = ["Gia hạn nộp học phí học kỳ 1 năm học 2026-2027"]
    assert ct.uu_tien.sum() > 0 and not ct.uu_tien.all()
    assert ct.tim(q)[0]["url"] == "https://bao.vn/hoc-phi"  # không ưu tiên: đoạn điểm cao nhất (báo) thắng
    ct.nguong_uu_tien = 0.0
    monkeypatch.setattr(ng, "TY_LE_UU_TIEN", 0.0)
    assert ct.tim(q)[0]["url"] == "https://tnut.edu.vn/hoc-phi"  # có ưu tiên và đủ điều kiện: trang của trường thắng
    monkeypatch.setattr(ng, "TY_LE_UU_TIEN", 10.0)
    assert ct.tim(q)[0]["url"] == "https://bao.vn/hoc-phi"  # đoạn của trường kém xa đoạn tốt nhất: không thắng
    monkeypatch.setattr(ng, "TY_LE_UU_TIEN", 0.0)
    ct.nguong_uu_tien = 5.0
    assert ct.tim(q)[0]["url"] == "https://bao.vn/hoc-phi"  # chưa đạt ngưỡng "có bằng chứng": không ép dùng nguồn ưu tiên


def test_kho_dat_nguong_uu_tien_bang_tau_cua_bo_doi_chieu(tmp_path):
    ct = _kho_uu_tien(tmp_path)
    kho = KhoBangChung()
    kho.vfc, kho.tau = ct, 0.36
    (tmp_path / "corpus.jsonl").write_text((tmp_path / "corpus.jsonl").read_text(encoding="utf-8"), encoding="utf-8")
    kho.nap_nguon_ngoai(Settings(nguon_ngoai_dir=str(tmp_path)))
    assert kho.chinh_thong.nguong_uu_tien == 0.36


def test_ten_nguon_va_gan_nhan_vao_bang_chung(tep, tmp_path, monkeypatch):
    chinh_thong, _ = ng.dung_chi_muc(tep)
    kho = KhoBangChung()
    kho.vfc = chinh_thong
    (tmp_path / "corpus.jsonl").write_text(tep.read_text(encoding="utf-8"), encoding="utf-8")
    kho.nap_nguon_ngoai(Settings(nguon_ngoai_dir=str(tmp_path)))
    assert kho.ten_nguon("https://bao.vn/luat-nuoi-con-nuoi") == "Báo A"
    assert kho.ten_nguon("https://ngoai-kho.vn/x") is None and KhoBangChung().ten_nguon("x") is None
    monkeypatch.setattr(main, "kho_bc", kho)
    kq = {"evidence": [{"source": "https://bao.vn/luat-nuoi-con-nuoi", "snippet": "Luật quy định"},
                       {"source": "https://tingia.vn/vac-xin", "snippet": "[TT] đã có nhãn"},
                       {"source": "https://vifactcheck/x", "snippet": "đoạn ViFactCheck"}]}
    main._gan_nhan_nguon(kq)
    assert [e["snippet"] for e in kq["evidence"]] == ["[Báo A] Luật quy định", "[TT] đã có nhãn", "đoạn ViFactCheck"]


def test_endpoint_nap_lai_va_health():
    client = TestClient(main.app)
    assert "external_articles" in client.get("/health").json()
    if not main.kho_bc.da_nap:
        assert client.post("/ai/evidence/external/reload").status_code == 409


def test_tim_kiem_chung_cau_qua_ngan_khong_gan_voi_bai_nao(tep):
    _, kc = ng.dung_chi_muc(tep)
    assert kc.tim_kiem_chung("Vắc xin cúm") == []  # 3 từ: không phải khẳng định để đối chiếu, dù trùng từ khóa

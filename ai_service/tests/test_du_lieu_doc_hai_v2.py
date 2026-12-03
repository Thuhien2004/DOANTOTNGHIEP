"""Dựng dữ liệu huấn luyện nhánh độc hại v2: lọc trùng ViHSD, chia theo bài, đơn vị văn bản lấy từ bài."""
import importlib.util
import json
from pathlib import Path

import pandas as pd

_tep = Path(__file__).resolve().parents[1] / "scripts" / "huan_luyen_doc_hai_v2.py"
_spec = importlib.util.spec_from_file_location("huan_luyen_doc_hai_v2", _tep)
hl = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(hl)

CAU = "Đây là một câu tin tức tiếng Việt đủ dài để được dùng làm mẫu huấn luyện số {}."


def test_dung_vihsd_bo_rong_bo_trung_va_uu_tien_train():
    df = pd.DataFrame({
        "type": ["train", "train", "dev", "test", "dev", "test", "train"],
        "free_text": ["Xin  chào", "xin chào", "XIN CHÀO", "Bài kiểm tra", "Bình luận dev", "  ", "Khác"],
        "label_id": [0, 0, 0, 1, 2, 0, 1],
    })
    kq = hl.dung_vihsd(df)
    assert list(kq["train"].text) == ["Xin  chào", "Khác"]  # bản trùng (khác hoa/thường, khoảng trắng) bị bỏ
    assert list(kq["dev"].text) == ["Bình luận dev"]  # "XIN CHÀO" trùng mẫu của train nên bị bỏ khỏi dev
    assert list(kq["test"].text) == ["Bài kiểm tra"] and list(kq["test"].label) == [1]  # mẫu rỗng bị bỏ


def test_chia_theo_bai_on_dinh_va_phu_du_ba_tap():
    tap = [hl.tap_cua_bai(f"https://bao.vn/bai-{i}") for i in range(1000)]
    assert tap == [hl.tap_cua_bai(f"https://bao.vn/bai-{i}") for i in range(1000)]
    ty_le = {t: tap.count(t) / 1000 for t in ("train", "dev", "test")}
    assert 0.62 < ty_le["train"] < 0.78 and 0.08 < ty_le["dev"] < 0.22 and 0.08 < ty_le["test"] < 0.22


def test_cat_dau_bai_o_ranh_gioi_cau():
    van_ban = " ".join(CAU.format(i) for i in range(30))
    dau = hl.cat_dau_bai(van_ban, 300)
    assert len(dau) <= 300 and dau.endswith(".") and van_ban.startswith(dau)
    assert hl.cat_dau_bai("Ngắn  gọn", 300) == "Ngắn gọn"


def test_don_vi_tu_bai_tat_ca_va_lay_mau():
    bai = {"url": "https://bao.vn/x", "text": "\n".join(CAU.format(i) for i in range(40))}
    day_du = hl.don_vi_tu_bai(bai, tat_ca=True)
    mau = hl.don_vi_tu_bai(bai, tat_ca=False)
    assert day_du[0][0] == "dau_bai" and sum(1 for k, _ in day_du if k == "cau") == 40
    assert sum(1 for k, _ in mau if k == "cau") == hl.SO_CAU_MAU and sum(1 for k, _ in mau if k == "cua_so") == hl.SO_CUA_SO
    assert mau == hl.don_vi_tu_bai(bai, tat_ca=False)  # lấy mẫu cố định theo địa chỉ bài


def test_dung_tin_chinh_thong_khong_ro_ri_giua_cac_tap(tmp_path):
    kho = tmp_path / "corpus.jsonl"
    bai = [{"url": f"https://bao.vn/b{i}", "source_id": "bao", "loai": "CHINH_THONG",
            "text": " ".join(CAU.format(j) for j in range(12))} for i in range(60)]
    kho.write_text("\n".join([*(json.dumps(b) for b in bai), "{hỏng"]) + "\n", encoding="utf-8")
    kq = hl.dung_tin_chinh_thong(kho)
    url = {k: set(d.url) for k, d in kq.items()}
    assert not (url["train"] & url["dev"]) and not (url["train"] & url["test"]) and not (url["dev"] & url["test"])
    assert sum(len(u) for u in url.values()) == 60
    assert all((d.label == 0).all() for d in kq.values())  # mọi mẫu từ nguồn chính thống đều không độc hại

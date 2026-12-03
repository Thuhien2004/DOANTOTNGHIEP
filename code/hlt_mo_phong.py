"""Mục 4.9.4: điều phối một vòng cập nhật có kiểm duyệt, nối 4.9.1 (dữ liệu), 4.9.2 (đánh giá) và 4.9.3 (phiên bản).

Một vòng = bảy bước của Bảng 3.9.1.1: (1) quản trị viên khởi chạy, (2) lọc và gộp đóng góp đã duyệt, (3) huấn luyện tiếp từ
phiên bản đang chạy trên mẫu mới cộng mẫu cũ lấy lại (Replay), chỉ với mô hình có dữ liệu mới, (4) đo trên tập đóng băng,
(5) lưu ứng viên, (6) triển khai khi đạt, (7) hoàn tác khi cần (phương thức hoan_tac).

Hậu trường huấn luyện được cắm vào qua ba phương thức: ma_hoa(văn bản), huan_luyen(...) và du_doan(thư mục, mã). Trên Colab là
HauTruongPhoBERT (hlt_mo_hinh.py); khi kiểm thử trên CPU là hậu trường giả.
"""
from __future__ import annotations

import json
import os
from dataclasses import dataclass, field

import numpy as np
import pandas as pd

import hlt_danh_gia as DG
import hlt_du_lieu as DL
from hlt_phien_ban import KhoPhienBan, PhienBanChuaDat

MO_HINH = (DL.TIN_GIA, DL.DOC_HAI)
QUAN_TRI = 1          # mã người dùng của quản trị viên trong mô phỏng


@dataclass
class KetQuaVong:
    ten: str
    ma_phien_ban: str
    loc: dict                      # {mô hình: Counter lý do loại}
    so_mau_moi: dict               # {mô hình: số mẫu giữ lại}
    so_email_sdt: int
    mo_hinh_huan_luyen: list
    do: dict                       # {mô hình: {nguong, macro_f1, recall, ece}} của ứng viên
    danh_gia: dict | None          # kết quả chap_nhan (None với phiên bản gốc)
    dat: bool
    ket_qua_trien_khai: str        # "đã triển khai" hoặc "bị chặn (409)"


class MoPhong:
    """Trạng thái: kho phiên bản (SQLite), thư mục lưu, tập kiểm định và tập đóng băng cố định của từng mô hình."""

    def __init__(self, kho: KhoPhienBan, hau_truong, thu_muc: str, kiem_dinh: dict, dong_bang: dict,
                 cho_phep: dict, seed: int = 0, ti_le_replay: float = 1.0) -> None:
        self.kho, self.ht, self.thu_muc = kho, hau_truong, thu_muc
        self.kd, self.db, self.cho_phep, self.seed, self.ti_le = kiem_dinh, dong_bang, cho_phep, seed, ti_le_replay
        self.ma_kd = {m: hau_truong.ma_hoa(kiem_dinh[m]["text"]) for m in MO_HINH}
        self.ma_db = {m: hau_truong.ma_hoa(dong_bang[m]["text"]) for m in MO_HINH}
        os.makedirs(thu_muc, exist_ok=True)

    # ---------- tệp của một phiên bản ----------
    def _kham(self, ma: str) -> str:
        return os.path.join(self.thu_muc, ma)

    def _doc_kham(self, duong_dan: str) -> dict:
        with open(os.path.join(duong_dan, "manifest.json"), encoding="utf-8") as f:
            return json.load(f)

    def _tap_dang_chay(self, mo_hinh: str) -> pd.DataFrame:
        pv = self.kho.phien_ban_dang_chay()
        return pd.read_csv(self._doc_kham(pv["model_path"])["tap_huan_luyen"][mo_hinh])

    # ---------- đo một bộ thư mục mô hình ----------
    def _do(self, thu_muc_mo_hinh: dict, ma_phien_ban: str) -> dict:
        ket_qua = {}
        for m in MO_HINH:
            pk = self.ht.du_doan(thu_muc_mo_hinh[m], self.ma_kd[m])
            pd_ = self.ht.du_doan(thu_muc_mo_hinh[m], self.ma_db[m])
            np.save(os.path.join(self.thu_muc, f"p_{ma_phien_ban}_{m}_kiem_dinh.npy"), pk)
            np.save(os.path.join(self.thu_muc, f"p_{ma_phien_ban}_{m}_dong_bang.npy"), pd_)
            ket_qua[m] = DG.do_mo_hinh(m, self.kd[m]["label"].values, pk, self.db[m]["label"].values, pd_)
        return ket_qua

    # ---------- phiên bản gốc V0 ----------
    def khoi_tao_phien_ban_goc(self, tap_goc: dict, ma: str = "V0") -> dict:
        """Huấn luyện từ mô hình tiền huấn luyện trên tập gốc, đo, lưu và triển khai (chưa có phiên bản nào để so sánh)."""
        kham = self._kham(ma)
        os.makedirs(kham, exist_ok=True)
        thu_muc_mh, tap = {}, {}
        for m in MO_HINH:
            tap[m] = os.path.join(kham, f"train_{m}.csv")
            tap_goc[m][["text", "label"]].to_csv(tap[m], index=False)
            thu_muc_mh[m] = os.path.join(kham, m)
            self.ht.huan_luyen(m, None, self.ht.ma_hoa(tap_goc[m]["text"]), tap_goc[m]["label"].values,
                               self.ma_kd[m], self.kd[m]["label"].values, self.seed, thu_muc_mh[m])
        do = self._do(thu_muc_mh, ma)
        with open(os.path.join(kham, "manifest.json"), "w", encoding="utf-8") as f:
            json.dump({"mo_hinh": thu_muc_mh, "tap_huan_luyen": tap}, f, ensure_ascii=False)
        dv = self.kho.tao_phien_ban_du_lieu("D" + ma[1:], sum(len(t) for t in tap_goc.values()), kham, QUAN_TRI, [])
        mv = self.kho.luu_ung_vien(ma, dv, kham, {"do": do}, True)
        self.kho.trien_khai(mv, QUAN_TRI)
        return do

    # ---------- một vòng cập nhật ----------
    def vong(self, ten: str, ma: str) -> KetQuaVong:
        """Bước 2 đến 6 cho tất cả đóng góp đã duyệt và chưa dùng trong kho. `ma` là mã phiên bản ứng viên, ví dụ "V1"."""
        dang_chay = self.kho.phien_ban_dang_chay()
        mf_dang_chay = self._doc_kham(dang_chay["model_path"])
        dong_gop = self.kho.dong_gop_da_duyet_chua_dung()
        kham = self._kham(ma)
        os.makedirs(kham, exist_ok=True)

        loc, moi, tap_moi, thu_muc_mh, huan_luyen_lai, so_email = {}, {}, {}, dict(mf_dang_chay["mo_hinh"]), [], 0
        dung = set()
        for m in MO_HINH:
            tap_cu = pd.read_csv(mf_dang_chay["tap_huan_luyen"][m])
            kq = DL.loc_dong_gop(dong_gop, m, tap_cu, self.db[m])
            loc[m], moi[m], so_email = kq.loai, len(kq.giu), so_email + kq.so_email_sdt_bi_loai
            dung.update(kq.giu["contribution_id"].tolist())
            tap_moi[m] = DL.gop_tap_huan_luyen(tap_cu, kq.giu)
            if len(kq.giu):
                replay = DL.lay_mau_replay(tap_cu, len(kq.giu), self.ti_le, self.seed)
                batch = pd.concat([kq.giu[["text", "label"]], replay], ignore_index=True)
                thu_muc_mh[m] = os.path.join(kham, m)
                self.ht.huan_luyen(m, mf_dang_chay["mo_hinh"][m], self.ht.ma_hoa(batch["text"]), batch["label"].values,
                                   self.ma_kd[m], self.kd[m]["label"].values, self.seed, thu_muc_mh[m])
                huan_luyen_lai.append(m)
        tap_duong = {}
        for m in MO_HINH:
            tap_duong[m] = os.path.join(kham, f"train_{m}.csv")
            tap_moi[m].to_csv(tap_duong[m], index=False)
        do = self._do(thu_muc_mh, ma)
        danh_gia = DG.chap_nhan(do, dang_chay["evaluation"]["do"], self.cho_phep)
        with open(os.path.join(kham, "manifest.json"), "w", encoding="utf-8") as f:
            json.dump({"mo_hinh": thu_muc_mh, "tap_huan_luyen": tap_duong}, f, ensure_ascii=False)
        dv = self.kho.tao_phien_ban_du_lieu("D" + ma[1:], sum(len(t) for t in tap_moi.values()), kham, QUAN_TRI, sorted(dung))
        mv = self.kho.luu_ung_vien(ma, dv, kham, {"do": do, "chap_nhan": danh_gia["chi_tiet"], "huan_luyen_lai": huan_luyen_lai},
                                   danh_gia["dat"])
        try:
            self.kho.trien_khai(mv, QUAN_TRI)
            kq_tk = "đã triển khai"
        except PhienBanChuaDat:
            kq_tk = "bị chặn (409)"
        return KetQuaVong(ten, ma, loc, moi, so_email, huan_luyen_lai, do, danh_gia, danh_gia["dat"], kq_tk)

    def hoan_tac(self) -> dict:
        """Bước 7: hoàn tác, rồi kiểm tra phiên bản đang chạy khớp tệp và số đo đã lưu."""
        pv = self.kho.hoan_tac(QUAN_TRI)
        do_lai = self._do(self._doc_kham(pv["model_path"])["mo_hinh"], pv["version_code"] + "_sau_hoan_tac")
        return {"phien_ban": pv["version_code"], "do_da_luu": pv["evaluation"]["do"], "do_do_lai": do_lai}

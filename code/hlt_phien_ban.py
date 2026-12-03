"""Mục 4.9.3: kho phiên bản dữ liệu và mô hình, triển khai và hoàn tác.

Cài đặt trên SQLite với cấu trúc cột và ràng buộc theo các Bảng 3.10.2.3 (contributions), 3.10.2.7 (dataset_versions),
3.10.2.8 (model_versions), 3.10.2.9 (model_deployments) và 3.10.2.10 (system_logs). Các khóa ngoại tới bảng users được
bỏ (user_id, reviewer_id, actor_id, created_by là số nguyên) vì bảng users thuộc backend ở Chương 5. Khi chuyển sang
SQL Server chỉ cần đổi lớp truy cập dữ liệu; quy tắc nghiệp vụ ở các phương thức giữ nguyên.

Quy tắc phiên bản (mục 3.9.2): mỗi thời điểm một phiên bản đang chạy (ACTIVE); chỉ ứng viên đạt mới được triển khai;
khi triển khai, phiên bản đang chạy chuyển sang ARCHIVED; hoàn tác đặt phiên bản lưu trữ liền trước thành đang chạy;
phiên bản lưu trữ không bị xóa.
"""
from __future__ import annotations

import json
import sqlite3
from datetime import datetime, timezone
from typing import Callable

import pandas as pd

LUOC_DO = """
CREATE TABLE dataset_versions (
    dataset_version_id INTEGER PRIMARY KEY AUTOINCREMENT,
    version_code       TEXT    NOT NULL UNIQUE,
    sample_count       INTEGER NOT NULL CHECK (sample_count >= 0),
    storage_path       TEXT    NOT NULL,
    created_by         INTEGER NOT NULL,
    created_at         TEXT    NOT NULL
);
CREATE TABLE contributions (
    contribution_id    INTEGER PRIMARY KEY AUTOINCREMENT,
    user_id            INTEGER NOT NULL,
    type               TEXT    NOT NULL CHECK (type IN ('WRONG_RESULT', 'NEW_SAMPLE', 'RULE_PROPOSAL')),
    history_id         INTEGER,
    content            TEXT    NOT NULL,
    suggested_label    TEXT    NOT NULL,
    reason             TEXT,
    status             TEXT    NOT NULL DEFAULT 'PENDING' CHECK (status IN ('PENDING', 'ACCEPTED', 'REJECTED')),
    reviewer_id        INTEGER,
    reject_reason      TEXT,
    dataset_version_id INTEGER REFERENCES dataset_versions (dataset_version_id),
    created_at         TEXT    NOT NULL,
    reviewed_at        TEXT,
    CHECK ((type = 'WRONG_RESULT') = (history_id IS NOT NULL)),
    CHECK ((status = 'PENDING') = (reviewer_id IS NULL))
);
CREATE TABLE model_versions (
    model_version_id   INTEGER PRIMARY KEY AUTOINCREMENT,
    version_code       TEXT    NOT NULL UNIQUE,
    dataset_version_id INTEGER NOT NULL REFERENCES dataset_versions (dataset_version_id),
    model_path         TEXT    NOT NULL,
    evaluation         TEXT    NOT NULL CHECK (json_valid(evaluation)),
    passed             INTEGER NOT NULL CHECK (passed IN (0, 1)),
    status             TEXT    NOT NULL DEFAULT 'CANDIDATE' CHECK (status IN ('CANDIDATE', 'ACTIVE', 'ARCHIVED')),
    created_at         TEXT    NOT NULL
);
CREATE UNIQUE INDEX ux_model_versions_active ON model_versions (status) WHERE status = 'ACTIVE';
CREATE TABLE model_deployments (
    deployment_id    INTEGER PRIMARY KEY AUTOINCREMENT,
    model_version_id INTEGER NOT NULL REFERENCES model_versions (model_version_id),
    action           TEXT    NOT NULL CHECK (action IN ('DEPLOY', 'ROLLBACK')),
    actor_id         INTEGER NOT NULL,
    created_at       TEXT    NOT NULL
);
CREATE TABLE system_logs (
    log_id     INTEGER PRIMARY KEY AUTOINCREMENT,
    actor_id   INTEGER,
    action     TEXT NOT NULL,
    target     TEXT,
    detail     TEXT,
    created_at TEXT NOT NULL
);
"""


class LoiPhienBan(Exception):
    """Lỗi nghiệp vụ khi thao tác phiên bản."""


class PhienBanChuaDat(LoiPhienBan):
    """Triển khai phiên bản không ở trạng thái ứng viên đạt (API trả 409, Bảng 3.11.4)."""


class KhongCoPhienBanTruoc(LoiPhienBan):
    """Không có phiên bản lưu trữ nào để hoàn tác."""


def _bay_gio() -> str:
    return datetime.now(timezone.utc).strftime("%Y-%m-%d %H:%M:%S")


class KhoPhienBan:
    """Kho phiên bản dữ liệu, mô hình và đóng góp. `dong_ho` trả về chuỗi thời điểm (đổi được khi kiểm thử)."""

    def __init__(self, duong_dan: str = ":memory:", dong_ho: Callable[[], str] = _bay_gio) -> None:
        self.db = sqlite3.connect(duong_dan)
        self.db.execute("PRAGMA foreign_keys = ON")
        self.dong_ho = dong_ho
        if not self.db.execute("SELECT 1 FROM sqlite_master WHERE name = 'model_versions'").fetchone():
            self.db.executescript(LUOC_DO)

    # ---------- nhật ký ----------
    def _ghi_log(self, actor_id: int | None, action: str, target: str | None, detail: dict | None = None) -> None:
        self.db.execute("INSERT INTO system_logs (actor_id, action, target, detail, created_at) VALUES (?, ?, ?, ?, ?)",
                        (actor_id, action, target, None if detail is None else json.dumps(detail, ensure_ascii=False), self.dong_ho()))

    # ---------- đóng góp (bước 2 của Bảng 3.9.1.1) ----------
    def them_dong_gop(self, user_id: int, loai: str, noi_dung: str, nhan: str,
                      history_id: int | None = None, ly_do: str | None = None) -> int:
        with self.db:
            cur = self.db.execute(
                "INSERT INTO contributions (user_id, type, history_id, content, suggested_label, reason, created_at)"
                " VALUES (?, ?, ?, ?, ?, ?, ?)", (user_id, loai, history_id, noi_dung, nhan, ly_do, self.dong_ho()))
        return cur.lastrowid

    def duyet_dong_gop(self, contribution_id: int, chap_nhan: bool, reviewer_id: int, ly_do_tu_choi: str | None = None) -> None:
        with self.db:
            cur = self.db.execute(
                "UPDATE contributions SET status = ?, reviewer_id = ?, reject_reason = ?, reviewed_at = ?"
                " WHERE contribution_id = ? AND status = 'PENDING'",
                ("ACCEPTED" if chap_nhan else "REJECTED", reviewer_id, None if chap_nhan else ly_do_tu_choi,
                 self.dong_ho(), contribution_id))
            if cur.rowcount != 1:
                raise LoiPhienBan(f"Đóng góp {contribution_id} không ở trạng thái chờ duyệt")

    def dong_gop_da_duyet_chua_dung(self) -> pd.DataFrame:
        """Đóng góp đã chấp nhận chưa dùng cho phiên bản dữ liệu nào (kể cả đề xuất luật; hlt_du_lieu lọc tiếp)."""
        return pd.read_sql_query(
            "SELECT contribution_id, type, content, suggested_label, status, dataset_version_id FROM contributions"
            " WHERE status = 'ACCEPTED' AND dataset_version_id IS NULL ORDER BY contribution_id", self.db)

    # ---------- phiên bản dữ liệu ----------
    def tao_phien_ban_du_lieu(self, ma: str, so_mau: int, duong_dan: str, nguoi_tao: int,
                              dong_gop_da_dung: list[int]) -> int:
        with self.db:
            cur = self.db.execute(
                "INSERT INTO dataset_versions (version_code, sample_count, storage_path, created_by, created_at)"
                " VALUES (?, ?, ?, ?, ?)", (ma, so_mau, duong_dan, nguoi_tao, self.dong_ho()))
            dv_id = cur.lastrowid
            self.db.executemany("UPDATE contributions SET dataset_version_id = ? WHERE contribution_id = ?",
                                [(dv_id, c) for c in dong_gop_da_dung])
            self._ghi_log(nguoi_tao, "DATASET_VERSION_CREATED", ma, {"so_mau": so_mau, "so_dong_gop": len(dong_gop_da_dung)})
        return dv_id

    # ---------- phiên bản mô hình (bước 5) ----------
    def luu_ung_vien(self, ma: str, dataset_version_id: int, duong_dan: str, danh_gia: dict, dat: bool) -> int:
        """Lưu phiên bản ứng viên cùng kết quả đánh giá; chưa ảnh hưởng đến phiên bản đang chạy."""
        with self.db:
            cur = self.db.execute(
                "INSERT INTO model_versions (version_code, dataset_version_id, model_path, evaluation, passed, status, created_at)"
                " VALUES (?, ?, ?, ?, ?, 'CANDIDATE', ?)",
                (ma, dataset_version_id, duong_dan, json.dumps(danh_gia, ensure_ascii=False), int(dat), self.dong_ho()))
            self._ghi_log(None, "MODEL_CANDIDATE_SAVED", ma, {"passed": bool(dat)})
        return cur.lastrowid

    def phien_ban_dang_chay(self) -> dict | None:
        row = self.db.execute("SELECT model_version_id, version_code, model_path, evaluation FROM model_versions"
                              " WHERE status = 'ACTIVE'").fetchone()
        return None if row is None else {"model_version_id": row[0], "version_code": row[1], "model_path": row[2],
                                         "evaluation": json.loads(row[3])}

    def _doi_trang_thai(self, mv_id: int, trang_thai: str) -> None:
        self.db.execute("UPDATE model_versions SET status = ? WHERE model_version_id = ?", (trang_thai, mv_id))

    # ---------- triển khai và hoàn tác (bước 6 và 7) ----------
    def trien_khai(self, model_version_id: int, actor_id: int) -> dict:
        """Triển khai ứng viên đạt; phiên bản đang chạy (nếu có) chuyển sang lưu trữ."""
        with self.db:
            row = self.db.execute("SELECT status, passed, version_code FROM model_versions WHERE model_version_id = ?",
                                  (model_version_id,)).fetchone()
            if row is None:
                raise LoiPhienBan(f"Không có phiên bản {model_version_id}")
            if row[0] != "CANDIDATE" or not row[1]:
                raise PhienBanChuaDat(f"Phiên bản {row[2]} không phải ứng viên đạt (trạng thái {row[0]}, đạt = {bool(row[1])})")
            cu = self.phien_ban_dang_chay()
            if cu:
                self._doi_trang_thai(cu["model_version_id"], "ARCHIVED")
            self._doi_trang_thai(model_version_id, "ACTIVE")
            self.db.execute("INSERT INTO model_deployments (model_version_id, action, actor_id, created_at) VALUES (?, 'DEPLOY', ?, ?)",
                            (model_version_id, actor_id, self.dong_ho()))
            self._ghi_log(actor_id, "MODEL_DEPLOYED", row[2], {"thay_the": cu and cu["version_code"]})
        return self.phien_ban_dang_chay()

    def hoan_tac(self, actor_id: int) -> dict:
        """Đặt phiên bản lưu trữ liền trước thành đang chạy. "Liền trước" là phiên bản lưu trữ đã từng được triển khai, có mã
        nhỏ hơn phiên bản đang chạy và lớn nhất; ứng viên chưa từng triển khai không bao giờ được khôi phục."""
        with self.db:
            hien_tai = self.phien_ban_dang_chay()
            if hien_tai is None:
                raise KhongCoPhienBanTruoc("Chưa có phiên bản đang chạy")
            row = self.db.execute(
                "SELECT m.model_version_id, m.version_code FROM model_versions m WHERE m.status = 'ARCHIVED'"
                " AND m.model_version_id < ? AND EXISTS (SELECT 1 FROM model_deployments d WHERE d.model_version_id = m.model_version_id"
                " AND d.action = 'DEPLOY') ORDER BY m.model_version_id DESC LIMIT 1", (hien_tai["model_version_id"],)).fetchone()
            if row is None:
                raise KhongCoPhienBanTruoc("Không có phiên bản lưu trữ nào trước phiên bản đang chạy")
            self._doi_trang_thai(hien_tai["model_version_id"], "ARCHIVED")
            self._doi_trang_thai(row[0], "ACTIVE")
            self.db.execute("INSERT INTO model_deployments (model_version_id, action, actor_id, created_at) VALUES (?, 'ROLLBACK', ?, ?)",
                            (row[0], actor_id, self.dong_ho()))
            self._ghi_log(actor_id, "MODEL_ROLLED_BACK", row[1], {"tu": hien_tai["version_code"]})
        return self.phien_ban_dang_chay()

    # ---------- truy vấn ----------
    def danh_sach_phien_ban(self) -> pd.DataFrame:
        return pd.read_sql_query("SELECT model_version_id, version_code, dataset_version_id, passed, status, created_at"
                                 " FROM model_versions ORDER BY model_version_id", self.db)

    def lich_su_trien_khai(self) -> pd.DataFrame:
        return pd.read_sql_query(
            "SELECT d.deployment_id, m.version_code, d.action, d.actor_id, d.created_at FROM model_deployments d"
            " JOIN model_versions m USING (model_version_id) ORDER BY d.deployment_id", self.db)

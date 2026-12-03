"""Kiểm thử kho phiên bản: vòng đời ứng viên, triển khai, hoàn tác và các ràng buộc của cơ sở dữ liệu."""
import sqlite3
import hlt_phien_ban as P

kq = []
def thu(ten, dieu_kien): kq.append((ten, bool(dieu_kien)))
def nem(loi, ham):
    try: ham()
    except loi: return True
    return False

dem = iter(range(1, 10_000))
kho = P.KhoPhienBan(dong_ho=lambda: f"2026-11-11 00:00:{next(dem) % 60:02d}")
dv = kho.tao_phien_ban_du_lieu("DS0", 100, "kho/DS0", 1, [])
v = [kho.luu_ung_vien(f"V{i}", dv, f"models/V{i}", {"macro_f1": 0.7}, dat) for i, dat in enumerate([True, True, False, True, True])]
thu("Ứng viên mới có trạng thái CANDIDATE", set(kho.danh_sach_phien_ban().status) == {"CANDIDATE"} and kho.phien_ban_dang_chay() is None)
thu("Triển khai phiên bản đầu (chưa có bản đang chạy)", kho.trien_khai(v[0], 9)["version_code"] == "V0")
thu("Triển khai V1: V0 sang ARCHIVED", kho.trien_khai(v[1], 9)["version_code"] == "V1" and kho.danh_sach_phien_ban().status[0] == "ARCHIVED")
thu("Ứng viên chưa đạt bị từ chối (409)", nem(P.PhienBanChuaDat, lambda: kho.trien_khai(v[2], 9)))
thu("Phiên bản lưu trữ không triển khai lại được", nem(P.PhienBanChuaDat, lambda: kho.trien_khai(v[0], 9)))
thu("Từ chối không làm đổi phiên bản đang chạy", kho.phien_ban_dang_chay()["version_code"] == "V1")
thu("Phiên bản không tồn tại", nem(P.LoiPhienBan, lambda: kho.trien_khai(999, 9)))
kho.trien_khai(v[3], 9)
thu("Chỉ một phiên bản ACTIVE", (kho.danh_sach_phien_ban().status == "ACTIVE").sum() == 1)
thu("Ràng buộc CSDL chặn hai ACTIVE", nem(sqlite3.IntegrityError, lambda: kho.db.execute("UPDATE model_versions SET status = 'ACTIVE' WHERE model_version_id = ?", (v[4],))))
thu("Hoàn tác V3 về V1 (bỏ qua V2 chưa từng triển khai)", kho.hoan_tac(8)["version_code"] == "V1")
thu("V3 sang ARCHIVED sau hoàn tác", kho.danh_sach_phien_ban().status[3] == "ARCHIVED")
thu("Hoàn tác tiếp về V0", kho.hoan_tac(8)["version_code"] == "V0")
thu("Hết phiên bản để hoàn tác", nem(P.KhongCoPhienBanTruoc, lambda: kho.hoan_tac(8)))
thu("Phiên bản lưu trữ không bị xóa (đủ 5 bản ghi)", len(kho.danh_sach_phien_ban()) == 5)
ls = kho.lich_su_trien_khai()
thu("Lịch sử: 3 DEPLOY rồi 2 ROLLBACK, đúng thứ tự", list(ls.action) == ["DEPLOY", "DEPLOY", "DEPLOY", "ROLLBACK", "ROLLBACK"] and list(ls.version_code) == ["V0", "V1", "V3", "V1", "V0"])
nk = kho.db.execute("SELECT action FROM system_logs").fetchall()
thu("Nhật ký ghi triển khai và hoàn tác", sum(1 for (a,) in nk if a == "MODEL_DEPLOYED") == 3 and sum(1 for (a,) in nk if a == "MODEL_ROLLED_BACK") == 2)
thu("evaluation phải là JSON hợp lệ", nem(sqlite3.IntegrityError, lambda: kho.db.execute(
    "INSERT INTO model_versions (version_code, dataset_version_id, model_path, evaluation, passed, created_at) VALUES ('X', 1, 'p', 'khong-phai-json', 1, 't')")))

# Đóng góp
a = kho.them_dong_gop(1, "NEW_SAMPLE", "mẫu một", "FAKE_NEWS")
b = kho.them_dong_gop(1, "NEW_SAMPLE", "mẫu hai", "NOT_FAKE")
c = kho.them_dong_gop(1, "RULE_PROPOSAL", "cụm từ", "FAKE_NEWS")
thu("WRONG_RESULT bắt buộc có history_id", nem(sqlite3.IntegrityError, lambda: kho.them_dong_gop(1, "WRONG_RESULT", "x", "NOT_FAKE")))
thu("Loại khác không được có history_id", nem(sqlite3.IntegrityError, lambda: kho.them_dong_gop(1, "NEW_SAMPLE", "x", "NOT_FAKE", history_id=5)))
kho.duyet_dong_gop(a, True, 7); kho.duyet_dong_gop(b, False, 7, "sai nhãn"); kho.duyet_dong_gop(c, True, 7)
thu("Duyệt hai lần bị chặn", nem(P.LoiPhienBan, lambda: kho.duyet_dong_gop(a, True, 7)))
cd = kho.dong_gop_da_duyet_chua_dung()
thu("Chỉ đóng góp đã chấp nhận chưa dùng (a, c)", list(cd.contribution_id) == [a, c])
kho.tao_phien_ban_du_lieu("DS1", 1, "kho/DS1", 1, [a])
thu("Đóng góp đã dùng được gắn phiên bản dữ liệu", list(kho.dong_gop_da_duyet_chua_dung().contribution_id) == [c])
thu("Phiên bản dữ liệu trùng mã bị chặn", nem(sqlite3.IntegrityError, lambda: kho.tao_phien_ban_du_lieu("DS1", 1, "x", 1, [])))
for ten, ok in kq: print(("ĐẠT   " if ok else "SAI   ") + ten)
print(f"\nTổng: {sum(ok for _, ok in kq)}/{len(kq)} tình huống đạt")

"""Kiểm thử hlt_du_lieu bằng dữ liệu dựng tay; mỗi dòng nêu tình huống và kết quả mong đợi."""
import pandas as pd
import hlt_du_lieu as D

CU = pd.DataFrame({"text": ["Tin cũ số một", "Bình luận tốt"], "label": [1, 0]})
DB = pd.DataFrame({"text": ["Mẫu thuộc tập đóng băng"], "label": [1]})
COLS = ["contribution_id", "type", "content", "suggested_label", "status", "dataset_version_id"]
def dg(i, loai, nd, nhan, tt="ACCEPTED", dv=None): return (i, loai, nd, nhan, tt, dv)
ROWS = [
    dg(1, "NEW_SAMPLE", "Tin giả hoàn toàn mới", "FAKE_NEWS"),
    dg(2, "WRONG_RESULT", "Bài này thật   đấy!!!!!!", "NOT_FAKE"),                 # gộp khoảng trắng, ký tự lặp
    dg(3, "NEW_SAMPLE", "tin cũ SỐ MỘT", "FAKE_NEWS"),                              # trùng tập huấn luyện (khác hoa thường)
    dg(4, "NEW_SAMPLE", "Mẫu thuộc tập đóng băng", "FAKE_NEWS"),                    # trùng tập đóng băng
    dg(5, "NEW_SAMPLE", "Tin giả hoàn toàn mới", "FAKE_NEWS"),                      # trùng với đóng góp 1 trong cùng đợt
    dg(6, "RULE_PROPOSAL", "cụm từ nào đó", "FAKE_NEWS"),                           # đề xuất luật
    dg(7, "NEW_SAMPLE", "Chờ duyệt", "FAKE_NEWS", tt="PENDING"),                    # chưa duyệt
    dg(8, "NEW_SAMPLE", "Bị từ chối", "FAKE_NEWS", tt="REJECTED"),                  # đã từ chối
    dg(9, "NEW_SAMPLE", "Đã dùng rồi", "FAKE_NEWS", dv=3),                          # đã dùng ở phiên bản trước
    dg(10, "NEW_SAMPLE", "Câu xúc phạm nặng", "OFFENSIVE"),                         # nhãn của mô hình độc hại
    dg(11, "NEW_SAMPLE", "Gọi 0912 345 678 hoặc mail a.b@x.vn để biết", "FAKE_NEWS"),  # ẩn danh hóa
    dg(12, "NEW_SAMPLE", "   ", "NOT_FAKE"),                                        # rỗng
    dg(13, "NEW_SAMPLE", "Văn bản lỗi � mã hóa", "NOT_FAKE"),                  # ký tự lỗi
    dg(14, "NEW_SAMPLE", "Nhãn lạ", "KHONG_CO"),                                    # nhãn không hợp lệ
]
DG = pd.DataFrame(ROWS, columns=COLS)

kq = []
r = D.loc_dong_gop(DG, D.TIN_GIA, CU, DB)
kq.append(("Giữ đúng các đóng góp 1, 2, 11 cho mô hình tin giả", list(r.giu.contribution_id) == [1, 2, 11]))
kq.append(("Chuẩn hóa văn bản đóng góp 2", r.giu.set_index("contribution_id").text[2] == "Bài này thật đấy!!!"))
kq.append(("Nhãn đúng: 1 FAKE_NEWS, 2 NOT_FAKE", list(r.giu.label) == [1, 0, 1]))
kq.append(("Loại email và số điện thoại (2 chuỗi)", r.so_email_sdt_bi_loai == 2 and "@" not in r.giu.text.iloc[2] and "0912" not in r.giu.text.iloc[2]))
kq.append(("Đếm lý do loại đúng từng loại", dict(r.loai) == {
    "trùng tập huấn luyện hiện có": 2, "trùng tập đóng băng": 1, "đã dùng ở phiên bản trước": 1,
    "không phải mẫu dữ liệu (đề xuất luật)": 1, "chưa được chấp nhận": 2,
    "nhãn thuộc mô hình khác hoặc không hợp lệ": 2, "văn bản rỗng hoặc có ký tự lỗi": 2}))
kq.append(("Tổng giữ + loại = số đóng góp", len(r.giu) + sum(r.loai.values()) == len(DG)))
kq.append(("Trùng trong cùng đợt: chỉ giữ đóng góp 1, loại 5", 5 not in list(r.giu.contribution_id) and r.loai["trùng tập huấn luyện hiện có"] == 2))
r2 = D.loc_dong_gop(DG, D.DOC_HAI, CU, DB)
kq.append(("Mô hình độc hại chỉ nhận đóng góp 10 (nhãn 1)", list(r2.giu.contribution_id) == [10] and list(r2.giu.label) == [1]))
moi = D.gop_tap_huan_luyen(CU, r.giu)
kq.append(("Gộp tập: 2 mẫu cũ + 3 mẫu mới", len(moi) == 5 and list(moi.columns) == ["text", "label"]))
rp = D.lay_mau_replay(moi, so_mau_moi=3, ti_le=1.0, seed=0)
kq.append(("Replay lấy 3 mẫu, không lặp, lặp lại được với cùng seed", len(rp) == 3 and rp.text.is_unique and rp.equals(D.lay_mau_replay(moi, 3, 1.0, 0))))
kq.append(("Replay không vượt quá tập cũ", len(D.lay_mau_replay(CU, so_mau_moi=10, ti_le=2.0)) == 2))
for ten, ok in kq: print(("ĐẠT   " if ok else "SAI   ") + ten)
print(f"\nTổng: {sum(ok for _, ok in kq)}/{len(kq)} tình huống đạt"); 

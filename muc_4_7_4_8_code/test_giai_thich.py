"""Kiểm thử mục 4.8 bằng mô hình giả: điểm = tỷ lệ từ "tệ" trong văn bản. Mô hình giả phải khiến LIME chọn đúng từ "tệ"."""
import numpy as np, giai_thich as G
BAD = {"đồ", "ngu"}
fake = lambda texts: np.array([min(1.0, 0.4 * sum(w in BAD for w in t.split())) if t else 0.0 for t in texts])
van_ban = "hôm nay bạn đúng là đồ ngu thật sự"
pos = G.don_vi_am_tiet(van_ban); units = [u for u, _, _ in pos]
coef, goc = G.lime_don_vi(units, fake, so_mau=300, seed=0)
chon = G.doan_nghi_van(units, coef, k=2)
kq = []
kq.append(("LIME chọn đúng hai từ tệ", sorted(units[i] for i in chon) == ["ngu", "đồ"]))
kq.append(("Điểm gốc đúng", abs(goc - 0.8) < 1e-9))
kq.append(("Có hệ số dương cho từ tệ, không dương lớn cho từ trung tính", all(coef[units.index(w)] > 0.1 for w in BAD) and abs(coef[units.index("hôm")]) < 0.1))
# nhãn vàng từ chỉ số ký tự
i0 = van_ban.index("đồ"); spans = list(range(i0, i0 + len("đồ ngu")))
vang = G.nhan_vang_theo_don_vi(str(spans), pos)
kq.append(("Nhãn vàng khớp đơn vị đồ, ngu", [units[i] for i in np.where(vang)[0]] == ["đồ", "ngu"]))
tp, nc, nv = G.prf(chon, vang); kq.append(("P/R: 2 đúng / 2 chọn / 2 vàng", (tp, nc, nv) == (2, 2, 2)))
ft = G.do_trung_thuc(units, chon, fake, np.random.default_rng(0))
kq.append(("Xóa đoạn chọn làm điểm về 0, ngẫu nhiên giảm ít hơn", ft["xoa_chon"] == 0.0 and ft["xoa_ngau"] > ft["xoa_chon"]))
kq.append(("Chỉ giữ đoạn chọn giữ nguyên điểm gốc", abs(ft["giu_chon"] - 0.8) < 1e-9))
cau = G.don_vi_cau("Tin này sai. Đừng chia sẻ! Ok?"); kq.append(("Tách câu", [c for c, _, _ in cau] == ["Tin này sai.", "Đừng chia sẻ!", "Ok?"]))
kq.append(("Văn bản một đơn vị không lỗi", G.lime_don_vi(["abc"], fake)[0].shape == (1,)))
for ten, ok in kq: print(("ĐẠT   " if ok else "SAI   ") + ten)
print(f"\nTổng: {sum(ok for _, ok in kq)}/{len(kq)} tình huống đạt")

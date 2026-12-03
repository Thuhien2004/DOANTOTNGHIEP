# Phân tích từng câu cho tin nửa thật nửa giả

Ngày: 25/11/2026. Làm trên thư mục gốc, không động vào H01.

## Vấn đề
Đoạn tin về trường trộn câu thật (gia hạn học phí, nghỉ ngày 24/11) với câu bịa (miễn học phí kèm chuyển "phí xử lý hồ sơ", nghỉ cả tuần):
- mô hình tin giả chấm cả đoạn một lần nên câu bịa bị các câu thật pha loãng: kết quả chỉ ra mức Trung bình;
- phần đối chiếu gộp "có một câu phù hợp thì cả đoạn phù hợp" nên giải thích ghi "phù hợp" chung;
- dòng thông báo của trường ghi "có thông báo chính thức liên quan đến nội dung này" cho cả đoạn.

## Cách làm
1. **Chấm và đối chiếu riêng từng câu** (câu từ 5 từ trở lên, tối đa 20 câu; đối chiếu bằng chứng tối đa 10 câu mỗi lần, văn bản dài dùng lại kết quả
   đối chiếu từng câu đã có nên không tốn thêm). Mã: ai_service/app/engine/tung_cau.py.
2. **Gộp điểm cách A2**: điểm tin giả của đoạn = max(điểm đoạn, điểm câu cao nhất) NẾU điểm đoạn đã đạt tau1; ngược lại giữ điểm đoạn.
   Đã đo bằng ai_service/scripts/do_gop_diem_tung_cau.py (kết quả results/gop_diem_tung_cau.json):

| Bộ đo | Chỉ điểm cả đoạn | A1 (max không điều kiện) | **A2 (đã dùng)** |
|---|---|---|---|
| 1 câu giả + 2-3 câu thật (n=75), ra mức Cao | 60% | 91% | **89%** |
| 2 câu giả + 2 câu thật (n=75), ra mức Cao | 97% | 100% | 100% |
| Toàn thật 3-4 câu (n=100), ra mức Thấp | 83% | 83% | 83% |
| 915 bài báo chính thống thật, ra mức Thấp | 99,5% | 91,5% | **99,5%** |

A1 làm 8,5% bài báo chính thống bị gắn cờ từ mức Trung bình (so với 0,55% khi chỉ dùng điểm cả đoạn) nên không dùng. A2 giữ tỷ lệ bài bị gắn cờ ở 0,55% nhưng đưa 2 trên 915 bài (0,2%) từ Trung bình lên Cao; số chính xác: D 99,45/0,55/0,00; A1 91,48/7,65/0,87; A2 99,45/0,33/0,22 (Thấp/Trung bình/Cao, %).
3. **Kết quả trả về** thêm `claims`: mỗi câu có vị trí, điểm tin giả, mức, trạng thái (SUSPECT nghi vấn, SUPPORTED khớp nguồn,
   CONTRADICTED mâu thuẫn, UNVERIFIED chưa có nguồn đối chiếu) và bằng chứng (nhãn, nguồn, tên nguồn). Lưu cùng lịch sử; trang chia sẻ khi ẩn văn bản
   chỉ trả trạng thái, mức và nguồn của từng câu (không trả câu và vị trí).
4. **Dòng thông báo của trường** có thêm trạng thái PARTIAL ("khớp một phần") khi có câu khớp thông báo của trường nhưng cũng có câu bị nghi hoặc mâu thuẫn.
5. **Giao diện** thêm thẻ "Phân tích từng câu" ở trang kết quả và trang chia sẻ.

## Kết quả trên đoạn thử
Mức Cao, loại tin giả; 2 câu thật "Khớp nguồn" (câu học phí khớp thông báo của trường), 2 câu bịa "Nghi vấn"; thông báo của trường "chỉ khớp một phần".
Thời gian khoảng 6,7 giây cho đoạn 4 câu (một câu ngắn khoảng 4,9 giây: độ trễ nền vốn có), bài dài 1.800 ký tự khoảng 5,4 giây.

## Hạn chế
- Chỉ áp dụng cho nhánh tin giả. Nhánh độc hại vẫn chấm cả đoạn nên một câu độc hại giữa nhiều câu lành có thể bị pha loãng.
- Đoạn "1 câu giả + 2-3 câu thật" vẫn còn khoảng 7% ra mức Thấp (câu bịa bị pha loãng dưới tau1 ở mức cả đoạn).
- Bộ đo ghép từ tập thử thách do người làm hệ thống viết nên có thể lạc quan.
- Tách câu theo dấu chấm nên "TP. Hà Nội" có thể bị tách; câu dưới 5 từ bị bỏ.
- "Khớp nguồn" dựa trên mô hình NLI và kho bài đã thu thập; câu được VnExpress xác nhận không đồng nghĩa là thông báo chính thức của trường.
- Hệ thống vẫn chưa kết luận được "mâu thuẫn" với thông báo của trường khi trường không có thông báo tương ứng.

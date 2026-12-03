# Sửa lỗi đối chiếu nhầm với câu ngắn (H03, 30/11/2026)

## Lỗi
Câu chửi "địt mẹ mày" được đối chiếu với một bài báo về nhạc rap (có cụm "mày - tao") và bị gán "mâu thuẫn" kèm bài đó làm bằng chứng.

## Nguyên nhân
- Điểm truy hồi BM25 được chuẩn hóa theo từng truy vấn, nên câu chỉ 2-3 từ chỉ cần trùng một từ là đạt ngưỡng 0,36.
- Mô hình NLI sau đó được hỏi về hai đoạn không liên quan và có thể trả "mâu thuẫn".
- Ngoài ra, đoạn mà NLI kết luận "không đủ thông tin" vẫn được hiển thị như bằng chứng, và nguồn kiểm chứng hiển thị thêm cũng dùng cùng cách truy hồi.

## Cách sửa
1. Cổng "có thể kiểm chứng" (`co_the_doi_chieu` trong `bang_chung.py`): đơn vị cần đối chiếu phải có ít nhất 5 từ và chia sẻ ít nhất 2 từ nội dung (không tính đại từ, từ thông dụng như mày, tao, và, là...) với đoạn nguồn. Không đạt thì coi như không tìm thấy bằng chứng, không gọi NLI.
2. Cổng này cũng áp dụng cho các bài kiểm chứng hiển thị thêm (`tim_kiem_chung`).
3. Chỉ hiển thị bằng chứng khi NLI kết luận được (phù hợp hoặc mâu thuẫn); kết quả "không đủ thông tin" không còn hiện một bài lạ.
4. Trạng thái từng câu chỉ dẫn nguồn khi NLI kết luận được.

## Kiểm tra
- Các câu chửi nay chỉ xếp loại độc hại, không còn bằng chứng nào (trước đó "địt mẹ mày" bị xếp cả tin giả và có bằng chứng sai).
- Bộ 38 câu thử thách không đổi: bắt 16/17 tin giả, 5/21 tin thật bị báo (trong đó có 2 câu độc hại gán nhãn "không phải tin giả"). Mẫu trường đại học nhóm A, B, C không đổi.
- 3 bài kiểm thử mới ở `tests/test_bang_chung.py` và 1 ở `tests/test_nguon_ngoai.py`.

## Hạn chế
- Hai ngưỡng (5 từ, 2 từ chung) chọn theo lập luận, chưa tối ưu trên dữ liệu lớn; chưa đo tác động lên độ chính xác đối chiếu của tập ViFactCheck.
- Câu dài nhưng trùng nhiều từ chung với một bài không liên quan vẫn có thể bị NLI gán sai; lỗi "mâu thuẫn" nhầm với câu thật (như câu về Hà Nội) vẫn còn.

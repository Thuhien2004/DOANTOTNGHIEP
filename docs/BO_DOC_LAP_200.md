# Bộ 200 mẫu độc lập: so sánh mô hình tin giả cũ và v2 (30/11/2026)

## Thành phần (data/doc_lap_200/bo_200_doc_lap.csv)
| Nhóm | Số mẫu | Nguồn |
|---|---|---|
| Tin giả giọng giật gân | 50 | viết tay (sức khỏe, lừa đảo, thiên tai, tin đồn kinh tế, thực phẩm, trường học) |
| Tin giả giọng hành chính | 50 | viết tay, giọng thông báo trung tính (trường học, thuế, ngân hàng, y tế, giao thông) |
| Tin thật: đoạn mở đầu bài báo | 42 | Báo Thái Nguyên, Nhân Dân |
| Tin thật: thông báo, tin của trường | 38 | ĐHQGHN, ĐH Nông Lâm, ICTU, ĐH Khoa học (đều thuộc ĐH Thái Nguyên trừ ĐHQGHN) |
| Tin thật: câu đời thường | 20 | viết tay |

- Các nguồn tin thật là nguồn MỚI thu thập (sau khi huấn luyện), không nằm trong dữ liệu huấn luyện của bản cũ lẫn v2.
- Mọi mẫu đã kiểm tra độ trùng cụm 6 từ với dữ liệu huấn luyện, dev, test và tập thử thách: cao nhất 0,44 (trùng tên cơ quan), dưới ngưỡng loại 0,5; chỉ 5 mẫu trên 0,2.
- Dựng và đo bằng `ai_service/scripts/do_bo_doc_lap_200.py`; điểm từng mẫu ở `results/doc_lap_200_diem.csv`, tổng hợp ở `results/doc_lap_200_bao_cao.json`. Bộ dữ liệu đã đóng băng: không chỉnh lại theo kết quả.

## Kết quả (khoảng tin cậy Wilson 95% trong ngoặc)
Mô hình đơn lẻ, ngưỡng tau1 = 0,06 (cảnh báo) và tau2 = 0,68 (mức Cao):
| Chỉ số | Bản cũ | v2 |
|---|---|---|
| AUC / PR-AUC | 0,848 / 0,854 | 0,940 / 0,952 |
| Tin giả bị bắt, từ Trung bình | 40% (31-50) | 69% (59-77) |
| ... giọng giật gân | 74% (60-84) | 100% (93-100) |
| ... giọng hành chính | 6% (2-16) | 38% (26-52) |
| Tin giả bị bắt, mức Cao | 7% (3-14) | 51% (41-61) |
| Tin thật báo nhầm (100 mẫu) | 2% (1-7) | 1% (0-5) |
| ... câu đời thường (20 mẫu) | 10% (3-30) | 5% (1-24) |

Toàn hệ thống với v2 (luật mẫu, đối chiếu bằng chứng, phân tích từng câu; Gemini tắt): tin giả từ Trung bình trở lên 71% (giật gân 100%, hành chính 42%); mức Cao 51%; câu đời thường thật báo nhầm 5%.

## Kết luận
- v2 tốt hơn bản cũ trên dữ liệu chưa ai thấy, ở mọi nhóm tin giả, mà không tăng báo nhầm.
- Điểm yếu còn lại rõ nhất: tin giả viết giọng hành chính, trung tính. v2 bắt khoảng 38% (toàn hệ thống 42%), nghĩa là còn bỏ lọt hơn một nửa. Các tầng đối chiếu và luật của hệ thống chỉ bù thêm vài mẫu vì tin giả bịa không có nguồn để đối chiếu.

## Giới hạn
- 100 tin giả do một người viết, không phải tin giả thu từ mạng, và cùng người đã viết phần mẫu tổng hợp dùng để huấn luyện v2: lợi thế của v2 (nhất là 100% ở giọng giật gân) có thể bị thổi phồng.
- 80 mẫu thật là văn phong báo chí và trường học trang trọng, dễ với mọi mô hình; chỉ 20 mẫu đời thường nên khoảng tin cậy của báo nhầm trên văn bản đời thường rất rộng.
- Với mẫu thật lấy từ bài trong kho bằng chứng, phép đo toàn hệ thống có lợi thế tự đối chiếu, vì thế mức toàn hệ thống chỉ báo cho tin giả và câu đời thường.
- 100 mẫu mỗi lớp cho khoảng tin cậy rộng (khoảng ±10 điểm phần trăm).

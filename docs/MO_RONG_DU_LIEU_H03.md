# Thử mở rộng dữ liệu cho mô hình tin giả (H03, 30/11/2026)

## Dữ liệu bổ sung (data/mo_rong_h03/)
- 100 tin giả viết tay: 70 giọng hành chính (đúng điểm yếu đã biết) và 30 giọng giật gân.
- 100 tin thật lấy từ nguồn chính thống chưa dùng để huấn luyện (ĐH Kỹ thuật Công nghiệp, Báo Thái Nguyên, Nhân Dân, ĐHQGHN, ĐH Nông Lâm, ICTU, trang tuyển sinh), trong đó 69 "mẫu khó" chứa từ về học phí, quyết định, toàn bộ, tất cả, tăng, giảm... để mô hình không học lối tắt "từ ngữ hành chính là tin giả".
- Đã kiểm tra không trùng dữ liệu huấn luyện, dev, test, tập thử thách (độ trùng cụm 6 từ dưới 0,5) và không trùng bộ đo độc lập 200 mẫu (dưới 0,3), bộ này được giữ nguyên để đo.
- Dựng bằng `ai_service/scripts/dung_mau_mo_rong_h03.py`; mẫu ở `mau_mo_rong_h03.csv` và `du_lieu.jsonl` (định dạng đầu vào của hậu trường huấn luyện).

## Kết quả huấn luyện lại (hậu trường huấn luyện, từ mô hình v2 đang chạy)
| | v2 (đang chạy) | Ứng viên 1 | Ứng viên 2 (sửa phần ôn lại) |
|---|---|---|---|
| ReINTEL test: bắt tin giả (recall) | 88,2% | 94,1% | 94,1% |
| ReINTEL test: PR-AUC | 0,817 | 0,827 | 0,823 |
| Tin chính thống bị gắn cờ (1.281 bài) | 4,0% | 8,4% | 9,8% |
| Tập thử thách 38 câu: gắn cờ | 42% | 71% | 71% |
| Bộ độc lập: bắt tin giả giọng hành chính | 38% | 94% | 98% |
| Bộ độc lập: câu đời thường thật bị báo nhầm | 5% | 50% | 50% |
| Kết luận của hậu trường | | KHÔNG ĐẠT | KHÔNG ĐẠT |

Ứng viên 2 khác ứng viên 1 ở chỗ thêm 800 bình luận đời thường (không phải tin giả) vào phần mẫu ôn lại, sau khi ứng viên 1 làm câu đời thường bị báo nhầm tăng mạnh. Đây là một điều chỉnh sau khi thấy kết quả (chỉ thử hai lần, không tìm tham số cho tới khi qua tiêu chí).

## Kết luận
- Không triển khai: cả hai ứng viên vi phạm tiêu chí "không làm tăng báo nhầm quá dung sai" (tin chính thống bị gắn cờ tăng từ 4,0% lên 8,4-9,8%, dung sai +2 điểm phần trăm). Hậu trường đã chặn đúng. Mô hình đang chạy vẫn là deploy_fake_v2.
- Con số bắt 94-98% tin giả giọng hành chính trên bộ độc lập KHÔNG đáng tin: 70 tin giả bổ sung và 50 tin giả của bộ đo cùng do một người viết, theo cùng mẫu câu ("... thông báo ... toàn bộ ... sẽ bị ..."), nên mô hình học thuộc cách viết đó thay vì học cách nhận ra tin giả. Dấu hiệu rõ: cùng lúc câu đời thường thật bị báo nhầm tăng từ 5% lên 50% (10/20) và tin chính thống bị gắn cờ tăng.
- Bài học: thêm tin giả TỔNG HỢP của cùng một người không cải thiện khả năng nhận diện tin giả thật; phải có tin giả thu thập từ thực tế, nhiều người viết, nhiều kiểu diễn đạt.

## Hướng tiếp theo (cần dữ liệu thật)
- Thu tin giả đã được cơ quan chức năng hoặc trang kiểm chứng xác nhận (ví dụ nhận định bị bác bỏ trong các bài kiểm chứng đã thu thập), mỗi mẫu một nguồn rõ ràng, thay vì tự viết.
- Nhờ nhiều người cùng viết tin giả theo các kiểu khác nhau (không dùng một khuôn câu).
- Giữ bộ đo độc lập tách biệt, không dùng để chọn tham số, và bổ sung một phần mẫu do người khác (hội đồng, bạn bè) đưa ra.

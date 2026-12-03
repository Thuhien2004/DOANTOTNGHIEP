# Dữ liệu huấn luyện lần 2 (nhánh tin giả v2, nhánh độc hại v3 thử nghiệm)

Ngày: 25/11/2026. Không động vào bản H01.

## Vì sao làm
Mô hình tin giả gốc chỉ học từ 3.101 bài ReINTEL (bài đăng mạng xã hội, chỉ 17% là tin giả). Đo lại cho thấy:
gắn cờ Trung bình trở lên cho 87% bình luận ViHSD và 80% bình luận ViCTSD (vốn không phải tin giả), chỉ đưa 1/17 câu tin giả thử thách lên mức Cao,
và bắt 37% dữ liệu lừa đảo tổng hợp.

## Nhánh tin giả: deploy_fake_v2 (ĐÃ BẬT, FAKE_MODEL_NAME trong ai_service/.env)
Dữ liệu huấn luyện (8.402 mẫu, 776 tin giả): ReINTEL công khai (ReliableAI/ReINTEL + truongpdd/vslp_2020_ReIntel, bỏ trùng, chia lại 70/15/15),
tin chính thống đã thu thập (nhãn 0), dữ liệu tổng hợp có mục tiêu (488 mẫu, chia theo mẫu câu), bình luận đời thường ViHSD/ViCTSD (3.000 mẫu, nhãn 0).
Không dùng câu khẳng định ViFactCheck: câu "bị bác bỏ" là bản sửa nhẹ của câu đúng, chỉ nhìn câu thì AUC 0,59 (gần ngẫu nhiên), chỉ thêm nhiễu.

Giữ nguyên tau1 = 0,06, tau2 = 0,68 chung của hệ thống; điểm mô hình được ánh xạ affine trên logit sao cho hai ngưỡng này rơi vào hai điểm vận hành
(bắt >= 90% tin giả; độ chính xác >= 80%, trên dev gộp). Tham số nằm trong models/deploy_fake_v2/hieu_chuan.json.

| Chỉ số (tập kiểm tra) | Gốc | Mới |
|---|---|---|
| Bình luận ViHSD bị gắn cờ Trung bình trở lên / Cao | 87,9% / 10,1% | 6,1% / 1,8% |
| Bình luận ViCTSD bị gắn cờ Trung bình trở lên / Cao | 80,1% / 9,2% | 7,7% / 1,0% |
| Tin chính thống bị gắn cờ Trung bình trở lên | 5,7% | 4,1% |
| Thử thách: tin giả đạt Trung bình / đạt Cao (17 câu) | 76% / 6% | 94% / 94% |
| Thử thách: câu thật bị gắn cờ (21 câu) | 14% | 0% |
| ReINTEL test: PR-AUC / recall tại tau1 / precision tại tau1 | 0,901* / 0,95* / 0,76* | 0,817 / 0,88 / 0,48 |

(*) Số của mô hình gốc trên ReINTEL BỊ THỔI PHỒNG: cách chia cũ (trên Google Drive) không dựng lại được, và mô hình gốc đã thấy khoảng 70% các bài
trong tập kiểm tra mới. Số của mô hình mới là ước lượng không thiên lệch. Muốn so sánh đúng cần tệp data/split/reintel_golden.csv cũ.

## Hạn chế cần nói rõ
- Tập thử thách (38 câu) và dữ liệu tổng hợp do cùng một người viết, nên kết quả 16/17 có thể lạc quan so với tin giả ngoài đời.
  Câu T2 (mạo danh nhân viên ngân hàng xin mã xác thực, văn phong hội thoại) vẫn bị bỏ sót ở mức Cao.
- Giả định bình luận đời thường không phải tin giả (có thể có ngoại lệ hiếm).
- Trên bài đăng kiểu ReINTEL, mô hình mới vẫn gắn cờ khoảng 19% bài thật ở mức Trung bình trở lên (độ chính xác tại tau1 chỉ 0,48), do mục tiêu không bỏ sót.
- Điểm của tin giả rõ ràng gần 1,0: mô hình rất tự tin, mức Trung bình hiếm khi xuất hiện cho tin giả.

## Nhánh độc hại v3 (thêm ViCTSD): CHƯA ĐẠT, KHÔNG BẬT
models/deploy_toxic_v3 (kèm hieu_chuan.json) được giữ để tham khảo; nhánh độc hại vẫn dùng deploy_toxic_v2.
Cải thiện rõ trên bình luận báo chí (ViCTSD: PR-AUC 0,377 lên 0,557; recall tại tau2 0,14 lên 0,39), nhưng không đạt hai tiêu chí đặt trước:
Macro-F1 ViHSD test 0,663 (thấp hơn v2 0,673 quá 0,01) và recall tại tau1 trên ViCTSD test 0,70 (yêu cầu 0,75).
Đáng ngại hơn: v3 gắn mức Cao cho một lời chê phim lịch sự ("kịch bản khá nhạt"), v2 thì không.

## Đổi hoặc quay lại mô hình
Sửa ai_service/.env: FAKE_MODEL_NAME=deploy_fake (bản gốc) hoặc deploy_fake_v2; TOXIC_MODEL_NAME=deploy_toxic_v2 (hoặc deploy_toxic_v3, deploy_toxic).
Khởi động lại Dịch vụ AI. Bản lần 1 của mô hình tin giả (chưa có bình luận đời thường, kém hơn) lưu ở models/deploy_fake_v2_lan1 chỉ để làm tài liệu.

## Tái lập
ai_service/scripts: du_lieu_tong_hop_tin_gia.py, tap_thu_thach_tin_gia.py, huan_luyen_tin_gia_v2.py, huan_luyen_doc_hai_v3.py (dừng Dịch vụ AI trước khi chạy).
Báo cáo số liệu: results/tin_gia_v2_bao_cao.json, results/tin_gia_v2_lan1_bao_cao.json, results/doc_hai_v3_bao_cao.json.

# Nguồn đối chiếu ngoài

Ngoài bộ dữ liệu ViFactCheck cố định, Dịch vụ AI đối chiếu thêm với các bài thu thập từ nguồn bên ngoài, lưu ở `data/nguon_ngoai/corpus.jsonl`.

## Hai loại nguồn

| Loại | Nguồn | Cách dùng |
|---|---|---|
| CHINH_THONG | **Trang của Trường ĐH Kỹ thuật Công nghiệp Thái Nguyên (tnut.edu.vn, admission.tnut.edu.vn)**, baochinhphu.vn, VnExpress (thời sự, pháp luật, sức khỏe), Thanh Niên (thời sự, sức khỏe), Tuổi Trẻ (thời sự) | Gộp vào chỉ mục BM25 cùng ViFactCheck, đi qua suy luận NLI (phù hợp / mâu thuẫn / không tìm thấy) |
| KIEM_CHUNG | tingia.gov.vn (Trung tâm Xử lý tin giả), Tuổi Trẻ mục Giả - Thật | Chỉ hiển thị thêm trong phần bằng chứng, **không đổi mức rủi ro** |

Lý do tách riêng: bài kiểm chứng thường nhắc lại chính nội dung tin giả để bác bỏ, nên nếu đưa qua NLI thì tin giả có thể bị coi nhầm là "phù hợp". Ngưỡng liên quan của bài kiểm chứng là 0,5 (điểm BM25 chuẩn hóa), chọn bằng các câu thử: bài liên quan đạt 0,51 đến 0,73, câu không liên quan tối đa 0,30.

## Làm mới kho bài

Chạy trong thư mục `backend`:

    python scripts/thu_thap_nguon_ngoai.py                   thu thập mọi nguồn (mặc định tối đa 40 bài mới mỗi nguồn)
    python scripts/thu_thap_nguon_ngoai.py --nguon tingia    chỉ một nguồn
    python scripts/thu_thap_nguon_ngoai.py --xem-truoc       chỉ liệt kê, không ghi

Sau đó nạp lại chỉ mục mà không cần khởi động lại: `POST http://localhost:8001/ai/evidence/external/reload`. Số bài đang dùng xem ở `GET /health` (trường `external_articles`).

Bộ thu thập chỉ tải từ tên miền khai báo trong tệp, tuân thủ `robots.txt`, cách nhau tối thiểu 1 giây và bỏ qua trang lỗi. Mỗi nguồn có hạn mức riêng (`toi_da`: số bài mới tối đa mỗi lần chạy; `giu`: số bài giữ lại trong kho, áp dụng khi chạy với `--xoa-bai-cu`) để kho không phình mãi và thời gian khởi động Dịch vụ AI không tăng dần; nguồn của trường giữ nhiều hơn (1.200 bài) vì thông báo, quy chế của trường có giá trị lâu hơn tin báo (300 bài mỗi nguồn). Trang đã tải mà không dùng được được ghi vào `data/nguon_ngoai/bo_qua.json` và chỉ thử lại sau 30 ngày.

## Nguồn của Trường ĐH Kỹ thuật Công nghiệp Thái Nguyên

Để sinh viên đối chiếu tin nghi ngờ (lịch nghỉ, học phí, học bổng, bảo hiểm, tốt nghiệp, tuyển sinh...) với thông tin chính thức của trường. Hai nguồn trong bộ thu thập:

| Id | Trang | Nội dung lấy |
|---|---|---|
| `tnut` | tnut.edu.vn: mục Tin tức - Sự kiện (`/blog`), chín danh mục dành cho người học (đăng ký học, kế hoạch đào tạo, tốt nghiệp, cấp phát bằng, tiến độ học tập, học phí, học bổng, chế độ chính sách, bảo hiểm), `/dao-tao.html` và mục Công khai | Tiêu đề, danh mục và chữ trong trang (lịch tuần, thông báo, quy định) |
| `tnut_tuyensinh` | admission.tnut.edu.vn/thong-bao | Thông báo tuyển sinh (điểm trúng tuyển, học phí 2026-2027...) |

Các trang của trường không có RSS và sitemap đã cũ (tạo từ 09/2024), nên bộ thu thập đọc danh sách ở các trang mục (`/blog`, trang danh mục). Trang `tnut.edu.vn` không có `robots.txt` (trả 404, tức không hạn chế); bộ thu thập vẫn giãn cách 1 giây mỗi lần tải.

Khi đối chiếu, đoạn trích lấy từ kho này được gắn nhãn đầu dòng, ví dụ `[Trường ĐH Kỹ thuật Công nghiệp Thái Nguyên (tnut.edu.vn)] ...`, kèm địa chỉ bài gốc.

**Ưu tiên nguồn của trường:** hai nguồn của trường mang dấu `uu_tien` trong kho. Khi một câu hỏi vừa khớp đoạn của trường vừa khớp đoạn của báo, đoạn của trường thắng nếu (1) đạt ngưỡng "có bằng chứng" của bộ đối chiếu (tau = 0,36) và (2) điểm thô không dưới 70% điểm của đoạn tốt nhất trong kho (`TY_LE_UU_TIEN` trong [nguon_ngoai.py](../ai_service/app/engine/nguon_ngoai.py)). Ngược lại vẫn lấy đoạn điểm cao nhất. Ví dụ đã thử: câu "Họp Ban Thường trực … ngày 25/11/2026" và "Hiệu trưởng làm việc với công ty cổ phần cơ khí Phổ Yên" khớp đúng dòng lịch tuần của trường (điểm 0,5 đến 0,6); các thông báo học phí và bảo hiểm 2027 được dẫn đúng bài của trường.

Giới hạn của khâu truy hồi: BM25 dựa trên từ khóa nên câu diễn đạt lại khác nhiều so với văn bản gốc (ví dụ "trường cho sinh viên nghỉ học ngày 24/11" so với dòng "Nghỉ ngày Văn hóa Việt Nam") có thể khớp nhầm đoạn khác hoặc không đạt ngưỡng; thử tách mỗi hàng lịch thành một đoạn riêng chỉ cải thiện rất ít nên không áp dụng. Một tin bịa (ví dụ "miễn toàn bộ học phí") không có thông báo nào tương ứng thì kết quả là "không tìm thấy bằng chứng", chưa phải "mâu thuẫn".

**Dòng thông báo cho sinh viên:** kết quả kiểm tra (kể cả kết quả đã lưu và trang chia sẻ) có thêm trường `school_notice`, hiện thành một khung trên trang kết quả ([thong_bao_truong.py](../backend/app/services/thong_bao_truong.py)):
- `FOUND` ("Nguồn chính thức"): bằng chứng đối chiếu có bài của trường (tên miền `tnut.edu.vn` hoặc tên miền phụ). Khung nhắc mở thông báo gốc để đọc đủ.
- `NOT_FOUND` ("Lưu ý với tin về trường"): văn bản có vẻ nói về trường (nêu tên trường, hoặc nói "nhà trường", "phòng đào tạo"... cùng chủ đề sinh viên như học phí, nghỉ học, học bổng) mà đối chiếu xong không có bài nào của trường. Khung nói rõ đây không có nghĩa tin là sai (hệ thống chỉ có các thông báo đã thu thập, chưa đọc được tệp đính kèm) và hướng dẫn kiểm tra tại tnut.edu.vn hoặc hỏi phòng chức năng.
- Không hiện khi văn bản không liên quan đến trường, hoặc khi chưa đối chiếu xong (không kết luận "chưa tìm thấy" khi chưa tìm).
Nhận diện "tin về trường" dùng từ khóa nên có thể sót hoặc nhầm; khung có câu "bỏ qua nếu đây không phải tin về trường". Địa chỉ trong phần Bằng chứng nay là liên kết bấm mở được.

Giới hạn quan trọng: **nhiều thông báo của trường nhúng nội dung dưới dạng tệp PDF** (Google Drive hoặc tải lên trang). Với các bài này chỉ lấy được tiêu đề và danh mục (ghi chú trong dữ liệu: `chi_tieu_de`), chưa đọc được chữ bên trong PDF. Vì vậy tin nghi ngờ về chi tiết nằm trong PDF (ví dụ hạn chót nộp học phí là ngày nào) chưa kiểm chứng được, chỉ biết trường có ra thông báo về chủ đề đó. Đọc nội dung PDF (nhiều tệp là ảnh quét, cần OCR) là bước phát triển tiếp theo. Cổng sinh viên `portal.tnut.edu.vn` cần đăng nhập và `lms.tnut.edu.vn` là hệ thống học trực tuyến nên không đưa vào; các trang khoa (ví dụ fee.tnut.edu.vn) chưa đưa vào.

## Thu thập tự động hằng ngày

Các nguồn cấp RSS chỉ giữ vài chục bài gần nhất nên cần chạy đều đặn. Đặt lịch bằng Windows Task Scheduler (tác vụ `KiemTraTinGia-ThuThapNguon`, chạy dưới tài khoản hiện tại, không cần quyền quản trị):

    powershell -File backend\scripts\dat_lich_thu_thap.ps1                 đặt lịch lúc 06:30 mỗi ngày
    powershell -File backend\scripts\dat_lich_thu_thap.ps1 -Gio 21:15      đổi giờ
    powershell -File backend\scripts\dat_lich_thu_thap.ps1 -ChayNgay       đặt lịch và chạy thử một lần
    powershell -File backend\scripts\dat_lich_thu_thap.ps1 -Go             gỡ lịch

Mỗi lần chạy ([chay_thu_thap_hang_ngay.ps1](../backend/scripts/chay_thu_thap_hang_ngay.ps1)): thu thập bài mới, cắt kho theo hạn mức từng nguồn (`--xoa-bai-cu`), rồi gọi `/ai/evidence/external/reload` để Dịch vụ AI dùng bài mới ngay. Nếu Dịch vụ AI đang tắt thì chỉ thu thập, lần khởi động sau sẽ tự nạp. Máy tắt đúng giờ thì chạy bù khi bật lại; không chạy chồng hai lần; có mạng mới chạy. Kết quả ghi ở `data\nguon_ngoai\nhat_ky.log`.

## Cấu hình (ai_service/.env)

- `TU_NAP_MO_HINH=false`: không tự nạp mô hình khi khởi động (mặc định bật, nạp nền sau khi dịch vụ chạy).
- `NGUON_NGOAI_BAT=false`: tắt hoàn toàn nguồn ngoài, chỉ dùng ViFactCheck.
- `NGUON_NGOAI_DIR`: thư mục chứa `corpus.jsonl`.
- `GOOGLE_FACTCHECK_KEY`: khóa Google Fact Check Tools API (nguồn bổ sung, chỉ hiển thị). Đã thử: truy vấn tiếng Việt gần như không có kết quả, chủ yếu trả bài kiểm chứng tiếng Anh về chủ đề toàn cầu, nên nguồn này ít giá trị với tin trong nước.
- `TOXIC_MODEL_NAME`: tên thư mục mô hình độc hại (xem mục "Nhánh độc hại v2").

## Nhánh độc hại v2 (huấn luyện thêm bằng dữ liệu chính thống)

Mô hình độc hại gốc huấn luyện trên bình luận mạng xã hội (ViHSD) nên khoảng 48% tin chính thống bị gắn mức Trung bình. Mô hình `models/deploy_toxic_v2` huấn luyện lại đúng công thức mục 4.5 (PhoBERT-base-v2, 5 epoch, dừng sớm) và thêm các mẫu nhãn "không độc hại" từ kho bài ([huan_luyen_doc_hai_v2.py](../ai_service/scripts/huan_luyen_doc_hai_v2.py)). Dữ liệu chia theo bài nên bài ở tập kiểm tra không có trong huấn luyện; ViHSD dựng lại từ `visolex/ViHSD` (5.701 test, 2.328 dev) và mô hình gốc cho Macro-F1 0,672 trên tập này (báo cáo mục 4.5: 0,674).

| Chỉ số (tau1 = 0,06, tau2 = 0,68 giữ nguyên) | Mô hình gốc | v2 |
|---|---|---|
| Tin chính thống tập kiểm tra bị gắn Trung bình trở lên | 47,9% (đầu bài 32,4%) | 1,6% (đầu bài 0%) |
| ViHSD test: Macro-F1 | 0,672 | 0,673 |
| ViHSD test: recall / precision tại tau1 | 0,909 / 0,469 | 0,898 / 0,494 |
| ViHSD test: recall / precision tại tau2 | 0,585 / 0,766 | 0,634 / 0,769 |
| ViHSD test: PR-AUC của điểm độc hại | 0,764 | 0,742 |

Quá trình: lần chạy đầu khớp Platt cả mẫu tin chính thống nên recall tại tau1 tụt còn 0,834 (không đạt tiêu chí đặt trước: giảm không quá 0,03). Sau đó chỉ dịch hệ số chặn của Platt, dựa trên ViHSD dev, để recall dev tại tau1 trở lại 0,90 theo đúng nguyên tắc chọn tau1; số liệu trên là kết quả trên tập test. Chi tiết ở `results/doc_hai_v2_bao_cao.json`.

Bật/tắt: dòng `TOXIC_MODEL_NAME=deploy_toxic_v2` trong `ai_service/.env`. Xóa dòng này để quay lại mô hình gốc (mỗi mô hình có Platt riêng trong `hieu_chuan.json`, mô hình gốc dùng Platt chung trong `risk_thresholds.json`). Mô hình gốc không bị sửa. Chạy lại huấn luyện khi kho bài đã lớn hơn: `python scripts/huan_luyen_doc_hai_v2.py` (trong `ai_service`, dừng Dịch vụ AI trước để có đủ VRAM; khoảng 30 phút trên RTX 3050).

Giới hạn: số đo trên tin chính thống lấy từ cùng sáu nguồn với dữ liệu huấn luyện nên có thể lạc quan so với báo ở nguồn khác; chưa đo lại trên tập ngoài miền (OOD) của đồ án vì tệp dữ liệu đó không có trong máy; PR-AUC giảm nhẹ; tau1, tau2 dùng chung với nhánh tin giả nên không chỉnh riêng cho nhánh này.

## Giới hạn đã biết

- **Nhánh tin giả báo nhầm trên văn bản đời thường:** trên bình luận ViHSD, điểm tin giả (đã hiệu chỉnh) có trung vị 0,48, nên với bình luận mạng xã hội ngắn nhánh này thường cho Trung bình trở lên (88,5% trên ViHSD test). Mô hình tin giả huấn luyện trên bài đăng ReINTEL nên lệch miền. Với tin chính thống nhánh này vẫn báo nhầm khoảng 6,6%. Cách xử lý tương tự nhánh độc hại (thêm mẫu chính thống làm nhãn "không tin giả" khi huấn luyện lại) chưa làm.

## Sửa cách gộp điểm hai nhánh (Noisy-OR)

Lỗi: mỗi nhánh có một mức nền nhỏ (khoảng 0,02 đến 0,05). Ví dụ câu "Hôm nay tôi nấu cơm…" cho điểm tin giả 0,035 và độc hại 0,046, đều dưới tau1 = 0,06, nhưng điểm gộp 1 - (1 - 0,035)(1 - 0,046) = 0,079 vượt tau1 nên ra mức Trung bình. Nguyên nhân: tau1 được chọn và đo ở mục 4.7 khi coi điểm của mô-đun kia bằng 0, nên không tính đến việc hai mức nền cộng lại.

Sửa ([rui_ro.py](../ai_service/app/engine/rui_ro.py), `_p_quyet_dinh`): chỉ các nhánh đã tự đạt tau1 mới góp vào Noisy-OR dùng để chia mức. Các nhánh đã đạt tau1 vẫn được gộp như cũ (hai nhánh cùng 0,5 vẫn lên Cao); đối chiếu "mâu thuẫn" và luật mẫu vẫn nâng mức như cũ. Điểm `p_combined` báo cáo giữ là Noisy-OR đầy đủ nên theo dõi lệch dữ liệu không đổi. Cách sửa này làm hành vi khi chạy thật trùng với cách đồ án đã đo (mỗi mẫu chỉ có điểm của một nhánh), nên các số liệu đã báo cáo ở mục 4.7 vẫn đúng.

| Tập (điểm của cả hai nhánh) | Trung bình trở lên, trước | sau |
|---|---|---|
| Tin chính thống (tập kiểm tra, 1.281 đơn vị) | 34,9% | 6,6% |
| Tiêu đề thông báo của trường (250) | 55,2% | 1,2% |
| ViHSD test, độc hại: recall / precision | 1,000 / 0,180 | 0,991 / 0,201 |

Đánh đổi: các ca sát ranh giới có thể xuống một mức. Ví dụ câu tin giả về vắc xin có điểm tin giả 0,669 (ngưỡng Cao là 0,68) từng lên Cao nhờ cộng thêm mức nền độc hại 0,049 (gộp 0,685), nay ở Trung bình. Chưa đo được tác động lên recall của nhánh tin giả vì tệp nhãn ReINTEL không có trong máy; về lý thuyết bằng đúng số đã đo ở mục 4.7.

- Kho chỉ gồm các bài gần đây nên không phủ được mọi sự kiện; tin chưa có bài tương ứng vẫn ra "không tìm thấy bằng chứng".
- `moh.gov.vn` và `factcheck.vn` chưa đưa vào được vì máy chủ lỗi chứng chỉ TLS; `quochoi.vn` không trả nội dung cho bộ thu thập.
- Hãy xem điều khoản sử dụng của từng nguồn trước khi công bố lại nội dung đã thu thập.

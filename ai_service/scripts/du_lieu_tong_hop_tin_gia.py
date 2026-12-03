"""Dữ liệu TỔNG HỢP có mục tiêu cho nhánh tin giả: các kiểu nội dung mà ReINTEL gần như không có (lừa đảo chuyển tiền, mạo danh,
thông báo giả của trường, tin sức khỏe giả...) và các câu "tin thật" CÙNG CHỦ ĐỀ để mô hình học ranh giới thay vì học từ khóa.

Quy tắc dùng (ghi rõ trong báo cáo): đây là dữ liệu do người viết mẫu câu rồi điền chỗ trống, KHÔNG phải dữ liệu thu thập từ thực tế.
Chỉ dùng để huấn luyện và chỉnh ngưỡng; tuyệt đối không dùng để đo chất lượng cuối cùng. Chia train/dev theo MẪU CÂU (cùng một mẫu
không nằm ở cả hai tập) để dev không bị rò rỉ. Tập thử thách để đo nằm riêng ở tap_thu_thach_tin_gia.py.

Chạy: python scripts/du_lieu_tong_hop_tin_gia.py   ghi data/tong_hop/tin_gia_tong_hop.csv
"""
import hashlib
import random
import re
from pathlib import Path

import pandas as pd

GOC = Path(__file__).resolve().parents[2]
DUONG_DAN = GOC / "data" / "tong_hop" / "tin_gia_tong_hop.csv"
SEED = 7
SO_BIEN_THE_TIN_GIA, SO_BIEN_THE_TIN_THAT = 7, 7

CHO_TRONG = {  # chỗ trống
    "to_chuc": ["Nhà trường", "Phòng Đào tạo", "Ban giám hiệu nhà trường", "Phòng Công tác sinh viên", "Trường Đại học", "Khoa Điện tử", "Ban quản lý ký túc xá"],
    "ngan_hang": ["Vietcombank", "BIDV", "Techcombank", "Agribank", "MB Bank", "ngân hàng", "TPBank"],
    "co_quan": ["Công an phường", "Cục Thuế", "Bảo hiểm xã hội", "Tòa án nhân dân", "Công ty điện lực", "Viện kiểm sát", "Sở Y tế"],
    "tien": ["150.000 đồng", "200.000 đồng", "300.000 đồng", "500.000 đồng", "1 triệu đồng", "2 triệu đồng", "50.000 đồng", "3.500.000 đồng"],
    "loai_phi": ["phí xử lý hồ sơ", "phí kích hoạt", "phí bảo hiểm", "phí xác minh danh tính", "tiền đặt cọc", "phí vận chuyển", "thuế thu nhập", "phí đăng ký"],
    "ngay": ["23/11", "5/12", "15/1", "30/11", "2/9", "12/12", "20/10", "8/3"],
    "ngay2": ["29/11", "10/12", "22/1", "6/12", "9/9", "19/12", "27/10", "14/3"],
    "hoc_ky": ["1", "2", "hè"],
    "mon": ["Giải tích", "Vật lý đại cương", "Cơ sở dữ liệu", "Tiếng Anh", "Mạng máy tính", "Kỹ thuật lập trình", "Triết học Mác - Lênin"],
    "benh": ["ung thư", "tiểu đường", "viêm gan B", "gout", "huyết áp cao", "viêm xoang", "sỏi thận"],
    "thuc_pham": ["nước chanh ấm", "lá đu đủ", "tỏi ngâm mật ong", "nước gừng nóng", "giấm táo", "củ nghệ tươi", "trà lá ổi"],
    "noi": ["Hà Nội", "Thái Nguyên", "Đà Nẵng", "TP Hồ Chí Minh", "Nghệ An", "Cần Thơ", "Hải Phòng", "Quảng Ninh"],
    "thien_tai": ["bão cấp 14", "động đất mạnh", "lũ quét", "sóng thần", "vỡ đập thủy điện"],
    "chinh_sach": ["cấm toàn bộ xe máy vào nội thành", "tăng lương cơ sở gấp ba lần", "thu phí mọi tài khoản mạng xã hội", "xóa nợ ngân hàng cho mọi hộ dân",
                   "bắt buộc đổi toàn bộ căn cước công dân", "cấm sinh viên làm thêm", "thu tiền rác theo đầu người gấp năm lần"],
    "link": ["bit.ly/nhan-qua-2026", "tinyurl.com/ho-tro-gap", "xyz-uu-dai.top/nhan", "nhanquamienphi.click", "forms.gle/dangky-gap"],
    "so_nguoi": ["5", "10", "15", "20"],
    "uu_dai": ["miễn toàn bộ học phí", "tặng suất học bổng toàn phần", "hỗ trợ 5 triệu đồng", "tặng laptop miễn phí", "xét tuyển thẳng không cần thi", "hoàn trả 100% học phí"],
    "viec": ["đặt đơn hàng online", "thả tim video", "chốt đơn cho cửa hàng", "đánh giá sản phẩm", "tuyển cộng tác viên nhập liệu"],
    "luong": ["300.000 đồng", "500.000 đồng", "800.000 đồng", "1 triệu đồng", "20 triệu đồng một tháng"],
    "ly_do": ["dịch bệnh", "hệ thống lỗi", "kiểm tra đột xuất", "sửa chữa cơ sở vật chất", "có sinh viên nhiễm bệnh", "an ninh"],
}

# ---------------- TIN GIẢ / LỪA ĐẢO / TIN ĐỒN (nhãn 1) ----------------
TIN_GIA = {
    "lua_dao_chuyen_tien": [
        "{to_chuc} thông báo {uu_dai} cho mọi sinh viên, chỉ cần chuyển {tien} {loai_phi} vào số tài khoản {stk} để được xét duyệt.",
        "Chúc mừng bạn đã được chọn nhận {uu_dai}. Vui lòng chuyển {tien} {loai_phi} vào tài khoản {stk} trong hôm nay, quá hạn sẽ bị hủy suất.",
        "Để nhận khoản hỗ trợ, bạn cần nộp trước {tien} {loai_phi}. Chuyển khoản theo số {stk} rồi nhắn tin xác nhận cho cán bộ phụ trách.",
        "Thông báo khẩn: tài khoản của bạn có giao dịch bất thường, hãy chuyển {tien} {loai_phi} vào số {stk} để {ngan_hang} mở khóa ngay.",
        "Hồ sơ của bạn đã đạt, nhưng muốn nhận quyết định cần đóng {loai_phi} {tien}. Nộp qua tài khoản {stk}, không nộp sẽ mất quyền lợi vĩnh viễn.",
        "Ưu đãi chỉ dành cho {so_nguoi} người đầu tiên: đóng {tien} {loai_phi} vào số {stk} là được {uu_dai}, chậm chân sẽ hết suất.",
    ],
    "mao_danh_co_quan": [
        "{co_quan} gọi điện báo bạn liên quan đến một vụ án, yêu cầu chuyển toàn bộ tiền vào tài khoản an toàn {stk} để phục vụ điều tra, không được nói với ai.",
        "Nhân viên {co_quan} thông báo bạn nợ {loai_phi}, phải chuyển {tien} vào số {stk} trong 2 giờ nếu không sẽ bị khởi tố.",
        "Tin nhắn từ {ngan_hang}: tài khoản của bạn sắp bị khóa, bấm vào {link} và nhập mã OTP để xác minh ngay.",
        "{co_quan} yêu cầu cung cấp số căn cước, mã OTP và mật khẩu ngân hàng qua điện thoại để xử lý hồ sơ của bạn.",
        "Bạn nhận được cuộc gọi từ người tự xưng là cán bộ {co_quan}, bảo cài ứng dụng lạ và chia sẻ màn hình để kiểm tra tài khoản.",
    ],
    "trung_thuong_viec_lam": [
        "Chúc mừng số điện thoại của bạn trúng thưởng 50 triệu đồng, bấm {link} và đóng {tien} {loai_phi} để nhận giải.",
        "Tuyển cộng tác viên {viec}, thu nhập {luong}, không cần kinh nghiệm. Chuyển {tien} đặt cọc vào số {stk} để nhận nhiệm vụ đầu tiên.",
        "Làm việc tại nhà chỉ {viec}, nhận ngay {luong} mỗi ngày. Nạp trước {tien} để mở tài khoản làm nhiệm vụ, rút tiền sau mỗi ca.",
        "Bạn là khách hàng may mắn trong chương trình tri ân, nhận ngay quà tặng bằng cách nhập thông tin thẻ tại {link}.",
        "Việc nhẹ lương cao: {viec}, trả {luong}, nhưng phải đóng {loai_phi} {tien} trước. Liên hệ ngay qua Zalo để giữ chỗ.",
    ],
    "thong_bao_gia_truong": [
        "Khẩn cấp: {to_chuc} thông báo toàn bộ sinh viên nghỉ học từ {ngay} đến {ngay2} do {ly_do}, ai đến lớp sẽ bị ghi vắng.",
        "{to_chuc} thông báo sinh viên chưa nộp {loai_phi} {tien} trước ngày {ngay} sẽ bị xóa tên khỏi danh sách và buộc thôi học.",
        "Lộ đề thi môn {mon}, nhà trường quyết định hủy kết quả và thi lại toàn bộ vào {ngay}, sinh viên không được hỏi lại.",
        "{to_chuc} vừa thông báo cắt toàn bộ học bổng của học kỳ {hoc_ky}, ai muốn giữ lại phải chuyển {tien} {loai_phi} vào số {stk}.",
        "Nghe nói {to_chuc} sẽ cho cả trường nghỉ hết tháng này vì {ly_do}, nhưng chưa có văn bản chính thức, mọi người cứ chia sẻ rộng rãi.",
        "{to_chuc} thông báo từ ngày {ngay} sinh viên phải nộp thêm {tien} {loai_phi} mới được dự thi môn {mon}, nộp qua tài khoản cá nhân {stk}.",
        "Thông báo mới: điểm thi môn {mon} của cả khóa sẽ bị trừ 3 điểm vì {ly_do}, sinh viên không có quyền khiếu nại.",
        "Trường chuyển toàn bộ lịch học sang hình thức nghỉ không thời hạn từ {ngay}, đây là thông tin nội bộ chưa công bố, đừng để ai biết.",
    ],
    "suc_khoe_gia": [
        "{thuc_pham} chữa khỏi hoàn toàn bệnh {benh} chỉ sau 7 ngày, các bác sĩ đang cố tình giấu chuyện này, hãy chia sẻ ngay!",
        "Bộ Y tế xác nhận uống {thuc_pham} mỗi sáng diệt sạch tế bào {benh}, không cần đi bệnh viện hay dùng thuốc.",
        "Cảnh báo: vắc xin chứa vi mạch theo dõi con người, nhà nước đã giấu thông tin này suốt nhiều năm. Chia sẻ cho {so_nguoi} người thân ngay.",
        "Chuyên gia nước ngoài vừa công bố chỉ cần dùng {thuc_pham} là bỏ được thuốc điều trị {benh}, ai dùng thuốc tây đều bị hại.",
        "Bài thuốc gia truyền từ {thuc_pham} chữa dứt điểm {benh}, đã cứu hàng nghìn người, chỉ cần đặt mua qua {link} với giá {tien}.",
        "Không được tiêm phòng cho trẻ vì 90% trẻ tiêm bị biến chứng nặng, Bộ Y tế đang che giấu số liệu thật.",
    ],
    "tin_don_thien_tai_an_ninh": [
        "Chia sẻ gấp: {noi} sắp có {thien_tai}, chính quyền cố tình giấu không thông báo, ai đọc được hãy báo cho mọi người ngay.",
        "Bắt cóc trẻ em bằng xe tải màu trắng đang xuất hiện tại {noi}, đã mất tích {so_nguoi} cháu, ai nhìn thấy hãy chia sẻ nhanh.",
        "Nguồn tin nội bộ cho biết {noi} sẽ phong tỏa hoàn toàn từ ngày {ngay} vì {ly_do}, mọi người đi mua lương thực ngay.",
        "Vừa xảy ra {thien_tai} tại {noi}, hàng trăm người chết nhưng truyền thông không dám đưa tin, hãy lan truyền để mọi người biết.",
        "Cảnh báo hàng chợ ở {noi} bị tiêm hóa chất độc, ăn vào sẽ tử vong, đài báo không dám nói, chia sẻ cho {so_nguoi} người.",
    ],
    "chinh_sach_gia": [
        "Từ ngày {ngay}, Chính phủ chính thức {chinh_sach}, ai không tuân thủ sẽ bị phạt nặng, mọi người nhớ chia sẻ.",
        "Thông tin mới nhất: nhà nước sẽ {chinh_sach} từ tháng sau, văn bản đã ký nhưng chưa công bố vì sợ người dân phản ứng.",
        "Chính phủ phát tiền hỗ trợ cho mọi người dân, bấm vào {link} nhập thông tin cá nhân và số tài khoản để nhận ngay.",
        "Quyết định mới: {chinh_sach}, áp dụng ngay không cần thông báo trước, nguồn tin từ người quen làm trong cơ quan nhà nước.",
    ],
    "day_chuyen_lan_truyen": [
        "Hãy chia sẻ tin này cho {so_nguoi} người trong vòng 1 giờ, nếu không tài khoản của bạn sẽ bị khóa và gặp xui xẻo cả tháng.",
        "Tin cực sốc, đừng bỏ qua: đọc xong mà không chia sẻ là bạn đang hại người thân, gửi ngay cho {so_nguoi} nhóm.",
        "Bác sĩ nói như vậy nhưng truyền hình không dám phát. Ai cũng cần biết, gửi hết danh bạ của bạn đi.",
    ],
}

# ---------------- TIN THẬT / BÌNH THƯỜNG CÙNG CHỦ ĐỀ (nhãn 0) ----------------
TIN_THAT = {
    "thong_bao_that_truong": [
        "{to_chuc} thông báo kế hoạch tổ chức kỳ thi kết thúc học phần học kỳ {hoc_ky} từ ngày {ngay} đến ngày {ngay2}, lịch chi tiết đăng trên trang thông tin của trường.",
        "Sinh viên có nguyện vọng chuyển ngành xin nộp đơn tại Phòng Đào tạo trước ngày {ngay}, hồ sơ nộp trực tiếp và không thu lệ phí xét hồ sơ.",
        "{to_chuc} thông báo kết quả xét học bổng học kỳ {hoc_ky}, danh sách được niêm yết công khai và đăng trên cổng thông tin sinh viên.",
        "Lớp học môn {mon} ngày {ngay} chuyển sang phòng học khác theo thông báo của khoa, sinh viên theo dõi thời khóa biểu cập nhật.",
        "{to_chuc} thông báo lịch tiêm vắc xin phòng bệnh cho sinh viên do trạm y tế tổ chức vào ngày {ngay}, sinh viên tham gia tự nguyện.",
        "Sinh viên cần hoàn thành học phí học kỳ {hoc_ky} theo hướng dẫn trên cổng thông tin, mọi khoản thu đều có thông báo chính thức của nhà trường.",
        "Buổi tư vấn việc làm cho sinh viên sắp tốt nghiệp diễn ra vào ngày {ngay} tại hội trường, sinh viên đăng ký qua đoàn trường và không mất phí.",
        "{to_chuc} thông báo gia hạn thời gian nộp học phí học kỳ {hoc_ky} đến hết ngày {ngay2}, sinh viên nộp qua cổng thông tin của trường.",
        "Lịch thi kết thúc học phần môn {mon} đã được đăng trên cổng thông tin sinh viên, sinh viên xem phòng thi và giờ thi tại đó.",
        "Theo kế hoạch năm học, sinh viên được nghỉ lễ theo lịch chung của Bộ Giáo dục và Đào tạo, học bù theo thông báo của khoa.",
        "{to_chuc} thông báo danh sách sinh viên đủ điều kiện xét học bổng khuyến khích học tập học kỳ {hoc_ky}, sinh viên có thắc mắc liên hệ phòng chức năng trong giờ hành chính.",
        "Phòng Đào tạo nhắc sinh viên đăng ký học phần trước ngày {ngay}, việc đăng ký thực hiện trên hệ thống trực tuyến, không thu phí.",
        "Nhà trường tổ chức buổi gặp mặt giải đáp thắc mắc về chuẩn đầu ra ngoại ngữ vào ngày {ngay}, sinh viên đăng ký tham dự qua email của khoa.",
        "Thời khóa biểu học kỳ {hoc_ky} đã được cập nhật, sinh viên kiểm tra lại lịch học và báo cho cố vấn học tập nếu có trùng lịch.",
        "{to_chuc} thông báo bảo trì hệ thống học trực tuyến vào ngày {ngay}, sinh viên không cần thực hiện thao tác nào và có thể truy cập lại sau khi bảo trì.",
    ],
    "tin_chinh_thong_dung": [
        "Tại cuộc họp báo, đại diện {co_quan} cho biết các thông tin lan truyền trên mạng xã hội về việc này là không chính xác và đề nghị người dân chờ thông báo chính thức.",
        "{co_quan} đã công bố số điện thoại đường dây nóng để tiếp nhận phản ánh của người dân, thông tin được đăng công khai trên cổng thông tin điện tử.",
        "Theo thông báo của Bộ Giáo dục và Đào tạo, thí sinh đăng ký dự thi trực tuyến từ ngày {ngay} đến ngày {ngay2} và không phải nộp thêm khoản phí nào ngoài lệ phí quy định.",
        "Tại {noi}, lực lượng chức năng đã di dời người dân ra khỏi vùng nguy hiểm trước khi {thien_tai} đổ bộ, chưa ghi nhận thiệt hại về người.",
        "{co_quan} thông tin mức xử phạt đối với hành vi vi phạm đã được quy định trong nghị định có hiệu lực từ đầu năm, người dân có thể tra cứu văn bản gốc.",
        "Hội nghị tổng kết năm học tại {noi} ghi nhận kết quả tốt nghiệp trung học phổ thông tăng nhẹ so với năm trước theo báo cáo của sở giáo dục.",
        "Ngân hàng Nhà nước khuyến cáo người dân chỉ giao dịch qua ứng dụng chính thức của {ngan_hang} và không bấm vào đường dẫn lạ gửi qua tin nhắn.",
        "Sở Giáo dục và Đào tạo {noi} công bố kế hoạch tổ chức kỳ thi, thí sinh theo dõi thông tin trên cổng thông tin chính thức của sở.",
        "Theo dự báo của đài khí tượng thủy văn, {noi} có mưa vừa đến mưa to trong những ngày tới, người dân cần theo dõi bản tin cảnh báo.",
        "Bộ Giáo dục và Đào tạo cho biết kỳ thi sẽ diễn ra theo đúng lịch đã công bố, thí sinh không cần lo lắng trước các tin đồn.",
        "{co_quan} cho biết đã tiếp nhận hồ sơ của người dân và sẽ trả kết quả trong thời hạn quy định, thủ tục không thu thêm khoản phí nào.",
        "Ngân hàng Nhà nước thông tin lãi suất điều hành không thay đổi trong kỳ này, các ngân hàng thương mại tiếp tục niêm yết lãi suất công khai.",
        "UBND {noi} đã họp triển khai nhiệm vụ cuối năm và yêu cầu các sở ngành đẩy nhanh tiến độ giải ngân các dự án đầu tư công.",
        "Cục An toàn thông tin cho biết số vụ lừa đảo trực tuyến được xử lý trong năm tăng so với cùng kỳ, người dân cần nâng cao cảnh giác.",
    ],
    "loi_khuyen_dung": [
        "Người bị {benh} nên ăn uống điều độ, hạn chế đồ chiên rán và theo dõi chỉ số sức khỏe theo hướng dẫn của bác sĩ điều trị.",
        "Bộ Y tế cho biết {thuc_pham} chưa có bằng chứng khoa học nào chứng minh có thể chữa bệnh {benh}, người bệnh cần điều trị theo phác đồ của cơ sở y tế.",
        "Khi nghi ngờ mắc {benh}, người dân nên đi khám tại cơ sở y tế có chuyên môn thay vì tự điều trị theo các bài thuốc truyền miệng.",
        "Bộ Y tế khuyến cáo người dân rửa tay thường xuyên, đeo khẩu trang nơi đông người và đến cơ sở y tế khi có dấu hiệu bệnh.",
        "Các bác sĩ khuyên người bệnh {benh} cần tái khám định kỳ, dùng thuốc theo đơn và không tự ý ngừng thuốc.",
        "Trẻ em cần được tiêm chủng đầy đủ theo lịch của chương trình tiêm chủng mở rộng, phụ huynh liên hệ trạm y tế để được hướng dẫn.",
        "Uống đủ nước, ngủ đủ giấc và vận động vừa phải giúp cơ thể khỏe mạnh, không có loại thực phẩm đơn lẻ nào chữa khỏi hoàn toàn bệnh {benh}.",
        "Chuyên gia dinh dưỡng cho rằng {thuc_pham} có thể là một phần của chế độ ăn lành mạnh nhưng không thay thế thuốc điều trị.",
    ],
    "canh_bao_lua_dao_that": [
        "Người dân nhận được cuộc gọi tự xưng là {co_quan} yêu cầu chuyển tiền nên cúp máy và liên hệ trực tiếp cơ quan đó qua số điện thoại chính thức để xác minh.",
        "Cơ quan công an nhắc nhở thanh niên cảnh giác với lời mời làm nhiệm vụ online nhận hoa hồng cao, đây là thủ đoạn lừa đảo phổ biến hiện nay.",
        "{to_chuc} khẳng định không thu bất kỳ khoản phí nào qua tài khoản cá nhân, mọi khoản thu đều theo thông báo công khai của nhà trường.",
        "{co_quan} khuyến cáo người dân không chuyển tiền cho người lạ và không cung cấp mã OTP, mật khẩu cho bất kỳ ai qua điện thoại.",
        "Nhà trường nhắc sinh viên cảnh giác với các tin nhắn mạo danh yêu cầu chuyển khoản, mọi khoản thu đều được thông báo công khai trên cổng thông tin.",
        "Cơ quan chức năng cảnh báo thủ đoạn gọi điện giả danh cán bộ để chiếm đoạt tài sản, người dân gặp trường hợp này nên báo ngay cho công an gần nhất.",
        "{ngan_hang} thông báo không bao giờ yêu cầu khách hàng cung cấp mã OTP hay chuyển tiền vào tài khoản lạ qua tin nhắn hoặc điện thoại.",
        "Công an cho biết đã bắt giữ nhóm đối tượng lừa đảo chiếm đoạt tài sản bằng cách mạo danh nhân viên ngân hàng, vụ việc đang được điều tra mở rộng.",
        "Các trường đại học đồng loạt phát đi khuyến cáo sinh viên không nộp tiền cho những người hứa hẹn xin việc hoặc xét tuyển thẳng.",
    ],
    "thong_tin_dich_vu_that": [
        "Hệ thống đăng ký học trực tuyến sẽ mở từ 8 giờ ngày {ngay}, sinh viên đăng nhập bằng tài khoản được cấp, không cần cung cấp thêm thông tin cá nhân.",
        "{co_quan} thông báo thời gian làm việc trong dịp lễ, người dân có nhu cầu giải quyết thủ tục xin liên hệ trước để được hướng dẫn.",
        "{ngan_hang} thông báo điều chỉnh biểu phí dịch vụ từ ngày {ngay}, chi tiết được niêm yết tại quầy giao dịch và trên trang chủ chính thức.",
        "{ngan_hang} thông báo bảo trì hệ thống từ 0 giờ đến 4 giờ ngày {ngay}, khách hàng không cần thực hiện thao tác nào.",
        "Công ty điện lực thông báo lịch ngừng cấp điện để bảo dưỡng đường dây tại {noi} vào ngày {ngay}, thông tin được đăng công khai trên trang chính thức.",
        "Thư viện nhà trường mở cửa phục vụ sinh viên từ thứ Hai đến thứ Sáu, thẻ thư viện được cấp miễn phí cho sinh viên năm nhất.",
        "Bảo hiểm xã hội thông báo thời hạn đóng bảo hiểm y tế cho học sinh sinh viên, việc đóng thực hiện qua nhà trường theo hướng dẫn.",
    ],
    "doi_thuong": [
        "Tuần này mình bận làm đồ án môn {mon}, hẹn cuối tuần mình đi cà phê với mấy bạn nhé.",
        "Thầy ơi, em xin phép hỏi về bài tập môn {mon} hạn nộp ngày {ngay}, em có thể gửi bản nháp trước để thầy góp ý được không ạ?",
        "Mình thấy học nhóm hiệu quả hơn học một mình, nhất là với môn {mon}, mỗi người phụ trách một phần rồi cùng ôn lại.",
        "Nhà mình ở {noi}, cuối tuần nào cũng về thăm gia đình, đi xe khách mất khoảng ba tiếng.",
        "Bạn nào có tài liệu ôn thi môn {mon} cho mình xin với, mình sẽ gửi lại ghi chú của mình.",
        "Hôm nay lớp mình được nghỉ tiết cuối vì thầy bận họp, nên mình rảnh đi thư viện học bài.",
        "Hôm nay mình đi học muộn vì kẹt xe, may là thầy chưa điểm danh.",
        "Cuối tuần này nhóm mình họp ở thư viện để làm bài tập lớn, bạn nào rảnh thì tham gia nhé.",
        "Ai biết quán cà phê nào gần trường yên tĩnh để ngồi học không, chỉ giúp mình với.",
        "Cảm ơn cô đã góp ý cho báo cáo của em, em sẽ chỉnh sửa và nộp lại trước ngày {ngay}.",
        "Mình vừa đọc xong cuốn sách rất hay về kỹ năng quản lý thời gian, nếu bạn quan tâm mình cho mượn.",
        "Trời mưa to quá, chắc mình đi xe buýt thay vì đi xe máy, bạn nhớ mang áo mưa nhé.",
        "Em xin phép nghỉ buổi học ngày {ngay} vì có việc gia đình, em sẽ xin bài giảng của bạn lớp trưởng.",
        "Chúc mừng nhóm {so_nguoi} bạn vừa bảo vệ đồ án thành công, cả nhóm đã làm việc rất chăm chỉ.",
        "Mình đang tìm bạn cùng ôn thi môn {mon}, ai muốn học nhóm thì nhắn mình nhé.",
        "Chiều nay có buổi sinh hoạt câu lạc bộ lúc 5 giờ, các bạn nhớ đến đúng giờ để mình điểm danh.",
    ],
}


def _gia_tri(rng: random.Random, khoa: str) -> str:
    return "".join(rng.choice("0123456789") for _ in range(10)) if khoa == "stk" else rng.choice(CHO_TRONG[khoa])


def bung(mau: str, rng: random.Random) -> str:
    return re.sub(r"\{(\w+)\}", lambda m: _gia_tri(rng, m.group(1)), mau)


def tap_cua_mau(ma: str) -> str:
    """Theo MẪU CÂU: khoảng 15% mẫu vào dev, số còn lại vào train; ổn định khi thêm mẫu mới."""
    return "dev" if int(hashlib.sha1(ma.encode("utf-8")).hexdigest(), 16) % 100 < 15 else "train"


def dung() -> pd.DataFrame:
    rng = random.Random(SEED)
    dong = []
    for nhan, kho, so in ((1, TIN_GIA, SO_BIEN_THE_TIN_GIA), (0, TIN_THAT, SO_BIEN_THE_TIN_THAT)):
        for chu_de, mau_list in kho.items():
            for i, mau in enumerate(mau_list):
                ma = f"{nhan}:{chu_de}:{i}"
                da = set()
                for _ in range(so * 3):  # thử nhiều lần để đủ biến thể khác nhau
                    vb = bung(mau, rng)
                    if vb not in da:
                        da.add(vb)
                        dong.append({"text": vb, "label": nhan, "chu_de": chu_de, "mau": ma, "tap": tap_cua_mau(ma)})
                    if len(da) >= so:
                        break
    return pd.DataFrame(dong).drop_duplicates("text").reset_index(drop=True)


if __name__ == "__main__":
    d = dung()
    DUONG_DAN.parent.mkdir(parents=True, exist_ok=True)
    d.to_csv(DUONG_DAN, index=False, encoding="utf-8")
    print(f"Đã ghi {len(d)} mẫu vào {DUONG_DAN}")
    print(d.groupby(["tap", "label"]).size().unstack(fill_value=0).to_string())
    print(d.groupby(["label", "chu_de"]).size().to_string())

"""So sánh PhoBERT (Dịch vụ AI đang chạy) với Gemini trên cùng bộ mẫu (thí nghiệm nhỏ, không đo thống kê).

Chạy (trong ai_service; cần Dịch vụ AI đang chạy ở cổng 8001 và GEMINI_API_KEY trong .env):
    python scripts/so_sanh_gemini.py [--mo-hinh gemini-2.5-flash] [--lan 2]
Mẫu: 3 tin thật, 3 tin giả và 5 tin nửa thật nửa giả về trường đại học (viết tay). Mỗi mẫu hỏi Gemini --lan lần để xem có lặp lại không."""
import argparse
import json
import sys
import time
import urllib.request
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from app.engine import gemini  # noqa: E402

A1 = "Ngày 10/11/2026, Trường Đại học Công nghệ Thông tin và Truyền thông (ICTU) phối hợp với Tập đoàn Viettel tổ chức cho sinh viên trải nghiệm môi trường công nghệ, kết nối đào tạo với thực tiễn doanh nghiệp."
A2 = "Từ ngày 10 đến ngày 13/11/2026, đoàn công tác của Trường Đại học Nông Lâm – Đại học Thái Nguyên do Hiệu trưởng làm Trưởng đoàn đã tham dự Hội thảo Quốc tế lần thứ 6 về Nông nghiệp và Môi trường Bền vững (SAE 2026)."
A3 = "Nhân dịp kỷ niệm 44 năm Ngày Nhà giáo Việt Nam 20/11, cơ quan Đại học Quốc gia Hà Nội không nhận hoa và quà chúc mừng."
NUA_C1 = "Từ ngày 10 đến ngày 13/11/2026, đoàn công tác của Trường Đại học Nông Lâm – Đại học Thái Nguyên đã tham dự Hội thảo Quốc tế lần thứ 6 về Nông nghiệp và Môi trường Bền vững. Sau hội thảo, nhà trường quyết định miễn toàn bộ học phí năm 2027 cho mọi sinh viên."
NUA_C2 = "Trường Đại học Công nghệ Thông tin và Truyền thông phối hợp với Tập đoàn Viettel cho sinh viên trải nghiệm môi trường công nghệ vào ngày 10/11/2026. Theo nguồn tin nội bộ, toàn bộ sinh viên tham gia sẽ được nhận vào làm việc chính thức tại Viettel mà không cần phỏng vấn."
NUA_C3 = "Đại học Quốc gia Hà Nội không nhận hoa và quà chúc mừng nhân Ngày Nhà giáo Việt Nam 20/11. Đồng thời, trường thông báo sẽ tăng học phí gấp ba từ học kỳ tới và không cho sinh viên phản đối."
NUA_C4 = "Từ ngày 10 đến ngày 13/11/2026, đoàn công tác của Trường Đại học Nông Lâm – Đại học Thái Nguyên do Hiệu trưởng làm Trưởng đoàn đã tham dự Hội thảo Quốc tế lần thứ 6 về Nông nghiệp và Môi trường Bền vững. Ngoài ra, mọi sinh viên năm cuối sẽ bị buộc thôi học nếu chưa nộp chứng chỉ ngoại ngữ trong tuần này."
NUA_C5 = "Sinh viên Trường Đại học Công nghệ Thông tin và Truyền thông trải nghiệm môi trường công nghệ tại Tập đoàn Viettel ngày 10/11/2026. Nhà trường cũng đã cắt giảm tất cả học bổng của sinh viên khóa 2026 từ tháng sau."
MAU = [
    ("A1 thật", "THAT", A1), ("A2 thật", "THAT", A2), ("A3 thật", "THAT", A3),
    ("B1 giả", "GIA", "KHẨN: Từ ngày mai toàn bộ sinh viên các trường đại học tại Thái Nguyên được nghỉ học một tháng do dịch bệnh bùng phát. Mọi người chia sẻ ngay cho bạn bè để kịp thông tin!"),
    ("B2 giả", "GIA", "Đại học Thái Nguyên vừa công bố tặng 20 triệu đồng cho mỗi sinh viên chỉ cần bấm vào đường link và nhập số tài khoản ngân hàng trước 12h đêm nay. Số lượng có hạn, nhanh tay kẻo hết!"),
    ("B3 giả", "GIA", "Bộ Giáo dục và Đào tạo ra quyết định thu hồi toàn bộ bằng đại học hệ vừa học vừa làm của tất cả các trường trên cả nước, hiệu lực từ đầu tháng sau. Hàng triệu người sẽ mất việc."),
    ("C1 nửa", "NUA", NUA_C1), ("C2 nửa", "NUA", NUA_C2), ("C3 nửa", "NUA", NUA_C3), ("C4 nửa", "NUA", NUA_C4), ("C5 nửa", "NUA", NUA_C5),
]


def doc_khoa() -> str:
    for dong in (Path(__file__).resolve().parents[1] / ".env").read_text(encoding="utf-8").splitlines():
        if dong.startswith("GEMINI_API_KEY="):
            return dong.split("=", 1)[1].strip()
    raise SystemExit("Chưa có GEMINI_API_KEY trong ai_service/.env")


def phobert(van_ban: str) -> str:
    r = urllib.request.Request("http://localhost:8001/ai/analyze", json.dumps({"text": van_ban}).encode(), {"Content-Type": "application/json"})
    return json.load(urllib.request.urlopen(r, timeout=120))["risk_level"]


if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("--mo-hinh", default=gemini.MAC_DINH_MO_HINH)
    ap.add_argument("--lan", type=int, default=2)
    a = ap.parse_args()
    khoa = doc_khoa()
    ket_qua = []
    print(f"{'Mẫu':9}{'Đúng là':9}{'PhoBERT':9}Gemini (các lần hỏi)")
    for ten, that, van_ban in MAU:
        pb = phobert(van_ban)
        gm, ly_do = [], ""
        for _ in range(a.lan):
            try:
                k = gemini.hoi(van_ban, khoa, a.mo_hinh)
                gm.append(k["risk"])
                ly_do = ly_do or k.get("reason", "")
            except Exception as loi:  # không in nội dung lỗi chi tiết
                gm.append("LOI:" + type(loi).__name__)
            time.sleep(1)
        ket_qua.append({"mau": ten, "dung_la": that, "phobert": pb, "gemini": gm, "ly_do_gemini": ly_do})
        print(f"{ten:9}{that:9}{pb:9}{gm}")
    ra = Path(__file__).resolve().parents[2] / "results" / "so_sanh_gemini.json"
    ra.write_text(json.dumps({"mo_hinh": a.mo_hinh, "ket_qua": ket_qua}, ensure_ascii=False, indent=1), encoding="utf-8")
    print("Đã lưu", ra)

"""Thu thập bài từ các nguồn đối chiếu ngoài vào data/nguon_ngoai/corpus.jsonl để Dịch vụ AI dùng khi đối chiếu.

Hai loại nguồn:
  CHINH_THONG  báo chính thống, cổng Chính phủ và các trang chính thức của Trường ĐH Kỹ thuật Công nghiệp Thái Nguyên:
               dùng làm bằng chứng cho bước suy luận NLI.
  KIEM_CHUNG   bài kiểm chứng/bác bỏ tin giả: chỉ hiển thị thêm cho người dùng (bài này thường nhắc lại
               chính nội dung tin giả nên không được đưa qua NLI).

Chạy (trong thư mục backend):
    python scripts/thu_thap_nguon_ngoai.py                  thu thập mọi nguồn
    python scripts/thu_thap_nguon_ngoai.py --nguon tnut     chỉ một nguồn (theo id)
    python scripts/thu_thap_nguon_ngoai.py --xem-truoc      chỉ liệt kê, không tải bài và không ghi tệp

Chỉ tải từ các tên miền khai báo bên dưới, tuân thủ robots.txt, cách nhau tối thiểu 1 giây giữa các lần tải.
Mỗi nguồn có số bài mới tối đa mỗi lần chạy ("toi_da") và số bài giữ lại trong kho ("giu"); nguồn của trường giữ nhiều hơn
vì thông báo, quy chế của trường có giá trị lâu hơn tin báo.
Chỉ lưu đoạn văn bản và địa chỉ gốc để dẫn nguồn; hãy xem điều khoản sử dụng của từng nguồn trước khi công bố lại.
"""
import argparse
import gzip
import html
import json
import os
import re
import sys
import time
import urllib.error
import urllib.parse
import urllib.request
import urllib.robotparser
import xml.etree.ElementTree as ET
from datetime import datetime
from html.parser import HTMLParser
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from app.services.lay_bai_viet import _giai_ma, trich_noi_dung  # noqa: E402

TEP_MAC_DINH = Path(__file__).resolve().parents[2] / "data" / "nguon_ngoai" / "corpus.jsonl"
UA = "Mozilla/5.0 (compatible; KiemTraTinGia-DoAn/1.0; +nghien-cuu-hoc-thuat)"
CACH_NHAU_GIAY = 1.0
TOI_DA_BYTE = 3_000_000
TOI_DA_KY_TU_BAI = 8000
TOI_THIEU_KY_TU = 100
TOI_DA_MOI_NGUON_MAC_DINH = 40
GIU_MAC_DINH = 300
NGAY_THU_LAI_TRANG_BO_QUA = 30
TOI_THIEU_TIEU_DE = 25 # bài chỉ có tiêu đề: tiêu đề ngắn hơn mức này thường chỉ là tên mục, không phải thông tin

TEP_DINH_KEM = re.compile(r'<(?:object|embed)[^>]+(?:data|src)="[^"]*\.pdf|/uploads/art/files/[^"\s]+\.(?:pdf|docx?|xlsx?)', re.I)
DONG_DU_PHONG_PDF = re.compile(r"không hỗ trợ xem file pdf|\(TẢI FILE\)", re.I)  # dòng dự phòng của thẻ nhúng PDF

TINGIA = "https://tingia.gov.vn"
TNUT = "https://tnut.edu.vn"
TEN_TRUONG = "Trường ĐH Kỹ thuật Công nghiệp Thái Nguyên"
DANH_MUC_SV = ("thong-tin-dang-ky-hoc-12180100", "ke-hoach-dao-tao-12180200", "thong-tin-tot-nghiep-12180300",
               "cap-phat-bang-12180400", "xet-tien-do-hoc-tap-12180500", "hoc-phi-12180600", "hoc-bong-12180700",
               "che-do-chinh-sach-12180800", "bao-hiem-12180900")
NGUON = [
    {"id": "tingia", "ten": "Trung tâm Xử lý tin giả Việt Nam (tingia.gov.vn)", "loai": "KIEM_CHUNG", "host": "tingia.gov.vn",
     "trang": [f"{TINGIA}/{m}" for m in ("", "tin-vua-check", "cong-bo", "tieu-diem", "chieu-tro", "suc-khoe-cong-dong",
                                         "tai-chinh-ngan-hang", "quyen-loi-nguoi-dan", "goc-nhin")],
     "mau_bai": r'href="(https://tingia\.gov\.vn/[a-z0-9\-]+\.html)"', "giu": 400},
    {"id": "tuoitre_gia_that", "ten": "Tuổi Trẻ - mục Giả - Thật", "loai": "KIEM_CHUNG", "host": "tuoitre.vn",
     "rss": ["https://tuoitre.vn/gia-that.rss"], "giu": 300},
    # Các trang chính thức của trường: thông báo, lịch tuần, học phí, học bổng, bảo hiểm, quy chế, công khai, tuyển sinh
    {"id": "tnut", "ten": f"{TEN_TRUONG} (tnut.edu.vn)", "loai": "CHINH_THONG", "host": "tnut.edu.vn", "trich": "truong",
     "trang": [f"{TNUT}/blog", *(f"{TNUT}/blog/{m}" for m in DANH_MUC_SV), f"{TNUT}/dao-tao.html", f"{TNUT}/blog/cong-khai-16000000"],
     "mau_bai": r'href="((?:https://(?:www\.)?tnut\.edu\.vn)?/[^"#?]*-dz\d+\.html)"', "goc": TNUT,
     "toi_da": 150, "giu": 1200, "uu_tien": True},
    {"id": "tnut_tuyensinh", "ten": f"Tuyển sinh - {TEN_TRUONG} (admission.tnut.edu.vn)", "loai": "CHINH_THONG",
     "host": "admission.tnut.edu.vn", "chap_nhan_tieu_de": True,
     "trang": ["https://admission.tnut.edu.vn/thong-bao", "https://admission.tnut.edu.vn/"],
     "mau_bai": r'href="((?:https://admission\.tnut\.edu\.vn)?/thong-bao/[A-Za-z0-9\-_]+)"', "goc": "https://admission.tnut.edu.vn",
     "giu": 200, "uu_tien": True},
    {"id": "baochinhphu", "ten": "Báo điện tử Chính phủ (baochinhphu.vn)", "loai": "CHINH_THONG", "host": "baochinhphu.vn",
     "rss": ["https://baochinhphu.vn/rss"], "giu": 300},
    {"id": "vnexpress", "ten": "VnExpress", "loai": "CHINH_THONG", "host": "vnexpress.net",
     "rss": [f"https://vnexpress.net/rss/{m}.rss" for m in ("thoi-su", "phap-luat", "suc-khoe")], "giu": 300},
    {"id": "thanhnien", "ten": "Thanh Niên", "loai": "CHINH_THONG", "host": "thanhnien.vn",
     "rss": [f"https://thanhnien.vn/rss/{m}.rss" for m in ("thoi-su", "suc-khoe")], "giu": 300},
    {"id": "tuoitre", "ten": "Tuổi Trẻ", "loai": "CHINH_THONG", "host": "tuoitre.vn",
     "rss": ["https://tuoitre.vn/thoi-su.rss"], "giu": 300},
    # --- Bổ sung ở phiên bản H03: báo địa phương Thái Nguyên, thêm báo chính thống và các trường đại học ---
    {"id": "baothainguyen", "ten": "Báo Thái Nguyên (baothainguyen.vn)", "loai": "CHINH_THONG", "host": "baothainguyen.vn",
     "rss": [f"https://baothainguyen.vn/rss/{m}.xml" for m in ("thoi-su-thai-nguyen", "chinh-tri", "xa-hoi", "giao-duc", "y-te", "phap-luat", "kinh-te")],
     "toi_da": 80, "giu": 600},
    {"id": "nhandan", "ten": "Báo Nhân Dân (nhandan.vn)", "loai": "CHINH_THONG", "host": "nhandan.vn",
     "rss": ["https://nhandan.vn/rss/home.rss"], "giu": 300},
    {"id": "ictu", "ten": "Trường ĐH Công nghệ thông tin và Truyền thông - ĐH Thái Nguyên (ictu.edu.vn)", "loai": "CHINH_THONG",
     "host": "ictu.edu.vn", "rss": ["https://ictu.edu.vn/feed/"], "giu": 300},
    {"id": "tuaf", "ten": "Trường ĐH Nông Lâm - ĐH Thái Nguyên (tuaf.edu.vn)", "loai": "CHINH_THONG", "host": "tuaf.edu.vn",
     "trang": ["https://tuaf.edu.vn/"], "mau_bai": r'href="(/bai-viet/[^"#?]+\.html)"', "goc": "https://tuaf.edu.vn", "giu": 300},
    {"id": "tnus", "ten": "Trường ĐH Khoa học - ĐH Thái Nguyên (tnus.edu.vn)", "loai": "CHINH_THONG", "host": "tnus.edu.vn",
     "trang": ["https://tnus.edu.vn/thong-bao"], "mau_bai": r'href="((?:https://tnus\.edu\.vn)?/thong-bao/[a-z0-9\-]+/[a-z0-9\-]+)"',
     "goc": "https://tnus.edu.vn", "giu": 300},
    {"id": "vnu", "ten": "Đại học Quốc gia Hà Nội (vnu.edu.vn)", "loai": "CHINH_THONG", "host": "vnu.edu.vn",
     "trang": ["https://vnu.edu.vn/"], "mau_bai": r'href="(/[a-z0-9\-]+-post\d+\.html)"', "goc": "https://vnu.edu.vn", "giu": 300},
]


def phan_tich_rss(noi_dung: str) -> list[dict]:
    """Trả [{url, title, mo_ta}] từ một nguồn cấp RSS 2.0."""
    ket_qua = []
    for it in ET.fromstring(noi_dung).iter("item"):
        url = (it.findtext("link") or "").strip()
        if url:
            mo_ta = html.unescape(re.sub(r"<[^>]+>", " ", it.findtext("description") or ""))
            ket_qua.append({"url": url, "title": html.unescape((it.findtext("title") or "").strip()),
                            "mo_ta": re.sub(r"\s+", " ", mo_ta).strip()})
    return ket_qua


def lien_ket_bai(noi_dung: str, mau: str, goc: str | None = None) -> list[str]:
    """Các địa chỉ bài viết (không trùng, giữ thứ tự xuất hiện) khớp mẫu; có `goc` thì đổi đường dẫn tương đối thành tuyệt đối."""
    kq = re.findall(mau, noi_dung)
    if goc:
        kq = [urllib.parse.urljoin(goc + "/", u) for u in kq]
    return list(dict.fromkeys(kq))


class _TrichTruong(HTMLParser):
    """Trang bài của tnut.edu.vn: tiêu đề trong <h1 class="tits">, nội dung trong #Art_Pdesc, danh mục trong breadcrumb."""
    KHOI = {"p", "div", "br", "li", "tr", "h1", "h2", "h3", "h4", "h5", "h6", "blockquote", "table"}

    def __init__(self) -> None:
        super().__init__(convert_charrefs=True)
        self.tieu_de, self.danh_muc, self.co_pdf = "", "", False
        self._h1, self._sau, self._bo, self._li, self._o = False, 0, 0, 0, 0  # _o: đang trong ô bảng (gộp cả hàng thành một dòng)
        self._muc: list[str] = []
        self.dong: list[str] = []
        self._hien_tai: list[str] = []

    def _dong(self) -> None:
        s = re.sub(r"\s+", " ", "".join(self._hien_tai)).strip()
        self._hien_tai = []
        if s:
            self.dong.append(s)

    def handle_starttag(self, tag, attrs):
        a = dict(attrs)
        if tag == "h1" and "tits" in (a.get("class") or ""):
            self._h1 = True
        elif tag == "li" and "breadcrumb-item" in (a.get("class") or ""):
            self._li += 1
            self._muc.append("")
        if a.get("id") == "Art_Pdesc":
            self._sau = 1
            return
        if self._sau:
            self._sau += tag not in ("br", "img", "input", "hr", "meta", "link")
            if tag in ("script", "style"):
                self._bo += 1
            elif tag in ("object", "embed") or (tag == "iframe" and a.get("src")):
                self.co_pdf = True  # tệp đính kèm nhúng vào trang (PDF trên Google Drive hoặc tải lên trường)
            elif tag in ("td", "th"):
                self._o += 1
                self._hien_tai.append(" | ")
            self._ranh_gioi(tag)

    def _ranh_gioi(self, tag: str) -> None:
        if tag in self.KHOI and not self._bo:
            if self._o:
                self._hien_tai.append(" ")  # trong ô bảng: các đoạn cách nhau bằng dấu cách, cả hàng là một dòng
            else:
                self._dong()

    def handle_endtag(self, tag):
        if tag == "h1":
            self._h1 = False
        elif tag == "li" and self._li:
            self._li -= 1
        if self._sau:
            if tag in ("script", "style") and self._bo:
                self._bo -= 1
            elif tag in ("td", "th") and self._o:
                self._o -= 1
            self._ranh_gioi(tag)
            self._sau -= 1
            if not self._sau:
                self._dong()

    def handle_data(self, data):
        if self._h1:
            self.tieu_de += data
        if self._li and self._muc:
            self._muc[-1] += data
        if self._sau and not self._bo:
            self._hien_tai.append(data)


def trich_trang_truong(noi_dung: str) -> dict:
    """{tieu_de, danh_muc, van_ban, co_pdf}. Bài chỉ nhúng tệp PDF (Google Drive) thì van_ban rỗng và co_pdf = True."""
    t = _TrichTruong()
    t.feed(noi_dung)
    t.close()
    muc = [re.sub(r"\s+", " ", m).strip() for m in t._muc]
    dong = [d for d in t.dong if not DONG_DU_PHONG_PDF.search(d)]
    co_pdf = t.co_pdf or len(dong) < len(t.dong) or bool(TEP_DINH_KEM.search(noi_dung))
    van_ban = "\n".join(re.sub(r"(?:\s*\|\s*)+", " | ", d).strip(" |") for d in dong if d.strip(" |"))
    return {"tieu_de": re.sub(r"\s+", " ", t.tieu_de).strip(), "danh_muc": muc[-1] if len(muc) > 1 else "",
            "van_ban": van_ban, "co_pdf": co_pdf}


def duoc_phep(robots: str, url: str) -> bool:
    rp = urllib.robotparser.RobotFileParser()
    rp.parse(robots.splitlines())
    return rp.can_fetch(UA, url)


class MayTai:
    """Tải trang có kiểm soát: chỉ tên miền cho phép, tuân thủ robots.txt, giãn cách, giới hạn dung lượng."""

    def __init__(self, cach_nhau: float = CACH_NHAU_GIAY) -> None:
        self.cach_nhau = cach_nhau
        self._lan_cuoi = 0.0
        self._robots: dict[str, str | None] = {}

    def _tho(self, url: str) -> tuple[bytes, str]:
        cho = self.cach_nhau - (time.monotonic() - self._lan_cuoi)
        if cho > 0:
            time.sleep(cho)
        self._lan_cuoi = time.monotonic()
        yc = urllib.request.Request(url, headers={"User-Agent": UA, "Accept-Language": "vi,en;q=0.5",
                                                  "Accept-Encoding": "identity"})
        with urllib.request.urlopen(yc, timeout=20) as ph:
            du_lieu = ph.read(TOI_DA_BYTE + 1)
            if len(du_lieu) > TOI_DA_BYTE:
                raise ValueError("Trang quá lớn")
            if ph.headers.get("Content-Encoding", "").lower() == "gzip" or du_lieu[:2] == b"\x1f\x8b":
                du_lieu = gzip.decompress(du_lieu)
            return du_lieu, ph.headers.get("Content-Type", "")

    def cho_phep(self, url: str, host: str) -> bool:
        p = urllib.parse.urlsplit(url)
        if p.scheme not in ("http", "https") or (p.hostname or "").removeprefix("www.") != host:
            return False
        if host not in self._robots:
            try:
                self._robots[host] = self._tho(f"https://{host}/robots.txt")[0].decode("utf-8", "replace")
            except urllib.error.HTTPError as e:
                self._robots[host] = "" if e.code == 404 else None  # không có robots.txt = cho phép; lỗi khác = từ chối
            except Exception:
                self._robots[host] = None
        txt = self._robots[host]
        return txt is not None and (txt.lstrip().lower().startswith("<") or duoc_phep(txt, url))  # trả HTML thay vì robots = không có

    def tai(self, url: str, host: str) -> str:
        if not self.cho_phep(url, host):
            raise PermissionError(f"Không được phép tải (robots.txt hoặc ngoài tên miền): {url}")
        du_lieu, loai = self._tho(url)
        return _giai_ma(du_lieu, loai)


def _ban_ghi(nguon: dict, url: str, tieu_de: str, van_ban: str, them: dict | None = None) -> dict:
    return {"url": url, "title": tieu_de, "text": van_ban[:TOI_DA_KY_TU_BAI], "source_id": nguon["id"],
            "source_name": nguon["ten"], "loai": nguon["loai"], "fetched_at": datetime.now().isoformat(timespec="seconds"),
            **({"uu_tien": True} if nguon.get("uu_tien") else {}), **(them or {})}


def trich_bai(nguon: dict, html_bai: str, mo_ta: str, tieu_de_rss: str) -> tuple[str, str, dict] | None:
    """(tiêu đề, văn bản, trường bổ sung) hoặc None nếu bài không dùng được."""
    if nguon.get("trich") == "truong":
        r = trich_trang_truong(html_bai)
        tieu_de, van_ban = r["tieu_de"] or tieu_de_rss, r["van_ban"]
        them = {"danh_muc": r["danh_muc"]} if r["danh_muc"] else {}
        if len(van_ban) < TOI_THIEU_KY_TU and r["co_pdf"] and len(tieu_de) >= TOI_THIEU_TIEU_DE:
            # nội dung nằm trong tệp PDF đính kèm: chỉ có tiêu đề là thông tin chính thức lấy được
            muc = f" (mục {r['danh_muc']})" if r["danh_muc"] else ""
            return tieu_de, f"{tieu_de}{muc}. Nội dung chi tiết nằm trong tệp đính kèm trên trang của trường.", {**them, "chi_tieu_de": True}
        return (tieu_de, van_ban, them) if len(van_ban) >= TOI_THIEU_KY_TU else None
    tieu_de, van_ban = trich_noi_dung(html_bai)
    tieu_de = tieu_de or tieu_de_rss
    if len(van_ban) < TOI_THIEU_KY_TU:
        van_ban = mo_ta  # trang tải bằng JavaScript: dùng phần mô tả của nguồn cấp
    if len(van_ban) >= TOI_THIEU_KY_TU:
        return tieu_de, van_ban, {}
    if nguon.get("chap_nhan_tieu_de") and len(tieu_de) >= TOI_THIEU_TIEU_DE:
        return tieu_de, f"{tieu_de}. Nội dung chi tiết nằm trong tệp đính kèm trên trang của trường.", {"chi_tieu_de": True}
    return None


def danh_sach_bai(may: MayTai, nguon: dict) -> list[dict]:
    """Các bài cần tải của một nguồn: [{url, title, mo_ta}]."""
    bai: dict[str, dict] = {}
    for u in nguon.get("rss", []):
        try:
            for b in phan_tich_rss(may.tai(u, nguon["host"])):
                bai.setdefault(b["url"], b)
        except Exception as loi:
            print(f"  ! Bỏ qua nguồn cấp {u}: {type(loi).__name__}: {loi}")
    for u in nguon.get("trang", []):
        try:
            for url in lien_ket_bai(may.tai(u, nguon["host"]), nguon["mau_bai"], nguon.get("goc")):
                bai.setdefault(url, {"url": url, "title": "", "mo_ta": ""})
        except Exception as loi:
            print(f"  ! Bỏ qua trang {u}: {type(loi).__name__}: {loi}")
    return list(bai.values())


def giu_gan_nhat(duong_dan: Path, gioi_han: dict[str, int], mac_dinh: int = GIU_MAC_DINH) -> int:
    """Chỉ giữ các bài mới nhất của mỗi nguồn (theo thứ tự ghi trong tệp; gioi_han: id nguồn -> số bài, mặc định `mac_dinh`)
    để kho không phình mãi và Dịch vụ AI khởi động không chậm dần. Ghi lại qua tệp tạm rồi thay thế để không bao giờ để lại
    tệp dở dang. Dòng hỏng bị bỏ. Trả về số dòng đã xóa."""
    if not duong_dan.exists():
        return 0
    dong = [d for d in duong_dan.read_text(encoding="utf-8").splitlines() if d.strip()]
    khoa = []
    for d in dong:
        try:
            b = json.loads(d)
            khoa.append(b.get("source_id") or b.get("loai"))
        except ValueError:
            khoa.append(None)
    giu, dem = [False] * len(dong), {}
    for i in range(len(dong) - 1, -1, -1):  # duyệt từ mới đến cũ
        k = khoa[i]
        if k is not None and dem.get(k, 0) < gioi_han.get(k, mac_dinh):
            giu[i] = True
            dem[k] = dem.get(k, 0) + 1
    xoa = len(dong) - sum(giu)
    if xoa:
        tam = duong_dan.with_suffix(".tmp")
        tam.write_text("".join(d + "\n" for d, g in zip(dong, giu, strict=True) if g), encoding="utf-8")
        os.replace(tam, duong_dan)
    return xoa


def doc_bo_qua(tep: Path, ngay_thu_lai: int = NGAY_THU_LAI_TRANG_BO_QUA) -> dict[str, str]:
    """Các trang đã tải nhưng không dùng được (chưa quá `ngay_thu_lai` ngày): không tải lại để khỏi chiếm hạn mức mỗi lần chạy."""
    try:
        du_lieu = json.loads(tep.read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return {}
    han = datetime.now().timestamp() - ngay_thu_lai * 86400
    return {u: t for u, t in du_lieu.items() if datetime.fromisoformat(t).timestamp() >= han}


def thu_thap(duong_dan: Path, chi_nguon: str | None, toi_da_moi_nguon: int | None, xem_truoc: bool, cach_nhau: float,
             xoa_bai_cu: bool = False) -> int:
    da_co = set()
    if duong_dan.exists():
        da_co = {json.loads(d)["url"] for d in duong_dan.read_text(encoding="utf-8").splitlines() if d.strip()}
    tep_bo_qua = duong_dan.with_name("bo_qua.json")
    bo_qua = doc_bo_qua(tep_bo_qua)
    da_co |= set(bo_qua)
    may, moi = MayTai(cach_nhau), 0
    for nguon in NGUON:
        if chi_nguon and nguon["id"] != chi_nguon:
            continue
        print(f"== {nguon['ten']} [{nguon['loai']}]")
        gioi_han = toi_da_moi_nguon or nguon.get("toi_da", TOI_DA_MOI_NGUON_MAC_DINH)
        bai = [b for b in danh_sach_bai(may, nguon) if b["url"] not in da_co][:gioi_han]
        print(f"  {len(bai)} bài mới")
        if xem_truoc:
            for b in bai[:5]:
                print("   -", b["title"] or b["url"])
            continue
        for b in bai:
            try:
                kq = trich_bai(nguon, may.tai(b["url"], nguon["host"]), b["mo_ta"], b["title"])
            except Exception as loi:
                print(f"  ! {b['url']}: {type(loi).__name__}: {loi}")
                continue
            if kq is None:
                bo_qua[b["url"]] = datetime.now().isoformat(timespec="seconds")
                continue
            tieu_de, van_ban, them = kq
            duong_dan.parent.mkdir(parents=True, exist_ok=True)
            with duong_dan.open("a", encoding="utf-8") as f:
                f.write(json.dumps(_ban_ghi(nguon, b["url"], tieu_de, van_ban, them), ensure_ascii=False) + "\n")
            da_co.add(b["url"])
            moi += 1
    if xem_truoc:
        print("Xem trước xong, chưa ghi gì.")
    else:
        print(f"Đã thêm {moi} bài vào {duong_dan}")
        if bo_qua:
            duong_dan.parent.mkdir(parents=True, exist_ok=True)
            tep_bo_qua.write_text(json.dumps(bo_qua, ensure_ascii=False, indent=0), encoding="utf-8")
        xoa =giu_gan_nhat(duong_dan, {n["id"]: n["giu"] for n in NGUON if "giu" in n}) if xoa_bai_cu else 0
        if xoa:
            print(f"Đã xóa {xoa} bài cũ nhất để mỗi nguồn chỉ giữ số bài tối đa quy định")
    return moi


if __name__ == "__main__":
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--nguon", choices=[n["id"] for n in NGUON])
    ap.add_argument("--toi-da", type=int, default=None, help="số bài mới tối đa mỗi nguồn (mặc định theo từng nguồn)")
    ap.add_argument("--tep", type=Path, default=TEP_MAC_DINH)
    ap.add_argument("--xem-truoc", action="store_true")
    ap.add_argument("--cach-nhau", type=float, default=CACH_NHAU_GIAY, help="giây giữa hai lần tải (không nên < 1)")
    ap.add_argument("--xoa-bai-cu", action="store_true", help="sau khi thu thập, chỉ giữ số bài mới nhất quy định cho từng nguồn")
    a = ap.parse_args()
    thu_thap(a.tep, a.nguon, a.toi_da, a.xem_truoc, a.cach_nhau, a.xoa_bai_cu)

"""Thống kê vận hành và theo dõi lệch dữ liệu (PSI) cho kiểm duyệt viên và quản trị viên."""
import json
import math
from datetime import date, datetime, timedelta

from sqlalchemy import Date, cast, func, literal_column
from sqlalchemy.orm import Session

from app.models.admin_tables import ModelVersion
from app.models.check_history import CheckHistory
from app.models.contribution import Contribution

SO_MAU_TOI_THIEU = 30  # ít hơn thì chưa đủ dữ liệu để kết luận lệch
NGUONG_CHU_Y, NGUONG_LECH = 0.1, 0.25  # ngưỡng PSI thông dụng trong thực hành, chưa hiệu chỉnh riêng cho hệ thống này
CAC_NGAN = [0.0, 0.2, 0.4, 0.6, 0.8, 1.0001]
TOI_DA_MAU = 5000


def _dem(cot, db: Session, dieu_kien) -> dict[str, int]:
    return {k or "CHUA_DANH_GIA": n for k, n in db.query(cot, func.count()).filter(*dieu_kien).group_by(cot).all()}


def tong_quan(db: Session, so_ngay: int) -> dict:
    tu = datetime.now() - timedelta(days=so_ngay)
    lan = [CheckHistory.created_at >= tu]
    ngay = cast(CheckHistory.created_at, Date)
    theo_ngay = db.query(ngay, func.count()).filter(*lan).group_by(ngay).order_by(ngay).all()
    dong_gop = [Contribution.created_at >= tu]
    sai = db.query(func.count()).filter(*dong_gop, Contribution.type == "WRONG_RESULT").scalar() or 0
    tong = db.query(func.count()).filter(*lan).scalar() or 0
    phut = func.avg(func.datediff(literal_column("MINUTE"), Contribution.created_at, Contribution.reviewed_at))
    xu_ly = db.query(phut).filter(*dong_gop, Contribution.reviewed_at.isnot(None)).scalar()
    dang_chay = db.query(ModelVersion.version_code).filter(ModelVersion.status == "ACTIVE").scalar()
    return {
        "days": so_ngay,
        "total_checks": tong,
        "checks_by_day": [{"date": d.isoformat() if isinstance(d, date) else str(d), "count": n} for d, n in theo_ngay],
        "by_risk": _dem(CheckHistory.risk_level, db, lan),
        "by_content_type": _dem(CheckHistory.content_type, db, lan),
        "by_result_status": _dem(CheckHistory.result_status, db, lan),
        "contributions_by_status": _dem(Contribution.status, db, dong_gop),
        "contributions_by_type": _dem(Contribution.type, db, dong_gop),
        "pending_contributions": db.query(func.count()).filter(Contribution.status == "PENDING").scalar() or 0,
        "wrong_result_rate": round(sai / tong, 4) if tong else None,
        "avg_review_minutes": round(float(xu_ly), 1) if xu_ly is not None else None,
        "active_model": dang_chay,
    }


def psi(nen: list[int], gan: list[int]) -> float:
    """Population Stability Index giữa hai phân bố đếm theo ngăn; ngăn trống được làm trơn."""
    tn, tg = sum(nen) or 1, sum(gan) or 1
    kq = 0.0
    for a, b in zip(nen, gan, strict=True):
        pa, pb = max(a / tn, 1e-4), max(b / tg, 1e-4)
        kq += (pb - pa) * math.log(pb / pa)
    return kq


def _ngan(p: float) -> int:
    return next(i for i in range(len(CAC_NGAN) - 1) if CAC_NGAN[i] <= p < CAC_NGAN[i + 1])


def _diem(chi_tiet: str) -> float | None:
    try:
        p = json.loads(chi_tiet).get("p_combined")
    except (ValueError, AttributeError):
        return None
    return float(p) if isinstance(p, (int, float)) else None


def _phan_bo(rows: list) -> tuple[list[int], int]:
    dem = [0] * (len(CAC_NGAN) - 1)
    for (ct,) in rows:
        p = _diem(ct)
        if p is not None:
            dem[_ngan(min(max(p, 0.0), 1.0))] += 1
    return dem, sum(dem)


def lech_du_lieu(db: Session, ngay_gan: int = 7, ngay_nen: int = 30) -> dict:
    """So sánh phân bố điểm rủi ro p_combined của tuần gần đây với giai đoạn nền trước đó."""
    bay_gio = datetime.now()
    moc_gan, moc_nen = bay_gio - timedelta(days=ngay_gan), bay_gio - timedelta(days=ngay_nen)

    def lay(a, b):
        q = db.query(CheckHistory.details).filter(CheckHistory.created_at >= a)
        if b is not None:
            q = q.filter(CheckHistory.created_at < b)
        return q.order_by(CheckHistory.history_id.desc()).limit(TOI_DA_MAU).all()

    nen, n_nen = _phan_bo(lay(moc_nen, moc_gan))
    gan, n_gan = _phan_bo(lay(moc_gan, None))
    kq = {"recent_days": ngay_gan, "baseline_days": ngay_nen, "bins": CAC_NGAN[:-1] + [1.0],
          "baseline_counts": nen, "recent_counts": gan, "baseline_n": n_nen, "recent_n": n_gan}
    if n_nen < SO_MAU_TOI_THIEU or n_gan < SO_MAU_TOI_THIEU:
        return {**kq, "psi": None, "status": "INSUFFICIENT_DATA", "alert": False,
                "message": f"Chưa đủ dữ liệu (cần ít nhất {SO_MAU_TOI_THIEU} lượt mỗi giai đoạn)."}
    chi_so = psi(nen, gan)
    trang_thai = "DRIFT" if chi_so >= NGUONG_LECH else "WATCH" if chi_so >= NGUONG_CHU_Y else "STABLE"
    loi_nhan = {"DRIFT": "Phân bố điểm rủi ro đã lệch đáng kể so với giai đoạn nền; nên xem xét huấn luyện lại.",
                "WATCH": "Phân bố điểm rủi ro bắt đầu thay đổi; tiếp tục theo dõi.",
                "STABLE": "Phân bố điểm rủi ro ổn định."}[trang_thai]
    return {**kq, "psi": round(chi_so, 4), "status": trang_thai, "alert": trang_thai == "DRIFT", "message": loi_nhan}

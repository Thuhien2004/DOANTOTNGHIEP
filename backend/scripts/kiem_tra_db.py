"""Đếm số bảng trong từng database (chỉ đọc)."""
import re

import pyodbc
from app.core.config import get_settings

CHUOI = get_settings().db_connection


def dem_bang(db: str) -> int:
    conn = pyodbc.connect(re.sub(r"(?i)database=[^;]*", f"DATABASE={db}", CHUOI), autocommit=True)
    try:
        return conn.cursor().execute("SELECT COUNT(*) FROM sys.tables").fetchval()
    finally:
        conn.close()


if __name__ == "__main__":
    for ten in ["master", "TinGiaDB", "TinGiaDB_Test"]:
        try:
            print(ten, "số bảng:", dem_bang(ten))
        except Exception as loi:
            print(ten, "lỗi:", str(loi)[:150])

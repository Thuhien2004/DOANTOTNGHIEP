"""Tạo database TinGiaDB_Test từ schema (không đụng TinGiaDB thật)."""
import re
from pathlib import Path

import pyodbc
from app.core.config import get_settings

SCHEMA = Path(__file__).resolve().parents[2] / "schema_sqlserver MỚI.sql"


def main() -> None:
    sql = SCHEMA.read_text(encoding="utf-8-sig").replace("TinGiaDB", "TinGiaDB_Test")
    chuoi = re.sub(r"(?i)database=[^;]*", "DATABASE=master", get_settings().db_connection)
    conn = pyodbc.connect(chuoi, autocommit=True)
    try:
        cur = conn.cursor()
        for lo in re.split(r"^\s*GO\s*$", sql, flags=re.MULTILINE | re.IGNORECASE):
            if lo.strip():
                cur.execute(lo)
        print("Đã tạo TinGiaDB_Test.")
    finally:
        conn.close()


if __name__ == "__main__":
    main()

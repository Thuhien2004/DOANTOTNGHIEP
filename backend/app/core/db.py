"""Kết nối cơ sở dữ liệu SQL Server qua SQLAlchemy."""
from collections.abc import Iterator
from urllib.parse import quote_plus

from sqlalchemy import create_engine
from sqlalchemy.orm import DeclarativeBase, Session, sessionmaker

from app.core.config import get_settings


class Base(DeclarativeBase):
    pass


_odbc = quote_plus(get_settings().db_connection)
engine = create_engine(f"mssql+pyodbc:///?odbc_connect={_odbc}", pool_pre_ping=True)
SessionLocal = sessionmaker(bind=engine, autoflush=False, expire_on_commit=False)


def get_db() -> Iterator[Session]:
    db = SessionLocal()
    try:
        yield db
    finally:
        db.close()

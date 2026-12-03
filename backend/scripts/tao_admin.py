"""Tạo tài khoản ADMIN đầu tiên, hoặc nâng tài khoản đã có lên ADMIN (mục 5.2.1).

Chạy từ thư mục backend:
    ..\\.venv\\Scripts\\python.exe -m scripts.tao_admin --email EMAIL
Mật khẩu được nhập ẩn trong terminal, không hiển thị và không lưu.
"""
import argparse
import getpass

from app.core.db import SessionLocal
from app.core.security import hash_password
from app.models.user import User


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--email", required=True)
    args = parser.parse_args()
    email = args.email.strip().lower()

    db = SessionLocal()
    try:
        user = db.query(User).filter(User.email == email).first()
        if user is None:
            mat_khau = getpass.getpass("Đặt mật khẩu ADMIN (ẩn): ")
            if not 8 <= len(mat_khau.encode("utf-8")) <= 72:
                raise SystemExit("Mật khẩu phải từ 8 đến 72 byte.")
            user = User(email=email, password_hash=hash_password(mat_khau), role="ADMIN", status="ACTIVE")
            db.add(user)
            print("Đã tạo tài khoản ADMIN.")
        elif user.role == "ADMIN" and user.status == "ACTIVE":
            print("Tài khoản này đã là ADMIN đang hoạt động.")
        else:
            user.role = "ADMIN"
            user.status = "ACTIVE"
            print("Đã nâng tài khoản đã có lên ADMIN.")
        db.commit()
    finally:
        db.close()


if __name__ == "__main__":
    main()

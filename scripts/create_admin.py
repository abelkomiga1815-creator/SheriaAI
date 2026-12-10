"""Create (or promote) an administrator.

Usage:  python scripts/create_admin.py admin@example.com 'StrongPassword123'
"""
import getpass
import sys

import _bootstrap  # noqa: F401
from sqlalchemy import select

from app.core.database import SessionLocal
from app.core.security import hash_password
from app.models.user import User


def main() -> None:
    if len(sys.argv) < 2:
        print(__doc__)
        sys.exit(1)
    email = sys.argv[1].lower()
    password = sys.argv[2] if len(sys.argv) > 2 else getpass.getpass("Password: ")
    if len(password) < 8:
        print("Password must be at least 8 characters")
        sys.exit(1)
    db = SessionLocal()
    try:
        user = db.scalar(select(User).where(User.email == email))
        if user:
            user.role = "admin"
            user.password_hash = hash_password(password)
            print(f"Updated {email}: role=admin")
        else:
            db.add(User(email=email, password_hash=hash_password(password), role="admin", full_name="Administrator"))
            print(f"Created admin {email}")
        db.commit()
    finally:
        db.close()


if __name__ == "__main__":
    main()

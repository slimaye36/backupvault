import argparse
import getpass

from sqlalchemy import select

from app.auth.security import hash_password
from app.db import SessionLocal
from app.models import User, UserRole


def bootstrap_admin(email: str, password: str) -> int:
    email = email.strip().lower()
    if not email:
        raise SystemExit("Admin email is required")
    if len(password) < 8 or len(password) > 128:
        raise SystemExit("Admin password must be between 8 and 128 characters")

    db = SessionLocal()
    try:
        if db.scalar(select(User).where(User.role == UserRole.ADMIN)):
            raise SystemExit("An administrator already exists; bootstrap is one-time only")
        if db.scalar(select(User).where(User.email == email)):
            raise SystemExit("A user with this email already exists")
        user = User(
            email=email,
            password_hash=hash_password(password),
            role=UserRole.ADMIN,
            is_active=True,
            is_verified=True,
        )
        db.add(user)
        db.commit()
        print(f"Administrator created: {email}")
        return 0
    finally:
        db.close()


def main() -> int:
    parser = argparse.ArgumentParser(description="BackupVault administration commands")
    sub = parser.add_subparsers(dest="command", required=True)
    bootstrap = sub.add_parser("bootstrap-admin", help="Create the first administrator account")
    bootstrap.add_argument("--email", required=True)
    bootstrap.add_argument("--password")
    args = parser.parse_args()

    if args.command == "bootstrap-admin":
        password = args.password or getpass.getpass("Admin password: ")
        return bootstrap_admin(args.email, password)
    return 1


if __name__ == "__main__":
    raise SystemExit(main())

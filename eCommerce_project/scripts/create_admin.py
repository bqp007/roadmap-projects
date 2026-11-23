"""
Create an admin account, or promote an existing account to admin.
Usage:
    uv run python -m scripts.create_admin admin@example.com
"""

import argparse
import getpass

from sqlalchemy import select

from app.core.db import SessionLocal
from app.core.security import hash_password
from app.models.user import Role, User
from app.services.users import normalize_email


def main() -> None:
    parser = argparse.ArgumentParser(description="Create or promote an admin user.")
    parser.add_argument("email")
    email = normalize_email(parser.parse_args().email)

    with SessionLocal() as db:
        user = db.scalar(select(User).where(User.email == email))
        if user is None:
            password = getpass.getpass("Password for the new admin: ")
            if len(password) < 8:
                raise SystemExit("The password must be at least 8 characters.")
            db.add(User(email=email, password_hash=hash_password(password), role=Role.ADMIN))
            action = "Created"
        else:
            user.role = Role.ADMIN
            action = "Promoted"

        db.commit()

    print(f"{action} admin {email}")


if __name__ == "__main__":
    main()

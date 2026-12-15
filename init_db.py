import os

from app.models.user_model import create_user_table
from app import db
from app.models import User
from app.config import Config
from werkzeug.security import generate_password_hash


def main():
    Config.validate()
    email = os.getenv("BOOTSTRAP_ADMIN_EMAIL", "").strip()
    password = os.getenv("BOOTSTRAP_ADMIN_PASSWORD", "")
    if not email or not password:
        raise RuntimeError(
            "Set BOOTSTRAP_ADMIN_EMAIL and BOOTSTRAP_ADMIN_PASSWORD before initializing the admin."
        )

    create_user_table()
    admin = User(
        name=os.getenv("BOOTSTRAP_ADMIN_NAME", "Admin"),
        email=email,
        password=generate_password_hash(password),
        role="admin",
    )

    db.session.add(admin)
    db.session.commit()
    print("Database and initial administrator initialized.")


if __name__ == "__main__":
    main()
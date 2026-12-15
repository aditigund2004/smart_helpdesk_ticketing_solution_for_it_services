"""One-off CLI utility to reset an administrator password using environment credentials."""
import os
from pathlib import Path
import sys

from werkzeug.security import generate_password_hash

_PROJECT_ROOT = str(Path(__file__).resolve().parents[2])
if _PROJECT_ROOT not in sys.path:
    sys.path.insert(0, _PROJECT_ROOT)

from app.models.user_model import get_connection


def main():
    email = os.getenv("RESET_ADMIN_EMAIL", "").strip()
    new_password = os.getenv("RESET_ADMIN_PASSWORD", "")
    if not email or not new_password:
        raise RuntimeError(
            "Set RESET_ADMIN_EMAIL and RESET_ADMIN_PASSWORD before resetting an account."
        )

    connection = get_connection()
    try:
        cursor = connection.cursor()
        cursor.execute(
            "UPDATE users SET password=%s WHERE email=%s",
            (generate_password_hash(new_password), email),
        )
        if cursor.rowcount != 1:
            connection.rollback()
            raise RuntimeError("No single account matched RESET_ADMIN_EMAIL.")
        connection.commit()
        cursor.close()
    finally:
        connection.close()

    print("Administrator password updated.")


if __name__ == "__main__":
    main()

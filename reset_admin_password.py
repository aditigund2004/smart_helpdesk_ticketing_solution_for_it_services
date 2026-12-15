from werkzeug.security import generate_password_hash
import os

from app.models.user_model import get_connection
from werkzeug.security import generate_password_hash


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
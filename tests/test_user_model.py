import pytest
import random
from app.models.user_model import get_user_by_email, create_user, get_connection


# ✅ TEST 1: Database Connection
def test_db_connection():
    conn = get_connection()
    assert conn is not None
    conn.close()


# ✅ TEST 2: Create User + Fetch
def test_create_and_get_user():

    # generate unique email (avoid duplicate error)
    email = f"test{random.randint(1000,9999)}@gmail.com"

    create_user(
        "test_user",
        email,
        "123456",
        "user"
    )

    user = get_user_by_email(email)

    assert user is not None
    assert user["email"] == email
    assert user["role"] == "user"

    # 🧹 CLEANUP (important)
    conn = get_connection()
    cur = conn.cursor()
    cur.execute("DELETE FROM users WHERE email=%s", (email,))
    conn.commit()
    cur.close()
    conn.close()


# ✅ TEST 3: Existing User Fetch
def test_existing_user():
    user = get_user_by_email("aditi@helpdesk.com")

    assert user is not None
    assert user["role"] == "technician"
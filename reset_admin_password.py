from werkzeug.security import generate_password_hash
import mysql.connector

# 🔐 Admin details
EMAIL = "sonali@gmail.com"
NEW_PASSWORD = "admin123"

# 🔌 MySQL connection
conn = mysql.connector.connect(
    host="localhost",
    user="root",
    password="root",
    database="MySQL"
)

cursor = conn.cursor()

# 🔒 Hash password
hashed_password = generate_password_hash(NEW_PASSWORD)

# 🔄 Update password
cursor.execute(
    "UPDATE users SET password=%s WHERE email=%s",
    (hashed_password, EMAIL)
)

conn.commit()

print("✅ Admin password reset successfully!")

cursor.close()
conn.close()
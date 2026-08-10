from app.models.user_model import create_user_table
from app import db
from app.models import User
from werkzeug.security import generate_password_hash



create_user_table()
print("User table created successfully")

admin = User(
    name="Admin",
    email="admin@gmail.com",
    password=generate_password_hash("admin123"),
    role="admin"
)

db.session.add(admin)
db.session.commit()
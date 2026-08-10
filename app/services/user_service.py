from app.models.user_model import User
from app import db


def get_user_by_id(user_id):
    return User.query.get(user_id)


def update_user(user_id, name, email):
    user = User.query.get(user_id)
    if user:
        user.name = name
        user.email = email
        db.session.commit()
    return user
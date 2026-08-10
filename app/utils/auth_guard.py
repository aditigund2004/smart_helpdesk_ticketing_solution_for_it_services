from functools import wraps
from flask import session, redirect, url_for

def role_required(role):

    def decorator(func):

        @wraps(func)
        def wrapper(*args, **kwargs):

            if session.get("role") != role:
                return redirect(url_for("auth.login"))

            return func(*args, **kwargs)

        return wrapper

    return decorator
import re

from flask import Blueprint, render_template, request, redirect, session, url_for, flash
# from app.models.user_model import User
from werkzeug.security import generate_password_hash, check_password_hash
from app.models.user_model import create_user, get_user_by_email, get_user_by_role,get_user_by_id, update_user
# from app.services.user_service import get_user_by_id, update_user

import random
from flask_mail import Message
from app import mail

auth_bp = Blueprint("auth", __name__, url_prefix="/auth")



EMAIL_REGEX = r'^[\w\.-]+@[\w\.-]+\.\w+$'

# ---------------- HOME ----------------
@auth_bp.route("/")
def home():
    return render_template("auth/login.html")


# ---------------- REGISTER ----------------
@auth_bp.route("/register", methods=["GET", "POST"])
def register():

    if request.method == "GET":
        return render_template("auth/register.html")

    name = request.form["name"]
    email = request.form["email"]
    password = request.form["password"]
    role = request.form.get("role")

    if not role:
        flash("Please select a role")
        return redirect(url_for("auth.register"))

    role = role.strip().lower()
    team = request.form.get("team")

    existing_user = get_user_by_email(email)
    
    if role == "technician" and not team:
        flash("Please select a team for technician", "error")
        return redirect(url_for("auth.register"))
    
     # ✅ Email validation
    if not re.match(EMAIL_REGEX, email):
        flash("Invalid email format")
        return redirect(url_for('auth.register'))

    # ✅ Password strength (basic)
    if len(password) < 6:
        flash("Password must be at least 6 characters")
        return redirect(url_for('auth.register'))

    if existing_user:
        flash("Email already registered")
        return redirect(url_for('auth.register'))

    # ✅ Hash password
    hashed_password = generate_password_hash(password)

    create_user(name, email, hashed_password, role, team)

    flash("Account created successfully. Please login.")
    return redirect(url_for('auth.login'))



# ---------------- LOGIN ----------------
@auth_bp.route("/login", methods=["GET", "POST"])
def login():

    if request.method == "GET":
        return render_template("auth/login.html")

    email = request.form["email"]
    password = request.form["password"]
    role = request.form["role"].strip().lower()
    
    # ✅ Validate email format
    if not re.match(EMAIL_REGEX, email):
        flash("Invalid email format")
        return redirect(url_for('auth.login'))
     # ✅ Get user
    user = get_user_by_email(email)

    if not user:
        flash("User not found")
        return redirect(url_for('auth.login'))

     # ✅ PASSWORD CHECK (FINAL FIX)
    if not check_password_hash(user["password"], password):
        flash("Incorrect password")
        return redirect(url_for('auth.login'))
    

    if user["role"] != role:
        flash("Role mismatch")
        return redirect(url_for("auth.login"))

    # SESSION
    session["user_id"] = user["id"]
    session["name"] = user["name"]
    session["role"] = user["role"]

    # REDIRECT BASED ON ROLE
    if role == "user":
        return redirect("/user/dashboard")

    elif role == "technician":
        return redirect("/technician/dashboard")

    elif role == "admin":
        return redirect("/admin/dashboard")

    flash("Invalid login")
    return redirect(url_for("auth.login"))


# ---------------- LOGOUT ----------------
@auth_bp.route("/logout")
def logout():
    session.clear()
    return redirect(url_for("auth.login"))

@auth_bp.route("/forgot-password", methods=["GET", "POST"])
def forgot_password():

    if request.method == "GET":
        return render_template("auth/forgot_password.html")

    email = request.form["email"]
    secret = request.form["secret"]

    user = get_user_by_email(email)

    if not user or user["role"] != "admin":
        flash("Invalid admin email")
        return redirect(url_for("auth.forgot_password"))

    # 🔐 SECRET KEY CHECK
    ADMIN_SECRET = "superadmin123"

    if secret != ADMIN_SECRET:
        flash("Invalid secret key")
        return redirect(url_for("auth.forgot_password"))

    # 🔢 GENERATE OTP
    otp = str(random.randint(100000, 999999))
    session["reset_otp"] = otp
    session["reset_email"] = email

    # 📧 SEND EMAIL
    msg = Message(
        "Admin Password Reset OTP",
        sender="aditigund19@gmail.com",
        recipients=[email]
    )
    msg.body = f"Your OTP is: {otp}"

    mail.send(msg)

    flash("OTP sent to your email")

    return redirect(url_for("auth.verify_otp"))

@auth_bp.route("/reset-password", methods=["GET", "POST"])
def reset_password():

    if "reset_email" not in session:
        return redirect(url_for("auth.login"))

    if request.method == "GET":
        return render_template("auth/reset_password.html")

    new_password = request.form["password"]
    hashed_password = generate_password_hash(new_password)

    from app.models.user_model import update_password

    update_password(session["reset_email"], hashed_password)

    # CLEAR SESSION
    session.pop("reset_email", None)
    session.pop("reset_otp", None)

    flash("Password updated successfully")

    return redirect(url_for("auth.login"))


# ---------------- USER FORGOT PASSWORD ----------------
@auth_bp.route("/user-forgot-password", methods=["GET", "POST"])
def user_forgot_password():

    if request.method == "GET":
        return render_template("auth/user_forgot_password.html")

    email = request.form["email"]
    print("EMAIL:", email)

    user = get_user_by_email(email)
    print("USER:", user)
    
    if not user:
        flash("User not found")
        return redirect(url_for("auth.user_forgot_password"))

    # ✅ AUTO DETECT ROLE
    role = user["role"].lower()
    
    # GENERATE OTP
    otp = str(random.randint(100000, 999999))


    # Store email in session
    session["reset_email"] = email
    # session["reset_role"] = "user"
    role = user["role"].lower()
    session["reset_role"] = role
    session["otp"] = otp
    
    print("OTP:", otp)
    
    print("ROLE FROM DB:", user["role"])
    
    # SEND EMAIL
    msg = Message("OTP for Password Reset",
                  sender="your_email@gmail.com",
                  recipients=[email])

    msg.body = f"Your OTP is: {otp}"

    # mail.send(msg)

    return redirect(url_for("auth.verify_otp"))


# ---------------- TECHNICIAN FORGOT PASSWORD ----------------
@auth_bp.route("/technician-forgot-password", methods=["GET", "POST"])
def technician_forgot_password():

    if request.method == "GET":
        return render_template("auth/technician_forgot_password.html")

    email = request.form["email"]

    user = get_user_by_email(email)
    
    if not user:
        flash("Technician not found")
        return redirect(url_for("auth.technician_forgot_password"))
    
    otp = str(random.randint(100000, 999999))

    session["reset_email"] = email
    # session["reset_role"] = "technician"
    role = user["role"].lower()
    session["reset_role"] = role
    session["otp"] = otp

    msg = Message("OTP for Password Reset",
                  sender="your_email@gmail.com",
                  recipients=[email])

    msg.body = f"Your OTP is: {otp}"

    mail.send(msg)

    return redirect(url_for("auth.verify_otp"))



@auth_bp.route("/user_reset-password", methods=["GET", "POST"])
def user_reset_password():

    if "reset_email" not in session:
        return redirect(url_for("auth.login"))

    if request.method == "GET":
        return render_template("auth/user_reset_password.html")

    new_password = request.form["password"]
    
    from werkzeug.security import generate_password_hash
    hashed_password = generate_password_hash(new_password)

    from app.models.user_model import update_password
    update_password(session["reset_email"], hashed_password)
    
    session.clear()

    flash("Password reset successful")

    return redirect(url_for("auth.login"))



@auth_bp.route("/verify-otp", methods=["GET", "POST"])
def verify_otp():

    if request.method == "GET":
        return render_template("auth/verify_otp.html")

    entered_otp = request.form["otp"]

    if entered_otp != session.get("otp"):
        flash("Invalid OTP")
        return redirect(url_for("auth.verify_otp"))

     # ✅ FIX HERE
    role = session.get("reset_role")

    if role == "user":
        return redirect(url_for("auth.user_reset_password"))

    elif role == "technician":
        return redirect(url_for("auth.user_reset_password")) 
    
    elif role == "admin":
        return redirect(url_for("auth.reset_password"))

    return redirect(url_for("auth.login"))



@auth_bp.route("/profile", methods=["GET", "POST"])
def profile():
    if "user_id" not in session:
        return redirect(url_for("auth.login_page"))

    user = get_user_by_id(session["user_id"])

    if request.method == "POST":
        name = request.form["name"]
        email = request.form["email"]

        update_user(session["user_id"], name, email)

        flash("Profile updated successfully!", "success")
        return redirect(url_for("auth.profile"))

    return render_template("user/profile.html", user=user)
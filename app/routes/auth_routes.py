import re

from flask import Blueprint, render_template, request, redirect, session, url_for, flash
# from app.models.user_model import User
from werkzeug.security import generate_password_hash, check_password_hash
from app.models.user_model import create_user, get_user_by_email, get_user_by_role,get_user_by_id, update_user
from app.models.saas_model import get_company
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
def _is_valid_company(company):
    if not company:
        return False
    if (company.get("status") or "").lower() != "active":
        return False
    sub_status = (company.get("subscription_status") or "").lower()
    if sub_status in ("suspended", "canceled", "expired"):
        return False
    return True


@auth_bp.route("/register", methods=["GET", "POST"])
def register():

    from app.models.saas_model import ensure_saas_schema, ensure_within_plan, list_companies
    ensure_saas_schema()

    if request.method == "GET":
        valid_companies = [c for c in list_companies() if _is_valid_company(c)]
        return render_template("auth/register.html", companies=valid_companies)

    name = (request.form.get("name") or "").strip()
    email = (request.form.get("email") or "").strip()
    password = request.form.get("password") or ""
    role = (request.form.get("role") or "user").strip().lower()
    if role != "user":
        flash("Employee accounts are created by your Company Admin. Sign in if you already have an account.", "error")
        return redirect(url_for("auth.register"))
    team = request.form.get("team")

    if not name or not email or not password:
        flash("Please fill in your name, email, and password.", "error")
        return redirect(url_for("auth.register"))

    # ✅ Email validation
    if not re.match(EMAIL_REGEX, email):
        flash("Invalid email format", "error")
        return redirect(url_for('auth.register'))

    email_domain = email.rsplit("@", 1)[-1].lower().strip()
    company_id = request.form.get("company_id", type=int)
    company = get_company(company_id) if company_id else None

    if not company:
        for candidate in list_companies():
            cand_domain = (candidate.get("domain") or "").lower().lstrip("@").strip()
            if cand_domain and cand_domain == email_domain and _is_valid_company(candidate):
                company = candidate
                company_id = candidate["id"]
                break

    if not _is_valid_company(company):
        flash("Please select a valid, active organization to create an account.", "error")
        return redirect(url_for("auth.register"))

    existing_user = get_user_by_email(email)

    if role == "technician" and not team:
        flash("Please select a team for technician", "error")
        return redirect(url_for("auth.register"))

    try:
        from app.services.feature_service import get_feature_config
        sec_cfg = get_feature_config("security_organization")
    except Exception:
        sec_cfg = {}

    domain = (company.get("domain") or "").lower().lstrip("@").strip()
    if sec_cfg.get("enforce_domain_signup", True) and domain and email_domain != domain:
        flash(f"Use your organization's @{domain} email address to join this workspace.", "error")
        return redirect(url_for("auth.register"))

    try:
        ensure_within_plan(company["id"], "seats")
    except ValueError as exc:
        flash(str(exc), "error")
        return redirect(url_for("auth.register"))

    # ✅ Password strength (policy-driven with safe minimum 6)
    min_pw_len = max(6, int(sec_cfg.get("min_password_length") or 6))
    if len(password) < min_pw_len:
        flash(f"Password must be at least {min_pw_len} characters", "error")
        return redirect(url_for('auth.register'))

    if existing_user:
        flash("Email already registered", "error")
        return redirect(url_for('auth.register'))

    # ✅ Hash password
    hashed_password = generate_password_hash(password)

    create_user(name, email, hashed_password, role, team, company_id=company["id"])

    flash("Account created successfully. Please login.")
    return redirect(url_for('auth.login'))



# ---------------- LOGIN ----------------
@auth_bp.route("/login", methods=["GET", "POST"])
def login():

    from app.models.saas_model import ensure_saas_schema
    ensure_saas_schema()

    if request.method == "GET":
        return render_template("auth/login.html")

    email = request.form["email"]
    password = request.form["password"]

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

    stored_role = "company_admin" if user["role"] == "admin" else user["role"]
    role = (stored_role or "").strip().lower()

    if (user.get("status") or "active").lower() not in ("active", "enabled"):
        flash("This account is disabled. Contact your administrator.", "error")
        return redirect(url_for("auth.login"))
    if user.get("company_id"):
        company = get_company(user["company_id"])
        if (not company or company.get("status") != "active" or
                company.get("subscription_status") in ("suspended", "canceled", "expired")):
            flash("This organization is currently unavailable. Contact your Company Admin.", "error")
            return redirect(url_for("auth.login"))

    # SESSION
    session.clear()
    session["user_id"] = user["id"]
    session["name"] = user["name"]
    session["role"] = stored_role
    session["custom_role_key"] = user.get("custom_role_key")
    session["company_id"] = user.get("company_id")

    try:
        from app.models.saas_model import record_login_activity
        client_ip = (request.headers.get("X-Forwarded-For") or request.remote_addr or "127.0.0.1").split(",")[0].strip()[:64]
        session["login_activity_id"] = record_login_activity(
            user["id"],
            user["name"],
            user.get("email"),
            stored_role,
            user.get("company_id"),
            client_ip,
            user_status=(user.get("status") or "active"),
        )
    except Exception:
        pass

    # REDIRECT BASED ON ROLE
    if role == "super_admin":
        return redirect("/saas/dashboard")
    if role == "user":
        return redirect("/user/dashboard")

    elif role == "technician":
        return redirect("/technician/dashboard")

    elif role in ("admin", "company_admin"):
        return redirect("/admin/dashboard")

    flash("Invalid login")
    return redirect(url_for("auth.login"))


# ---------------- LOGOUT ----------------
@auth_bp.route("/logout")
def logout():
    if session.get("impersonation_id"):
        try:
            from app.models.saas_model import finish_impersonation_session, log_saas_event, mark_logout_activity
            original_id = session.get("impersonator_id")
            original_name = session.get("impersonator_name") or "Super Admin"
            sid = session.get("impersonation_id")
            finish_impersonation_session(sid, "logout")
            log_saas_event(original_id, original_name, None, "Signed out during impersonation",
                           "security", "impersonation", sid, ip_address=request.remote_addr)
            mark_logout_activity(session.get("login_activity_id"), original_id)
        except Exception:
            pass
        session.clear()
        return redirect(url_for("auth.login"))
    try:
        from app.models.saas_model import mark_logout_activity
        mark_logout_activity(session.get("login_activity_id"), session.get("user_id"))
    except Exception:
        pass
    session.clear()
    return redirect(url_for("auth.login"))

@auth_bp.route("/forgot-password", methods=["GET", "POST"])
def forgot_password():

    if request.method == "GET":
        return render_template("auth/forgot_password.html")

    email = request.form["email"]
    secret = request.form["secret"]

    user = get_user_by_email(email)

    if not user or user["role"] not in ("admin", "company_admin", "super_admin"):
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
    
    elif role in ("admin", "company_admin", "super_admin"):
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

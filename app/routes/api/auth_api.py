"""REST API endpoints for authentication, session bootstrap, profile, and password recovery."""
import random
import re
from flask import request, session
from flask_mail import Message
from werkzeug.security import check_password_hash, generate_password_hash

from app import mail
from app.models.saas_model import (
    ensure_saas_schema,
    ensure_within_plan,
    finish_impersonation_session,
    get_company,
    list_announcements,
    list_companies,
    log_saas_event,
    mark_logout_activity,
    platform_setting,
    record_login_activity,
)
from app.models.ticket_model import get_all_tickets, get_user_tickets
from app.models.user_model import create_user, get_user_by_email, get_user_by_id, update_password, update_user
from app.services.feature_service import get_feature_config, get_org_feature_matrix
from app.services.itsm_analytics_service import evaluate_sla_status
from app.services.rbac_service import get_effective_permissions

from .common import api_bp, api_error, api_ok, require_auth

EMAIL_REGEX = r"^[\w\.-]+@[\w\.-]+\.\w+$"


def _is_valid_company(company):
    if not company:
        return False
    if (company.get("status") or "").lower() != "active":
        return False
    if (company.get("subscription_status") or "").lower() in ("suspended", "canceled", "expired"):
        return False
    return True


def _dashboard_for_role(role):
    role = (role or "").lower()
    if role == "super_admin":
        return "/saas/dashboard"
    if role == "user":
        return "/user/dashboard"
    if role == "technician":
        return "/technician/dashboard"
    if role in ("admin", "company_admin"):
        return "/admin/dashboard"
    return "/login"


def _build_session_context():
    ensure_saas_schema()
    platform_name = platform_setting("platform_name") or "SmartDesk AI"
    maintenance_mode = (platform_setting("maintenance_mode") or "0") == "1"

    if "user_id" not in session:
        return {
            "authenticated": False,
            "user": None,
            "org_features": {},
            "user_perms": {},
            "nav_notifications": [],
            "nav_unread_count": 0,
            "impersonation": None,
            "impersonation_csrf_token": None,
            "announcements": [],
            "unread_announcement_count": 0,
            "platform_name": platform_name,
            "maintenance_mode": maintenance_mode,
        }

    role = session.get("role")
    user_row = get_user_by_id(session.get("user_id"))
    announcements = []
    try:
        from app.services.announcement_service import list_active_announcements_for_user
        announcements = list_active_announcements_for_user(
            session.get("user_id"),
            session.get("company_id"),
            role,
            session.get("custom_role_key"),
        )[:12]
    except Exception:
        announcements = []
    user_payload = {
        "id": session.get("user_id"),
        "name": session.get("name") or (user_row.get("name") if user_row else "User"),
        "email": user_row.get("email") if user_row else None,
        "role": role,
        "team": user_row.get("team") if user_row else None,
        "custom_role_key": session.get("custom_role_key"),
        "company_id": session.get("company_id"),
        "redirect_to": _dashboard_for_role(role),
    }

    org_feats = {}
    user_perms = {}
    alerts = []

    if role != "super_admin":
        try:
            org_feats = get_org_feature_matrix(session.get("company_id"))
            user_perms = get_effective_permissions(
                role=role,
                custom_role_key=session.get("custom_role_key"),
                company_id=session.get("company_id"),
            )
            tickets = get_all_tickets() if role in ("admin", "company_admin", "technician") else get_user_tickets(session["user_id"])
            for t in tickets:
                sla = evaluate_sla_status(t)
                if sla["breached"] or sla["level"] == "warning" or t.get("escalated"):
                    alerts.append({
                        "id": t["id"],
                        "ticket_number": t.get("ticket_number") or f"TCK-{t['id']}",
                        "title": t.get("title"),
                        "status": sla["label"] if sla["label"] != "On Track" else "Escalated",
                        "level": "danger" if sla["breached"] or t.get("escalated") else "warning",
                    })
                if len(alerts) >= 6:
                    break
        except Exception:
            pass

    return {
        "authenticated": True,
        "user": user_payload,
        "org_features": org_feats,
        "user_perms": user_perms,
        "nav_notifications": alerts,
        "nav_unread_count": len(alerts),
        "impersonation": session.get("impersonation_info") if session.get("impersonation_id") else None,
        "impersonation_csrf_token": session.get("impersonation_csrf_token") if session.get("impersonation_id") else None,
        "announcements": announcements,
        "unread_announcement_count": sum(1 for a in announcements if not a.get("is_read")),
        "platform_name": platform_name,
        "maintenance_mode": maintenance_mode,
    }


@api_bp.route("/auth/me", methods=["GET"])
def api_auth_me():
    return api_ok(_build_session_context())


@api_bp.route("/auth/companies", methods=["GET"])
def api_public_companies():
    ensure_saas_schema()
    companies = [
        {"id": c["id"], "name": c["name"], "domain": (c.get("domain") or "").lstrip("@").lower().strip()}
        for c in list_companies()
        if _is_valid_company(c)
    ]
    return api_ok({"companies": companies})


@api_bp.route("/auth/login", methods=["POST"])
def api_auth_login():
    ensure_saas_schema()
    body = request.get_json(silent=True) or {}
    email = (body.get("email") or "").strip()
    password = body.get("password") or ""

    if not re.match(EMAIL_REGEX, email):
        return api_error("Invalid email format", 400)

    user = get_user_by_email(email)
    if not user:
        return api_error("User not found", 401)
    if not check_password_hash(user["password"], password):
        return api_error("Incorrect password", 401)

    stored_role = "company_admin" if user["role"] == "admin" else user["role"]
    role = (stored_role or "").strip().lower()

    if (user.get("status") or "active").lower() not in ("active", "enabled"):
        return api_error("This account is disabled. Contact your administrator.", 403)

    if user.get("company_id"):
        company = get_company(user["company_id"])
        if (not company or company.get("status") != "active" or
                company.get("subscription_status") in ("suspended", "canceled", "expired")):
            return api_error("This organization is currently unavailable. Contact your Company Admin.", 403)

    session.clear()
    session["user_id"] = user["id"]
    session["name"] = user["name"]
    session["role"] = stored_role
    session["custom_role_key"] = user.get("custom_role_key")
    session["company_id"] = user.get("company_id")

    try:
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

    ctx = _build_session_context()
    ctx["redirect_to"] = _dashboard_for_role(role)
    return api_ok(ctx)


@api_bp.route("/auth/register", methods=["POST"])
def api_auth_register():
    ensure_saas_schema()
    body = request.get_json(silent=True) or {}
    name = (body.get("name") or "").strip()
    email = (body.get("email") or "").strip()
    password = body.get("password") or ""
    role = (body.get("role") or "user").strip().lower()
    if role != "user":
        return api_error("Employee accounts are created by your Company Admin. Sign in if you already have an account.", 400)

    if not name or not email or not password:
        return api_error("Please fill in your name, email, and password.", 400)
    if not re.match(EMAIL_REGEX, email):
        return api_error("Invalid email format", 400)

    email_domain = email.rsplit("@", 1)[-1].lower().strip()
    raw_cid = body.get("company_id")
    company_id = int(raw_cid) if str(raw_cid or "").isdigit() else None
    company = get_company(company_id) if company_id else None

    if not company:
        for candidate in list_companies():
            cand_domain = (candidate.get("domain") or "").lower().lstrip("@").strip()
            if cand_domain and cand_domain == email_domain and _is_valid_company(candidate):
                company = candidate
                company_id = candidate["id"]
                break

    if not _is_valid_company(company):
        return api_error("Please select a valid, active organization to create an account.", 400)

    existing_user = get_user_by_email(email)
    try:
        sec_cfg = get_feature_config("security_organization")
    except Exception:
        sec_cfg = {}

    domain = (company.get("domain") or "").lower().lstrip("@").strip()
    if sec_cfg.get("enforce_domain_signup", True) and domain and email_domain != domain:
        return api_error(f"Use your organization's @{domain} email address to join this workspace.", 400)

    try:
        ensure_within_plan(company["id"], "seats")
        ensure_within_plan(company["id"], "employees")
    except ValueError as exc:
        return api_error(str(exc), 400)

    min_pw_len = max(6, int(sec_cfg.get("min_password_length") or 6))
    if len(password) < min_pw_len:
        return api_error(f"Password must be at least {min_pw_len} characters", 400)
    if existing_user:
        return api_error("Email already registered", 409)

    create_user(name, email, generate_password_hash(password), role, None, company_id=company["id"])
    return api_ok({"message": "Account created successfully. Please sign in."}, 201)


@api_bp.route("/auth/logout", methods=["POST"])
def api_auth_logout():
    if session.get("impersonation_id"):
        try:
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
        return api_ok({"ok": True})

    try:
        mark_logout_activity(session.get("login_activity_id"), session.get("user_id"))
    except Exception:
        pass
    session.clear()
    return api_ok({"ok": True})


@api_bp.route("/auth/profile", methods=["GET", "PUT"])
def api_auth_profile():
    err = require_auth()
    if err:
        return err
    user = get_user_by_id(session["user_id"])
    if request.method == "PUT":
        body = request.get_json(silent=True) or {}
        name = (body.get("name") or "").strip()
        email = (body.get("email") or "").strip()
        if not name or not email:
            return api_error("Name and email are required.", 400)
        if not re.match(EMAIL_REGEX, email):
            return api_error("Invalid email format.", 400)
        update_user(session["user_id"], name, email)
        session["name"] = name
        user = get_user_by_id(session["user_id"])
        return api_ok({"message": "Profile updated successfully.", "user": {
            "id": user["id"], "name": user["name"], "email": user["email"], "role": session.get("role"), "team": user.get("team")
        }})
    return api_ok({"user": {
        "id": user["id"], "name": user["name"], "email": user["email"], "role": session.get("role"), "team": user.get("team")
    }})


@api_bp.route("/auth/forgot-password", methods=["POST"])
def api_forgot_password():
    body = request.get_json(silent=True) or {}
    email = (body.get("email") or "").strip()
    mode = (body.get("mode") or "user").strip().lower()
    secret = body.get("secret") or ""

    user = get_user_by_email(email)
    if not user:
        return api_error("User not found", 404)

    role = (user.get("role") or "").lower()
    if mode == "admin":
        if role not in ("admin", "company_admin", "super_admin"):
            return api_error("Invalid admin email", 400)
        if secret != "superadmin123":
            return api_error("Invalid secret key", 403)

    otp = str(random.randint(100000, 999999))
    session["reset_email"] = email
    session["reset_role"] = role
    session["otp"] = otp
    session["reset_otp"] = otp

    try:
        msg = Message("OTP for Password Reset", sender="aditigund19@gmail.com", recipients=[email])
        msg.body = f"Your OTP is: {otp}"
        mail.send(msg)
    except Exception:
        # Mail may not be configured in local/sandbox environments; keep session OTP active
        pass

    return api_ok({"message": "OTP sent to your email address.", "next": "/verify-otp"})


@api_bp.route("/auth/verify-otp", methods=["POST"])
def api_verify_otp():
    body = request.get_json(silent=True) or {}
    entered_otp = (body.get("otp") or "").strip()
    expected = session.get("otp") or session.get("reset_otp")
    if not expected or entered_otp != expected:
        return api_error("Invalid OTP", 400)
    session["otp_verified"] = True
    return api_ok({"message": "OTP verified.", "role": session.get("reset_role"), "next": "/reset-password"})


@api_bp.route("/auth/reset-password", methods=["POST"])
def api_reset_password():
    if "reset_email" not in session:
        return api_error("Reset session expired. Request a new OTP.", 400)
    body = request.get_json(silent=True) or {}
    new_password = body.get("password") or ""
    if len(new_password) < 6:
        return api_error("Password must be at least 6 characters.", 400)
    update_password(session["reset_email"], generate_password_hash(new_password))
    session.pop("reset_email", None)
    session.pop("otp", None)
    session.pop("reset_otp", None)
    session.pop("reset_role", None)
    session.pop("otp_verified", None)
    return api_ok({"message": "Password reset successful. Please sign in."})

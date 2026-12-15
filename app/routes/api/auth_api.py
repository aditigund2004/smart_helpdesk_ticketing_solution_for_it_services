"""REST API endpoints for authentication, session bootstrap, profile, and password recovery."""
from datetime import datetime
import random
import re
from flask import request, session
from flask_mail import Message
from werkzeug.security import check_password_hash, generate_password_hash

from app import mail
from app.models.saas_model import (
    create_company,
    ensure_saas_schema,
    ensure_within_plan,
    finish_impersonation_session,
    get_company,
    get_invitation_by_token,
    list_announcements,
    list_companies,
    list_plans,
    log_saas_event,
    mark_invitation_accepted,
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
        {
            "id": c["id"],
            "name": c["name"],
            "domain": (c.get("domain") or "").lstrip("@").lower().strip(),
            "org_type": c.get("org_type") or "",
        }
        for c in list_companies()
        if _is_valid_company(c)
    ]
    return api_ok({"companies": companies})


@api_bp.route("/auth/invitations/<token>", methods=["GET"])
def api_validate_invitation(token):
    ensure_saas_schema()
    inv = get_invitation_by_token(token)
    if not inv:
        return api_error("Invitation link is invalid or not found.", 404)
    if (inv.get("status") or "").lower() != "pending":
        return api_error("This invitation has already been used or revoked.", 400)
    expires_at = inv.get("expires_at")
    if expires_at and isinstance(expires_at, datetime) and expires_at < datetime.now():
        return api_error("This invitation has expired.", 400)
    if (inv.get("company_status") or "").lower() != "active":
        return api_error("This organization is currently unavailable.", 403)
    return api_ok({
        "invitation": {
            "token": inv["token"],
            "company_id": inv["company_id"],
            "company_name": inv.get("company_name"),
            "company_org_type": inv.get("company_org_type") or "",
            "company_domain": (inv.get("company_domain") or "").lstrip("@").lower().strip(),
            "email": inv.get("email") or "",
            "role": inv.get("role") or "user",
            "department": inv.get("department") or "",
        }
    })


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

    user_status = (user.get("status") or "active").lower()
    if user_status == "pending":
        return api_error("Your account is pending approval from your Organization Admin.", 403)
    if user_status == "rejected":
        return api_error("Your registration request was declined by the Organization Admin.", 403)
    if user_status not in ("active", "enabled"):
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


@api_bp.route("/auth/register-organization", methods=["POST"])
def api_auth_register_organization():
    ensure_saas_schema()
    body = request.get_json(silent=True) or {}
    name = (body.get("name") or "").strip()
    email = (body.get("email") or "").strip().lower()
    password = body.get("password") or ""
    org_name = (body.get("org_name") or "").strip()
    org_email = (body.get("org_email") or "").strip().lower()
    contact_number = (body.get("contact_number") or "").strip()
    org_type = (body.get("org_type") or "").strip()
    domain = (body.get("domain") or "").strip().lower().lstrip("@")

    if not all((name, email, password, org_name, org_email, contact_number, org_type)):
        return api_error(
            "Please complete your account details and all organization details (Name, Email, Contact Number, Type).",
            400,
        )
    if not re.match(EMAIL_REGEX, email):
        return api_error("Invalid account email format.", 400)
    if not re.match(EMAIL_REGEX, org_email):
        return api_error("Invalid organization email format.", 400)

    try:
        sec_cfg = get_feature_config("security_organization")
    except Exception:
        sec_cfg = {}
    min_pw_len = max(6, int(sec_cfg.get("min_password_length") or 6))
    if len(password) < min_pw_len:
        return api_error(f"Password must be at least {min_pw_len} characters.", 400)

    if get_user_by_email(email):
        return api_error("Email already registered.", 409)

    plans = list_plans(active_only=True) or list_plans()
    if not plans:
        return api_error("No subscription plans are configured yet.", 500)
    starter = next((p for p in plans if (p.get("code") or "").lower() == "starter"), plans[0])
    plan_id = starter["id"]

    try:
        company_id = create_company(
            org_name,
            domain,
            plan_id,
            email=org_email,
            contact_number=contact_number,
            org_type=org_type,
        )
        admin_id = create_user(
            name,
            email,
            generate_password_hash(password),
            "company_admin",
            None,
            company_id=company_id,
            status="active",
        )
    except ValueError as exc:
        return api_error(str(exc), 400)

    session.clear()
    session["user_id"] = admin_id
    session["name"] = name
    session["role"] = "company_admin"
    session["custom_role_key"] = None
    session["company_id"] = company_id

    try:
        log_saas_event(
            admin_id,
            name,
            email,
            f"Self-registered new organization: {org_name}",
            category="organization",
            target_type="company",
            target_id=company_id,
            details=f"Type: {org_type}, Contact: {contact_number}",
            ip_address=request.remote_addr,
        )
        client_ip = (request.headers.get("X-Forwarded-For") or request.remote_addr or "127.0.0.1").split(",")[0].strip()[:64]
        session["login_activity_id"] = record_login_activity(
            admin_id, name, email, "company_admin", company_id, client_ip, user_status="active"
        )
    except Exception:
        pass

    ctx = _build_session_context()
    ctx["redirect_to"] = "/admin/dashboard"
    ctx["company"] = get_company(company_id)
    ctx["message"] = f"Organization '{org_name}' created. Welcome to your Organization Admin dashboard!"
    return api_ok(ctx, 201)


@api_bp.route("/auth/register", methods=["POST"])
def api_auth_register():
    ensure_saas_schema()
    body = request.get_json(silent=True) or {}
    name = (body.get("name") or "").strip()
    email = (body.get("email") or "").strip().lower()
    password = body.get("password") or ""
    role = (body.get("role") or "user").strip().lower()
    invite_token = (body.get("invite_token") or "").strip()
    department = (body.get("department") or "").strip() or None
    if role != "user" and not invite_token:
        return api_error("Employee accounts are created by your Company Admin. Sign in if you already have an account.", 400)

    if not name or not email or not password:
        return api_error("Please fill in your name, email, and password.", 400)
    if not re.match(EMAIL_REGEX, email):
        return api_error("Invalid email format", 400)

    email_domain = email.rsplit("@", 1)[-1].lower().strip()
    invitation = None
    team = None

    if invite_token:
        invitation = get_invitation_by_token(invite_token)
        if not invitation:
            return api_error("Invitation token is invalid or not found.", 400)
        if (invitation.get("status") or "").lower() != "pending":
            return api_error("This invitation has already been used or revoked.", 400)
        expires_at = invitation.get("expires_at")
        if expires_at and isinstance(expires_at, datetime) and expires_at < datetime.now():
            return api_error("This invitation has expired.", 400)
        if invitation.get("email") and invitation["email"].lower().strip() != email:
            return api_error("This invitation was issued for a different email address.", 400)
        company_id = invitation["company_id"]
        company = get_company(company_id)
        invited_role = (invitation.get("role") or "user").lower()
        role = invited_role if invited_role in ("user", "technician", "company_admin") else "user"
        team = invitation.get("team")
        department = department or invitation.get("department")
    else:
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
        return api_error("Please select an existing organization or provide a valid organization invitation.", 400)

    existing_user = get_user_by_email(email)
    try:
        sec_cfg = get_feature_config("security_organization")
    except Exception:
        sec_cfg = {}

    if not invitation:
        domain = (company.get("domain") or "").lower().lstrip("@").strip()
        if sec_cfg.get("enforce_domain_signup", True) and domain and email_domain != domain:
            return api_error(f"Use your organization's @{domain} email address to join this workspace.", 400)

    try:
        ensure_within_plan(company["id"], "seats")
        if role == "user":
            ensure_within_plan(company["id"], "employees")
        elif role == "technician":
            ensure_within_plan(company["id"], "technicians")
    except ValueError as exc:
        return api_error(str(exc), 400)

    min_pw_len = max(6, int(sec_cfg.get("min_password_length") or 6))
    if len(password) < min_pw_len:
        return api_error(f"Password must be at least {min_pw_len} characters", 400)
    if existing_user:
        return api_error("Email already registered", 409)

    initial_status = "active" if invitation else "pending"
    user_id = create_user(
        name,
        email,
        generate_password_hash(password),
        role,
        team,
        company_id=company["id"],
        status=initial_status,
        department=department,
    )
    if invitation:
        mark_invitation_accepted(invitation["id"], user_id)
        return api_ok({
            "message": f"Account created for {company['name']} via invitation. Please sign in.",
            "pending_approval": False,
        }, 201)

    return api_ok({
        "message": f"Registration submitted for {company['name']}. Your Organization Admin must approve your account before you can sign in.",
        "pending_approval": True,
    }, 201)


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

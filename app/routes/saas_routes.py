import csv
import io
import os
import secrets
import hmac
from datetime import date
from decimal import Decimal, InvalidOperation
from flask import (
    Blueprint, Response, flash, redirect, render_template,
    request, send_from_directory, session, url_for,
)
from werkzeug.security import generate_password_hash
from app.models.user_model import get_user_by_email, get_user_by_id
from app.models.saas_model import (
    add_platform_ticket_comment, assign_user_role, create_billing_record,
    create_company, create_notification, delete_announcement,
    delete_billing_record, delete_company, delete_notification, delete_plan,
    delete_platform_user, delete_role, duplicate_role, ensure_saas_schema,
    get_billing_record, get_company, get_feature, get_platform_metrics,
    get_platform_ticket_detail, get_role, get_role_permissions,
    get_setting_json, list_announcements, list_audit_logs,
    list_billing_records, list_companies, list_features, list_global_activity,
    list_login_activity, list_notifications, list_org_feature_rows, list_plans,
    list_platform_tickets, list_platform_users, list_roles, list_subscriptions,
    list_impersonatable_users, get_impersonation_target, create_impersonation_session,
    finish_impersonation_session, list_impersonation_history,
    log_saas_event, platform_setting, renew_subscription, save_announcement,
    save_feature, save_plan, save_role, save_role_permissions,
    save_setting_json, set_org_feature, update_billing_status, update_company,
    update_platform_ticket, update_subscription, update_user_access,
)
from app.services.feature_service import (
    FEATURE_CATEGORIES, evaluate_feature_for_org, get_feature_config,
    save_feature_config,
)
from app.services.rbac_service import (
    GRANULAR_ACTIONS, PERMISSION_MODULES, PREDEFINED_DEFAULTS,
)
from app.services.saas_admin_service import (
    BACKUP_DIR, DEFAULT_EMAIL_CONFIG, DEFAULT_HELP_DOCS, DEFAULT_ORG_FEATURES,
    DEFAULT_ROLE_PERMISSIONS, DEFAULT_SECURITY_POLICY, create_backup_snapshot,
    delete_backup, export_dataset_rows, get_ai_monitoring_report,
    get_cross_org_analytics, get_revenue_analytics, get_system_health,
    list_backups,
)
from app.services.itsm_analytics_service import evaluate_sla_status

saas_bp = Blueprint("saas", __name__, url_prefix="/saas")


@saas_bp.before_request
def require_platform_admin():
    if session.get("role") != "super_admin" and not (
            request.endpoint == "saas.impersonation_exit" and session.get("impersonation_id")):
        return redirect(url_for("auth.login"))


def _audit(action, category="admin", target_type=None, target_id=None, details=None):
    try:
        uid = session.get("user_id")
        u = get_user_by_id(uid) if uid else None
        log_saas_event(
            actor_id=uid,
            actor_name=session.get("name") or (u.get("name") if u else "Super Admin"),
            actor_email=u.get("email") if u else None,
            action=action,
            category=category,
            target_type=target_type,
            target_id=target_id,
            details=details,
            ip_address=request.remote_addr,
        )
    except Exception:
        pass


def _general_settings_dict():
    return {
        "platform_name": platform_setting("platform_name") or "SmartDesk AI",
        "support_email": platform_setting("support_email") or "",
        "default_currency": "INR",
        "timezone": platform_setting("platform_timezone") or "UTC",
        "logo_url": platform_setting("platform_logo_url") or "",
        "maintenance_mode": (platform_setting("maintenance_mode") or "0") == "1",
    }


# ==================== 1. WORKSPACE ====================

@saas_bp.route("/dashboard")
def dashboard():
    ensure_saas_schema()
    metrics = get_platform_metrics()
    companies = list_companies()
    pending_requests = sum(1 for c in companies if c.get("status") == "pending")
    rev = get_revenue_analytics()
    cross = get_cross_org_analytics()
    activity = list_global_activity(limit=8)
    health = get_system_health()
    return render_template(
        "saas/dashboard.html",
        metrics=metrics,
        companies=companies,
        pending_requests=pending_requests,
        rev=rev,
        cross=cross,
        activity=activity,
        health=health,
    )


def _create_org_with_admin():
    name = request.form.get("name", "").strip()
    admin_name = request.form.get("admin_name", "").strip()
    email = request.form.get("admin_email", "").strip().lower()
    password = request.form.get("admin_password", "")
    plan_id = request.form.get("plan_id", type=int)
    if not all((name, admin_name, email, password, plan_id)) or len(password) < 8:
        flash("Enter organization and administrator details. Passwords need at least 8 characters.", "error")
        return False
    if get_user_by_email(email):
        flash("That administrator email already has an account.", "error")
        return False
    try:
        company_id = create_company(name, request.form.get("domain", "").strip(), plan_id)
        from app.models.user_model import create_user
        create_user(admin_name, email, generate_password_hash(password), "company_admin", company_id=company_id)
        _audit("Created organization", "organization", "company", company_id, f"Org: {name}, Admin: {email}")
        flash("Organization and Company Admin account created.", "success")
        return True
    except Exception as exc:
        flash(str(exc) if isinstance(exc, ValueError) else "Could not create the organization. Check the email and plan.", "error")
        return False


@saas_bp.route("/companies", methods=["GET", "POST"])
def companies():
    ensure_saas_schema()
    if request.method == "POST":
        _create_org_with_admin()
        return redirect(url_for("saas.companies"))
    return render_template("saas/companies.html", companies=list_companies(), plans=list_plans())


@saas_bp.route("/companies/new", methods=["GET", "POST"])
def company_new():
    ensure_saas_schema()
    if request.method == "POST":
        if _create_org_with_admin():
            return redirect(url_for("saas.companies"))
        return redirect(url_for("saas.company_new"))
    return render_template("saas/company_new.html", plans=list_plans(active_only=True))


@saas_bp.route("/companies/<int:company_id>/edit", methods=["GET", "POST"])
def company_edit(company_id):
    ensure_saas_schema()
    company = get_company(company_id)
    if not company:
        flash("Organization not found.", "error")
        return redirect(url_for("saas.companies"))
    if request.method == "POST":
        name = request.form.get("name", "").strip()
        domain = request.form.get("domain", "").strip()
        status = request.form.get("status", "active").strip().lower()
        plan_id = request.form.get("plan_id", type=int)
        if not name:
            flash("Organization name is required.", "error")
            return redirect(url_for("saas.company_edit", company_id=company_id))
        try:
            update_company(company_id, name, domain, status)
            if plan_id:
                sub_st = company.get("subscription_status") or "active"
                if sub_st not in ("trialing", "active", "past_due", "suspended", "canceled", "expired"):
                    sub_st = "active"
                update_subscription(company_id, plan_id, sub_st, company.get("subscription_ends"))
            _audit("Updated organization details", "organization", "company", company_id, f"Name: {name}, Status: {status}")
            flash("Organization updated.", "success")
            return redirect(url_for("saas.companies"))
        except ValueError as exc:
            flash(str(exc), "error")
            return redirect(url_for("saas.company_edit", company_id=company_id))
    return render_template("saas/company_edit.html", company=company, plans=list_plans())


@saas_bp.route("/companies/<int:company_id>/status", methods=["POST"])
def company_status(company_id):
    status = request.form.get("status")
    if status not in ("active", "suspended", "pending", "rejected"):
        flash("Choose a valid organization status.", "error")
    else:
        from app.models.user_model import get_connection
        connection = get_connection(); cursor = connection.cursor()
        cursor.execute("UPDATE companies SET status=%s WHERE id=%s", (status, company_id))
        connection.commit(); cursor.close(); connection.close()
        _audit(f"Changed organization status to {status}", "organization", "company", company_id)
        flash("Organization status updated.", "success")
    return redirect(url_for("saas.companies"))


@saas_bp.route("/companies/<int:company_id>/subscription", methods=["POST"])
def company_subscription(company_id):
    plan_id = request.form.get("plan_id", type=int)
    status = request.form.get("subscription_status")
    try:
        if not plan_id:
            raise ValueError("Choose a subscription plan.")
        company = get_company(company_id)
        if not status:
            existing_st = company.get("subscription_status") if company else "active"
            status = existing_st if existing_st in ("trialing", "active", "past_due", "suspended", "canceled", "expired") else "active"
        ends_on_raw = request.form.get("ends_on")
        if ends_on_raw:
            ends_on = date.fromisoformat(ends_on_raw)
        elif "ends_on" in request.form:
            ends_on = None
        else:
            ends_on = company.get("subscription_ends") if company else None
        update_subscription(company_id, plan_id, status, ends_on)
        _audit("Updated organization plan", "billing", "company", company_id, f"Plan #{plan_id}, Status: {status}")
        flash("Organization plan updated.", "success")
    except ValueError as exc:
        flash(str(exc), "error")
    return redirect(url_for("saas.companies"))


@saas_bp.route("/companies/<int:company_id>/delete", methods=["POST"])
def company_delete(company_id):
    try:
        delete_company(company_id)
        _audit("Deleted organization", "organization", "company", company_id)
        flash("Organization deleted.", "success")
    except ValueError as exc:
        flash(str(exc), "error")
    return redirect(url_for("saas.companies"))


@saas_bp.route("/users", methods=["GET"])
def users():
    ensure_saas_schema()
    return render_template("saas/users.html", users=list_platform_users(), companies=list_companies())


@saas_bp.route("/impersonation", methods=["GET"])
def impersonation():
    ensure_saas_schema()
    if request.args.get("expired"):
        flash("Your impersonation session expired and the Super Admin session was restored.", "info")
    elif request.args.get("terminated"):
        flash("The target account or organization is no longer eligible. Your Super Admin session was restored.", "info")
    companies = list_companies()
    company_id = request.args.get("company_id", type=int)
    search = (request.args.get("user_q") or "").strip()
    users = list_impersonatable_users(company_id, search) if company_id else []
    history = list_impersonation_history(
        search=(request.args.get("q") or "").strip(),
        company_id=request.args.get("history_company_id", type=int),
        role=(request.args.get("role") or "").strip() or None,
    )
    session.setdefault("saas_csrf_token", secrets.token_urlsafe(32))
    return render_template("saas/impersonation.html", companies=companies, users=users,
                           selected_company_id=company_id, user_search=search,
                           history=history, csrf_token=session["saas_csrf_token"],
                           history_company_id=request.args.get("history_company_id", type=int),
                           history_query=(request.args.get("q") or "").strip(),
                           history_role=(request.args.get("role") or "").strip())


@saas_bp.route("/impersonation/start", methods=["POST"])
def impersonation_start():
    expected = session.get("saas_csrf_token", "")
    provided = request.form.get("csrf_token", "")
    if not expected or not hmac.compare_digest(expected, provided):
        flash("Your security token expired. Please try again.", "error")
        return redirect(url_for("saas.impersonation"))
    if session.get("impersonation_id") or session.get("role") != "super_admin":
        flash("An authorized Super Admin session is required.", "error")
        return redirect(url_for("saas.impersonation"))
    company_id = request.form.get("company_id", type=int)
    user_id = request.form.get("user_id", type=int)
    reason = (request.form.get("reason") or "").strip()
    if not company_id or not user_id or len(reason) < 10 or len(reason) > 1000:
        flash("Select an organization and user, and provide a reason of 10–1000 characters.", "error")
        return redirect(url_for("saas.impersonation", company_id=company_id))
    target = get_impersonation_target(company_id, user_id)
    role = ((target or {}).get("role") or "").lower()
    if (not target or role not in ("admin", "company_admin", "technician", "user") or
            target.get("status") not in ("active", "enabled") or
            target.get("company_status") != "active" or
            target.get("subscription_status") in ("suspended", "canceled", "expired")):
        flash("That user is unavailable for impersonation.", "error")
        return redirect(url_for("saas.impersonation", company_id=company_id))
    policy = {**DEFAULT_SECURITY_POLICY, **get_setting_json("security_policy", {})}
    timeout = max(5, min(240, int(policy.get("impersonation_timeout_minutes") or 30)))
    try:
        admin = get_user_by_id(session.get("user_id"))
        sid, expires_at = create_impersonation_session(
            session.get("user_id"), session.get("name") or "Super Admin",
            admin.get("email") if admin else None, target, reason,
            (request.headers.get("X-Forwarded-For") or request.remote_addr or "")[:64], timeout)
    except Exception:
        flash("Unable to start the impersonation session. Please retry.", "error")
        return redirect(url_for("saas.impersonation", company_id=company_id))
    try:
        from app.models.saas_model import log_saas_event
        log_saas_event(session.get("user_id"), session.get("name") or "Super Admin",
                       admin.get("email") if admin else None, "Started user impersonation",
                       "security", "impersonation", sid,
                       details=f"Target {target['name']} ({target['email']}); {target['company_name']}; reason: {reason}",
                       ip_address=request.remote_addr)
    except Exception:
        pass
    original = {"user_id": session.get("user_id"), "name": session.get("name") or "Super Admin",
                "login_activity_id": session.get("login_activity_id")}
    session.clear()
    session.update({"user_id": target["id"], "name": target["name"],
                    "role": "company_admin" if role == "admin" else role,
                    "custom_role_key": target.get("custom_role_key"),
                    "company_id": target["company_id"], "login_activity_id": original.get("login_activity_id"),
                    "impersonation_id": sid, "impersonator_id": original["user_id"],
                    "impersonation_csrf_token": secrets.token_urlsafe(32),
                    "impersonator_name": original["name"], "impersonation_started_at": date.today().isoformat(),
                    "impersonation_expires_at": expires_at.isoformat() if hasattr(expires_at, "isoformat") else str(expires_at),
                    "impersonation_info": {"target_name": target["name"], "target_email": target["email"],
                                           "target_role": "Company Admin" if role in ("admin", "company_admin") else role.title(),
                                           "company_name": target["company_name"], "reason": reason}})
    flash("Impersonation started. Actions are being recorded.", "info")
    return redirect(url_for("root"))


@saas_bp.route("/impersonation/exit", methods=["POST"])
def impersonation_exit():
    expected = session.get("impersonation_csrf_token", "")
    provided = request.form.get("csrf_token", "")
    if not expected or not hmac.compare_digest(expected, provided):
        return "Invalid security token", 400
    _restore_impersonator("manual")
    flash("You have returned to your Super Admin session.", "success")
    return redirect(url_for("saas.impersonation"))


def _restore_impersonator(end_reason):
    sid = session.get("impersonation_id")
    original_id = session.get("impersonator_id")
    original_name = session.get("impersonator_name")
    login_activity_id = session.get("login_activity_id")
    try:
        if sid:
            finish_impersonation_session(sid, end_reason)
            from app.models.saas_model import log_saas_event
            log_saas_event(original_id, original_name, None,
                           f"Impersonation {end_reason}", "security", "impersonation", sid,
                           details=f"Session {sid} ended ({end_reason}).", ip_address=request.remote_addr)
    finally:
        session.clear()
        if original_id:
            session.update({"user_id": original_id, "name": original_name or "Super Admin",
                            "role": "super_admin", "login_activity_id": login_activity_id})
            session["saas_csrf_token"] = secrets.token_urlsafe(32)


@saas_bp.route("/users/<int:user_id>/access", methods=["POST"])
def user_access(user_id):
    status = (request.form.get("status") or "").strip().lower()
    try:
        if user_id == session.get("user_id"):
            raise ValueError("You cannot modify your own active Super Admin session.")
        update_user_access(user_id, status)
        _audit(f"Updated user status to {status}", "security", "user", user_id)
        flash(f"User account marked as {status}.", "success")
    except ValueError as exc:
        flash(str(exc), "error")
    return redirect(url_for("saas.users"))


@saas_bp.route("/users/<int:user_id>/delete", methods=["POST"])
def user_delete(user_id):
    try:
        if user_id == session.get("user_id"):
            raise ValueError("You cannot delete your own Super Admin account.")
        deleted_email = delete_platform_user(user_id)
        _audit("Deleted user account", "security", "user", user_id, deleted_email)
        flash("User account deleted.", "success")
    except ValueError as exc:
        flash(str(exc), "error")
    return redirect(url_for("saas.users"))


@saas_bp.route("/activity-logs")
def activity_logs():
    ensure_saas_schema()
    return render_template(
        "saas/activity_logs.html",
        events=list_global_activity(limit=200),
        login_logs=list_login_activity(limit=150),
    )


# ==================== 2. PLATFORM MANAGEMENT ====================

def _validate_and_build_config(section, form):
    if section == "ticket_management":
        min_desc = int(form.get("require_min_description_len", 15))
        if min_desc < 0 or min_desc > 500:
            raise ValueError("Minimum description length must be between 0 and 500.")
        status = form.get("default_ticket_status", "Open")
        priority = form.get("default_priority", "Medium")
        if status not in ("Open", "In Progress", "Pending"):
            raise ValueError("Invalid default ticket status.")
        if priority not in ("Low", "Medium", "High", "Critical"):
            raise ValueError("Invalid default priority.")
        return {
            "allow_user_ticket_delete": bool(form.get("allow_user_ticket_delete")),
            "require_min_description_len": min_desc,
            "default_ticket_status": status,
            "default_priority": priority,
            "allow_manual_priority": bool(form.get("allow_manual_priority")),
            "auto_generate_ticket_number": bool(form.get("auto_generate_ticket_number")),
        }
    if section == "ai_chatbot":
        conf = float(form.get("ai_confidence_threshold", 0.45))
        if conf < 0 or conf > 1:
            raise ValueError("AI confidence threshold must be between 0.0 and 1.0.")
        return {
            "enable_ai_category_prediction": bool(form.get("enable_ai_category_prediction")),
            "enable_ai_priority_prediction": bool(form.get("enable_ai_priority_prediction")),
            "ai_confidence_threshold": round(conf, 2),
            "chatbot_enabled": bool(form.get("chatbot_enabled")),
            "chatbot_greeting": (form.get("chatbot_greeting") or "").strip(),
            "chatbot_fallback_message": (form.get("chatbot_fallback_message") or "").strip(),
        }
    if section == "technician_team":
        cap = int(form.get("max_open_tickets_per_tech", 25))
        if cap < 1 or cap > 500:
            raise ValueError("Max open tickets per technician must be between 1 and 500.")
        return {
            "auto_assign_technician": bool(form.get("auto_assign_technician")),
            "max_open_tickets_per_tech": cap,
            "allow_tech_ticket_delete": bool(form.get("allow_tech_ticket_delete")),
            "default_teams": (form.get("default_teams") or "Hardware, Software, Networking").strip(),
        }
    if section == "sla_escalation":
        warn = int(form.get("warning_threshold_minutes", 60))
        fr = int(form.get("default_first_response_minutes", 30))
        res = int(form.get("default_resolution_hours", 24))
        if warn < 5 or fr < 1 or res < 1:
            raise ValueError("SLA numeric thresholds must be positive integers.")
        return {
            "enable_sla_tracking": bool(form.get("enable_sla_tracking")),
            "auto_escalate_breached": bool(form.get("auto_escalate_breached")),
            "warning_threshold_minutes": warn,
            "default_first_response_minutes": fr,
            "default_resolution_hours": res,
        }
    if section == "email_notifications":
        return {
            "notify_on_ticket_create": bool(form.get("notify_on_ticket_create")),
            "notify_on_status_change": bool(form.get("notify_on_status_change")),
            "notify_on_sla_breach": bool(form.get("notify_on_sla_breach")),
            "sender_name": (form.get("sender_name") or "SmartDesk AI Alerts").strip(),
            "reply_to_email": (form.get("reply_to_email") or "").strip(),
        }
    if section == "file_attachments":
        max_mb = int(form.get("max_file_size_mb", 10))
        max_files = int(form.get("max_files_per_ticket", 5))
        exts = ",".join(e.strip().lower().lstrip(".") for e in (form.get("allowed_extensions") or "").split(",") if e.strip())
        if max_mb < 1 or max_mb > 100:
            raise ValueError("Max file size must be between 1 and 100 MB.")
        if max_files < 1 or max_files > 20:
            raise ValueError("Max files per ticket must be between 1 and 20.")
        if not exts:
            raise ValueError("Specify at least one allowed file extension.")
        return {
            "attachments_enabled": bool(form.get("attachments_enabled")),
            "max_file_size_mb": max_mb,
            "max_files_per_ticket": max_files,
            "allowed_extensions": exts,
        }
    if section == "security_organization":
        min_pw = int(form.get("min_password_length", 6))
        sess_mins = int(form.get("session_timeout_minutes", 120))
        if min_pw < 6 or min_pw > 32:
            raise ValueError("Minimum password length must be between 6 and 32.")
        if sess_mins < 15 or sess_mins > 1440:
            raise ValueError("Session timeout must be between 15 and 1440 minutes.")
        return {
            "default_timezone": (form.get("default_timezone") or "Asia/Kolkata").strip(),
            "default_language": (form.get("default_language") or "en").strip(),
            "auto_approve_orgs": bool(form.get("auto_approve_orgs")),
            "enforce_domain_signup": bool(form.get("enforce_domain_signup")),
            "min_password_length": min_pw,
            "session_timeout_minutes": sess_mins,
        }
    raise ValueError("Unsupported configuration section.")


@saas_bp.route("/platform-config", methods=["GET", "POST"])
def platform_config():
    ensure_saas_schema()
    companies = list_companies()
    features = list_features()
    plans = list_plans()
    selected_cid = request.args.get("company_id", type=int) or (companies[0]["id"] if companies else None)
    active_tab = request.args.get("tab", "catalogue")

    if request.method == "POST":
        action = request.form.get("action", "org_features")
        try:
            if action == "create_feature":
                fkey = (request.form.get("feature_key") or "").strip().lower().replace(" ", "_")
                fname = (request.form.get("name") or "").strip()
                fcat = (request.form.get("category") or "Ticketing").strip()
                fdesc = (request.form.get("description") or "").strip()
                if not fkey or not fname:
                    raise ValueError("Feature key and display name are required.")
                if fcat not in FEATURE_CATEGORIES:
                    raise ValueError("Select a valid feature category.")
                allowed_plans = ",".join(request.form.getlist("allowed_plans"))
                rollout_mode = request.form.get("rollout_mode", "all")
                rollout_orgs = ",".join(request.form.getlist("rollout_orgs"))
                save_feature(
                    fkey, fname, fcat, fdesc,
                    is_enabled=bool(request.form.get("is_enabled")),
                    maintenance_mode=bool(request.form.get("maintenance_mode")),
                    maintenance_message=(request.form.get("maintenance_message") or "").strip(),
                    allowed_plans=allowed_plans,
                    rollout_mode=rollout_mode,
                    rollout_orgs=rollout_orgs,
                    create_if_missing=True,
                )
                _audit("Added/updated platform feature", "platform", "feature", fkey, f"{fname} ({fcat})")
                flash(f"Feature '{fname}' saved to catalogue.", "success")
                return redirect(url_for("saas.platform_config", company_id=selected_cid, tab="catalogue"))

            if action in ("org_features", "features"):
                cid = request.form.get("company_id", type=int) or selected_cid
                if not cid:
                    raise ValueError("Select an organization first.")
                legacy_flags = {}
                for f in features:
                    fkey = f["feature_key"]
                    enabled = bool(request.form.get(f"feat_{fkey}"))
                    set_org_feature(cid, fkey, enabled)
                    if fkey in DEFAULT_ORG_FEATURES:
                        legacy_flags[fkey] = enabled
                save_setting_json(f"org_features:{cid}", legacy_flags)
                _audit("Updated organization feature access", "platform", "company", cid, f"{len(features)} features evaluated")
                flash("Organization feature permissions updated.", "success")
                return redirect(url_for("saas.platform_config", company_id=cid, tab="org-access"))

            if action == "config_section":
                section = request.form.get("section", "")
                validated = _validate_and_build_config(section, request.form)
                save_feature_config(section, validated)
                _audit(f"Updated feature configuration: {section}", "config", "section", section)
                flash(f"Configuration saved for {section.replace('_', ' ').title()}.", "success")
                return redirect(url_for("saas.platform_config", company_id=selected_cid, tab="configuration", section=section))

            if action == "defaults":
                validated = _validate_and_build_config("security_organization", request.form)
                save_feature_config("security_organization", validated)
                _audit("Updated global platform configuration", "config")
                flash("Platform configuration saved.", "success")
                return redirect(url_for("saas.platform_config", company_id=selected_cid, tab="configuration"))
        except (ValueError, TypeError) as exc:
            flash(str(exc), "error")
            return redirect(url_for("saas.platform_config", company_id=selected_cid, tab=active_tab))

    selected_org = next((c for c in companies if c["id"] == selected_cid), companies[0] if companies else None)
    org_rows = list_org_feature_rows(company_id=selected_org["id"]) if selected_org else []
    org_override_map = {r["feature_key"]: r for r in org_rows}

    selected_org_matrix = {}
    for f in features:
        fkey = f["feature_key"]
        ov_row = org_override_map.get(fkey)
        ov_bool = bool(ov_row.get("is_enabled", 1)) if ov_row else None
        eval_res = evaluate_feature_for_org(f, selected_org, org_override=ov_bool)
        selected_org_matrix[fkey] = {
            "override_enabled": ov_bool if ov_bool is not None else True,
            "usage_count": ov_row.get("usage_count", 0) if ov_row else 0,
            "effective_allowed": eval_res["allowed"],
            "reason": eval_res["reason"],
            "code": eval_res["code"],
        }

    cfg = get_feature_config()
    summary = {
        "total": len(features),
        "enabled": sum(1 for f in features if f.get("is_enabled") and not f.get("maintenance_mode")),
        "maintenance": sum(1 for f in features if f.get("maintenance_mode")),
        "restricted": sum(1 for f in features if f.get("allowed_plans") or f.get("rollout_mode") == "selected"),
        "total_usage": sum(int(f.get("usage_count") or 0) for f in features),
    }

    return render_template(
        "saas/platform_config.html",
        companies=companies,
        features=features,
        categories=FEATURE_CATEGORIES,
        plans=plans,
        selected_org=selected_org,
        selected_org_matrix=selected_org_matrix,
        cfg=cfg,
        summary=summary,
        active_tab=active_tab,
        active_section=request.args.get("section", "ticket_management"),
    )


@saas_bp.route("/features/<feature_key>/toggle", methods=["POST"])
def feature_toggle(feature_key):
    ensure_saas_schema()
    feature = get_feature(feature_key)
    if not feature:
        flash("Feature not found.", "error")
        return redirect(url_for("saas.platform_config"))
    mode = request.form.get("mode", "global")
    is_enabled = bool(feature.get("is_enabled"))
    maint = bool(feature.get("maintenance_mode"))
    if mode == "global":
        is_enabled = not is_enabled
    elif mode == "maintenance":
        maint = not maint
    save_feature(
        feature_key,
        feature["name"],
        feature["category"],
        feature.get("description") or "",
        is_enabled=is_enabled,
        maintenance_mode=maint,
        maintenance_message=feature.get("maintenance_message") or "",
        allowed_plans=feature.get("allowed_plans") or "",
        rollout_mode=feature.get("rollout_mode") or "all",
        rollout_orgs=feature.get("rollout_orgs") or "",
    )
    _audit(f"Toggled feature {mode}: {feature_key}", "platform", "feature", feature_key,
           f"enabled={is_enabled}, maintenance={maint}")
    flash(f"Updated status for {feature['name']}.", "success")
    return redirect(url_for("saas.platform_config", tab="catalogue"))


@saas_bp.route("/features/<feature_key>", methods=["GET", "POST"])
def feature_detail(feature_key):
    ensure_saas_schema()
    feature = get_feature(feature_key)
    if not feature:
        flash("Feature not found in catalogue.", "error")
        return redirect(url_for("saas.platform_config"))

    companies = list_companies()
    plans = list_plans()
    if request.method == "POST":
        action = request.form.get("action", "update_feature")
        try:
            if action == "update_feature":
                name = (request.form.get("name") or "").strip()
                category = (request.form.get("category") or feature["category"]).strip()
                if not name:
                    raise ValueError("Feature name cannot be empty.")
                if category not in FEATURE_CATEGORIES:
                    raise ValueError("Choose a valid feature category.")
                allowed_plans = ",".join(request.form.getlist("allowed_plans"))
                rollout_mode = request.form.get("rollout_mode", "all")
                rollout_orgs = ",".join(request.form.getlist("rollout_orgs"))
                save_feature(
                    feature_key,
                    name,
                    category,
                    (request.form.get("description") or "").strip(),
                    is_enabled=bool(request.form.get("is_enabled")),
                    maintenance_mode=bool(request.form.get("maintenance_mode")),
                    maintenance_message=(request.form.get("maintenance_message") or "").strip(),
                    allowed_plans=allowed_plans,
                    rollout_mode=rollout_mode,
                    rollout_orgs=rollout_orgs,
                )
                _audit(f"Updated feature settings: {feature_key}", "platform", "feature", feature_key,
                       f"rollout={rollout_mode}, plans={allowed_plans or 'all'}")
                flash(f"Saved settings for {name}.", "success")
            elif action == "org_override":
                cid = request.form.get("company_id", type=int)
                if not cid:
                    raise ValueError("Invalid organization selected.")
                enabled = request.form.get("is_enabled") == "1"
                set_org_feature(cid, feature_key, enabled)
                if feature_key in DEFAULT_ORG_FEATURES:
                    legacy = get_setting_json(f"org_features:{cid}", {})
                    if not isinstance(legacy, dict):
                        legacy = {}
                    legacy[feature_key] = enabled
                    save_setting_json(f"org_features:{cid}", legacy)
                _audit(f"Toggled {feature_key} for org #{cid}", "platform", "company", cid, f"enabled={enabled}")
                flash("Organization access override updated.", "success")
        except ValueError as exc:
            flash(str(exc), "error")
        return redirect(url_for("saas.feature_detail", feature_key=feature_key))

    org_rows = {r["company_id"]: r for r in list_org_feature_rows(feature_key=feature_key)}
    org_statuses = []
    for c in companies:
        ov = org_rows.get(c["id"])
        ov_bool = bool(ov.get("is_enabled", 1)) if ov else None
        ev = evaluate_feature_for_org(feature, c, org_override=ov_bool)
        org_statuses.append({
            "company": c,
            "override_enabled": ov_bool if ov_bool is not None else True,
            "usage_count": ov.get("usage_count", 0) if ov else 0,
            "last_used_at": ov.get("last_used_at") if ov else None,
            "effective_allowed": ev["allowed"],
            "reason": ev["reason"],
            "code": ev["code"],
        })

    return render_template(
        "saas/feature_detail.html",
        feature=feature,
        categories=FEATURE_CATEGORIES,
        plans=plans,
        companies=companies,
        selected_plans=[p.strip().lower() for p in (feature.get("allowed_plans") or "").split(",") if p.strip()],
        selected_rollout_orgs=[o.strip() for o in (feature.get("rollout_orgs") or "").split(",") if o.strip()],
        org_statuses=org_statuses,
    )


def _extract_matrix_from_form(form):
    matrix = {}
    for m in PERMISSION_MODULES:
        mkey = m["key"]
        matrix[mkey] = {act: bool(form.get(f"perm_{mkey}_{act}")) for act in GRANULAR_ACTIONS}
    return matrix


@saas_bp.route("/roles", methods=["GET", "POST"])
def roles():
    ensure_saas_schema()
    companies = list_companies()
    all_roles = list_roles()
    users_list = list_platform_users()

    if request.method == "POST":
        action = request.form.get("action", "create_role")
        try:
            if action == "create_role":
                name = (request.form.get("name") or "").strip()
                role_key_raw = (request.form.get("role_key") or name).strip().lower()
                base_role = (request.form.get("base_role") or "user").strip().lower()
                company_id = request.form.get("company_id", type=int)
                desc = (request.form.get("description") or "").strip()
                if not name:
                    raise ValueError("Role name is required.")
                if base_role not in ("company_admin", "technician", "user"):
                    raise ValueError("Custom roles must inherit a valid portal baseline (Company Admin, Technician, or User).")
                if company_id:
                    slug = role_key_raw.replace(" ", "_")
                    full_key = f"org_{company_id}_{slug}" if not slug.startswith(f"org_{company_id}_") else slug
                else:
                    full_key = role_key_raw.replace(" ", "_")
                created_key = save_role(
                    full_key, name, desc, company_id, base_role,
                    is_active=bool(request.form.get("is_active", "1")),
                    created_by=session.get("name"),
                    create_only=True,
                )
                if request.form.get("use_matrix_form"):
                    matrix = _extract_matrix_from_form(request.form)
                else:
                    matrix = PREDEFINED_DEFAULTS.get(base_role, PREDEFINED_DEFAULTS["user"])
                save_role_permissions(created_key, matrix)
                _audit(f"Created custom role: {name}", "rbac", "role", created_key, f"base={base_role}, org={company_id or 'global'}")
                flash(f"Role '{name}' created with permission matrix.", "success")
                return redirect(url_for("saas.role_detail", role_key=created_key))

            if action == "assign_user_role":
                uid = request.form.get("user_id", type=int)
                target_rkey = (request.form.get("role_key") or "").strip()
                if not uid or not target_rkey:
                    raise ValueError("Select both a user account and a target role.")
                usr, assigned_role = assign_user_role(uid, target_rkey, acting_company_id=None, allow_super_admin=False)
                _audit(
                    f"Reassigned user role to {assigned_role['name']}",
                    "rbac", "user", uid, f"role={target_rkey}",
                )
                flash(f"Updated user role to {assigned_role['name']}.", "success")
                return redirect(url_for("saas.roles"))
        except ValueError as exc:
            flash(str(exc), "error")
            return redirect(url_for("saas.roles"))

    role_counts = {}
    for u in users_list:
        ekey = u.get("effective_role_key") or ("company_admin" if u.get("role") == "admin" else u.get("role"))
        role_counts[ekey] = role_counts.get(ekey, 0) + 1

    # Compute permission counts per role for summary table & preview
    role_perm_stats = {}
    for r in all_roles:
        rk = r["role_key"]
        rm = get_role_permissions(rk)
        granted = sum(1 for mods in rm.values() for v in mods.values() if v)
        mods_enabled = sum(1 for mods in rm.values() if any(mods.values()))
        role_perm_stats[rk] = {"granted": granted, "modules": mods_enabled, "matrix": rm}

    rbac_logs = list_audit_logs(category="rbac", limit=40)
    summary = {
        "total": len(all_roles),
        "system": sum(1 for r in all_roles if r.get("is_system")),
        "custom": sum(1 for r in all_roles if not r.get("is_system")),
        "org_scoped": sum(1 for r in all_roles if r.get("company_id") is not None),
        "assigned_users": len(users_list),
    }

    return render_template(
        "saas/roles.html",
        roles=all_roles,
        companies=companies,
        users=users_list,
        role_counts=role_counts,
        role_perm_stats=role_perm_stats,
        modules=PERMISSION_MODULES,
        actions=GRANULAR_ACTIONS,
        rbac_logs=rbac_logs,
        summary=summary,
    )


@saas_bp.route("/roles/<role_key>", methods=["GET", "POST"])
def role_detail(role_key):
    ensure_saas_schema()
    role = get_role(role_key)
    if not role:
        flash("Role not found.", "error")
        return redirect(url_for("saas.roles"))

    if request.method == "POST":
        action = request.form.get("action", "save_matrix")
        try:
            if action == "save_matrix":
                name = (request.form.get("name") or role["name"]).strip()
                desc = (request.form.get("description") or "").strip()
                is_active = True if role_key == "super_admin" else bool(request.form.get("is_active"))
                if not name:
                    raise ValueError("Role name cannot be empty.")
                save_role(
                    role_key, name, desc, role.get("company_id"), role["base_role"],
                    is_active=is_active, create_only=False,
                )
                matrix = _extract_matrix_from_form(request.form)
                save_role_permissions(role_key, matrix)
                _audit(f"Updated RBAC matrix for role {role_key}", "rbac", "role", role_key, f"active={is_active}")
                flash(f"Saved permissions and metadata for {name}.", "success")
        except ValueError as exc:
            flash(str(exc), "error")
        return redirect(url_for("saas.role_detail", role_key=role_key))

    matrix = get_role_permissions(role_key)
    users_list = [
        u for u in list_platform_users()
        if (u.get("effective_role_key") or u.get("role")) == role_key
    ]
    role_logs = [l for l in list_audit_logs(category="rbac", limit=60) if l.get("target_id") == role_key]
    granted_total = sum(1 for m in matrix.values() for v in m.values() if v)
    return render_template(
        "saas/role_detail.html",
        role=role,
        matrix=matrix,
        modules=PERMISSION_MODULES,
        actions=GRANULAR_ACTIONS,
        assigned_users=users_list,
        role_logs=role_logs,
        granted_total=granted_total,
    )


@saas_bp.route("/roles/<role_key>/duplicate", methods=["POST"])
def role_duplicate(role_key):
    ensure_saas_schema()
    try:
        src = get_role(role_key)
        if not src:
            raise ValueError("Source role not found.")
        new_name = (request.form.get("new_name") or f"{src['name']} Copy").strip()
        company_id = request.form.get("company_id", type=int)
        new_key = duplicate_role(role_key, new_name, company_id=company_id, created_by=session.get("name"))
        _audit(f"Duplicated role {role_key} -> {new_key}", "rbac", "role", new_key, new_name)
        flash(f"Duplicated role into '{new_name}'.", "success")
        return redirect(url_for("saas.role_detail", role_key=new_key))
    except ValueError as exc:
        flash(str(exc), "error")
        return redirect(url_for("saas.roles"))


@saas_bp.route("/roles/<role_key>/delete", methods=["POST"])
def role_delete(role_key):
    ensure_saas_schema()
    try:
        delete_role(role_key, acting_company_id=None)
        _audit(f"Deleted custom role {role_key}", "rbac", "role", role_key)
        flash("Custom role deleted and assigned users reverted safely.", "success")
    except ValueError as exc:
        flash(str(exc), "error")
    return redirect(url_for("saas.roles"))


@saas_bp.route("/announcements", methods=["GET", "POST"])
def announcements():
    ensure_saas_schema()
    if request.method == "POST":
        title = request.form.get("title", "").strip()
        message = request.form.get("message", "").strip()
        audience = request.form.get("audience", "all")
        severity = request.form.get("severity", "info")
        is_published = 1 if request.form.get("is_published") else 0
        ann_id = request.form.get("ann_id", type=int)
        if not title or not message:
            flash("Title and message are required.", "error")
        else:
            save_announcement(title, message, audience, severity, is_published, session.get("name"), ann_id=ann_id)
            _audit("Saved platform announcement", "announcement", "announcement", ann_id, title)
            flash("Announcement saved.", "success")
        return redirect(url_for("saas.announcements"))
    return render_template("saas/announcements.html", announcements=list_announcements())


@saas_bp.route("/announcements/<int:ann_id>/delete", methods=["POST"])
def announcement_delete(ann_id):
    delete_announcement(ann_id)
    _audit("Deleted announcement", "announcement", "announcement", ann_id)
    flash("Announcement deleted.", "success")
    return redirect(url_for("saas.announcements"))


# ==================== 3. REVENUE & BILLING ====================

@saas_bp.route("/plans", methods=["GET", "POST"])
def plans():
    ensure_saas_schema()
    if request.method == "POST":
        try:
            data = {
                "name": request.form["name"].strip(),
                "code": request.form["code"].strip().lower(),
                "price": Decimal(request.form.get("price", "0")),
                "billing_interval": request.form.get("billing_interval", "monthly"),
                "seat_limit": int(request.form.get("seat_limit", 10)),
                "ticket_limit": int(request.form.get("ticket_limit", 1000)),
                "features": request.form.get("features", "").strip(),
                "is_active": 1 if request.form.get("is_active") else 0,
            }
            if data["price"] < 0 or data["seat_limit"] < 1 or data["ticket_limit"] < 1:
                raise ValueError("Price and limits must be non-negative and greater than zero.")
            pid = request.form.get("plan_id", type=int)
            save_plan(data, pid)
            _audit("Saved subscription plan", "billing", "plan", pid, f"{data['name']} (₹{data['price']})")
            flash("Plan saved.", "success")
        except (KeyError, ValueError, InvalidOperation):
            flash("Enter a valid plan name, code, price, and limits.", "error")
        return redirect(url_for("saas.plans"))
    return render_template("saas/plans.html", plans=list_plans())


@saas_bp.route("/plans/<int:plan_id>/delete", methods=["POST"])
def plan_delete(plan_id):
    try:
        delete_plan(plan_id)
        _audit("Deleted plan", "billing", "plan", plan_id)
        flash("Plan deleted.", "success")
    except ValueError as exc:
        flash(str(exc), "error")
    return redirect(url_for("saas.plans"))


@saas_bp.route("/subscriptions")
def subscriptions():
    ensure_saas_schema()
    return render_template("saas/subscriptions.html", subscriptions=list_subscriptions(), plans=list_plans(), companies=list_companies())


@saas_bp.route("/subscriptions/<int:company_id>/action", methods=["POST"])
def subscription_action(company_id):
    action = request.form.get("action", "")
    plan_id = request.form.get("plan_id", type=int)
    try:
        if action == "renew_30":
            new_end = renew_subscription(company_id, 30)
            _audit("Renewed subscription (+30 days)", "billing", "company", company_id, f"Ends {new_end}")
            flash(f"Subscription renewed until {new_end}.", "success")
        elif action == "renew_365":
            new_end = renew_subscription(company_id, 365)
            _audit("Renewed subscription (+1 year)", "billing", "company", company_id, f"Ends {new_end}")
            flash(f"Subscription renewed until {new_end}.", "success")
        elif action in ("activate", "suspend", "cancel"):
            status_map = {"activate": "active", "suspend": "suspended", "cancel": "canceled"}
            if not plan_id:
                raise ValueError("Plan ID required.")
            update_subscription(company_id, plan_id, status_map[action])
            _audit(f"Subscription {action}", "billing", "company", company_id)
            flash(f"Subscription updated to {status_map[action]}.", "success")
        elif action == "change_plan":
            status = request.form.get("status", "active")
            ends_on = request.form.get("ends_on") or None
            if ends_on:
                ends_on = date.fromisoformat(ends_on)
            update_subscription(company_id, plan_id, status, ends_on)
            _audit("Changed subscription plan", "billing", "company", company_id, f"Plan #{plan_id}")
            flash("Subscription plan updated.", "success")
    except ValueError as exc:
        flash(str(exc), "error")
    return redirect(url_for("saas.subscriptions"))


@saas_bp.route("/billing", methods=["GET", "POST"])
def billing():
    ensure_saas_schema()
    if request.method == "POST":
        company_id = request.form.get("company_id", type=int)
        try:
            amount = Decimal(request.form.get("amount", "0"))
            status = request.form.get("status", "pending")
            due_on = request.form.get("due_on") or None
            if amount < 0 or status not in ("pending", "paid", "overdue", "void", "failed"):
                raise ValueError
            if due_on:
                date.fromisoformat(due_on)
            create_billing_record(company_id, amount, "INR",
                                  status, request.form.get("description", "").strip(), due_on)
            _audit("Created billing record", "billing", "company", company_id, f"Amount {amount} ({status})")
            flash("Billing record added.", "success")
        except (ValueError, InvalidOperation, TypeError):
            flash("Enter valid billing details.", "error")
        return redirect(url_for("saas.billing"))
    return render_template("saas/billing.html", records=list_billing_records(), companies=list_companies())


@saas_bp.route("/billing/<int:record_id>/status", methods=["POST"])
def billing_status(record_id):
    status = request.form.get("status")
    try:
        update_billing_status(record_id, status)
        _audit(f"Updated invoice #{record_id} to {status}", "billing", "invoice", record_id)
        flash("Payment status updated.", "success")
    except ValueError as exc:
        flash(str(exc), "error")
    return redirect(request.referrer or url_for("saas.billing"))


@saas_bp.route("/billing/<int:record_id>/delete", methods=["POST"])
def billing_delete(record_id):
    delete_billing_record(record_id)
    _audit(f"Deleted invoice #{record_id}", "billing", "invoice", record_id)
    flash("Billing record removed.", "success")
    return redirect(request.referrer or url_for("saas.billing"))


@saas_bp.route("/invoices")
def invoices():
    ensure_saas_schema()
    return render_template("saas/invoices.html", records=list_billing_records(), companies=list_companies())


@saas_bp.route("/invoices/<int:record_id>")
def invoice_detail(record_id):
    ensure_saas_schema()
    record = get_billing_record(record_id)
    if not record:
        flash("Invoice not found.", "error")
        return redirect(url_for("saas.invoices"))
    return render_template("saas/invoice_detail.html", record=record, settings=_general_settings_dict())


@saas_bp.route("/invoices/<int:record_id>/download")
def invoice_download(record_id):
    from html import escape
    from app.services.billing_service import get_tax_config
    ensure_saas_schema()
    record = get_billing_record(record_id)
    if not record:
        return "Invoice not found", 404
    cfg = _general_settings_dict()
    tax_cfg = get_tax_config()
    total_amt = float(record.get("amount") or 0)
    gst_rate = float(record.get("gst_rate") or 0)
    gst_amt = float(record.get("gst_amount_inr") or 0)
    subtotal_amt = float(record.get("subtotal_inr") or (total_amt - gst_amt))
    tax_rows = ""
    if gst_amt > 0:
        if tax_cfg.get("tax_mode") == "igst":
            tax_rows = f"<p><strong>IGST ({gst_rate:.1f}%):</strong> INR {gst_amt:,.2f}</p>"
        else:
            half_rate = gst_rate / 2.0
            half_amt = gst_amt / 2.0
            tax_rows = (
                f"<p><strong>CGST ({half_rate:.1f}%):</strong> INR {half_amt:,.2f} &bull; "
                f"<strong>SGST ({half_rate:.1f}%):</strong> INR {half_amt:,.2f}</p>"
            )
    html = f"""<!doctype html>
<html lang="en"><head><meta charset="utf-8"><title>Invoice INV-{int(record['id'])}</title>
<style>body{{font-family:Inter,Arial,sans-serif;max-width:720px;margin:40px auto;color:#0f172a;line-height:1.6}}
.box{{border:1px solid #e2e8f0;border-radius:10px;padding:28px}}h1{{margin:0 0 8px}}small{{color:#64748b}}</style>
</head><body><div class="box">
<h1>{escape(str(cfg.get('platform_name', 'SmartDesk AI')))} — Invoice INV-{int(record['id'])}</h1>
<small>{escape(str(tax_cfg.get('legal_name') or cfg.get('platform_name', 'SmartDesk AI')))} {f"· GSTIN: {escape(str(tax_cfg.get('gstin')))}" if tax_cfg.get('gstin') else ''} · SAC {escape(str(tax_cfg.get('sac_code', '998314')))}</small><br>
<small>{escape(str(cfg.get('support_email', '')))}</small><hr>
<p><strong>Organization:</strong> {escape(str(record.get('company_name', '')))}</p>
<p><strong>Description:</strong> {escape(str(record.get('description') or 'Platform Subscription'))}</p>
<p><strong>Status:</strong> {escape(str(record.get('status', 'pending')).upper())}</p>
<p><strong>Issued On:</strong> {escape(str(record.get('issued_on', '')))}</p>
<p><strong>Due On:</strong> {escape(str(record.get('due_on') or 'Upon Receipt'))}</p>
<hr>
<p><strong>Taxable Subtotal:</strong> INR {subtotal_amt:,.2f}</p>
{tax_rows}
<h2>Total: INR {total_amt:,.2f}</h2>
</div></body></html>"""
    return Response(
        html,
        headers={"Content-Disposition": f"attachment; filename=INV-{record['id']}.html"},
        mimetype="text/html",
    )


@saas_bp.route("/invoices/<int:record_id>/pdf")
def invoice_pdf_download(record_id):
    from app.services.invoice_service import render_invoice_pdf
    ensure_saas_schema()
    try:
        pdf_bytes, filename = render_invoice_pdf(record_id)
        return Response(
            pdf_bytes,
            headers={"Content-Disposition": f"attachment; filename={filename}"},
            mimetype="application/pdf",
        )
    except ValueError:
        return "Invoice not found", 404


@saas_bp.route("/revenue-reports")
def revenue_reports():
    ensure_saas_schema()
    return render_template("saas/revenue_reports.html", rev=get_revenue_analytics(), records=list_billing_records())


# ==================== 4. SUPPORT & OPERATIONS ====================

@saas_bp.route("/tickets")
def tickets():
    ensure_saas_schema()
    all_tickets = list_platform_tickets()
    for t in all_tickets:
        t["sla_info"] = evaluate_sla_status(t)
    return render_template("saas/tickets.html", tickets=all_tickets, companies=list_companies())


@saas_bp.route("/tickets/<int:ticket_id>", methods=["GET", "POST"])
def ticket_detail(ticket_id):
    ensure_saas_schema()
    if request.method == "POST":
        action = request.form.get("action", "update")
        if action == "comment":
            msg = request.form.get("message", "").strip()
            note_type = request.form.get("type", "public")
            if msg:
                add_platform_ticket_comment(ticket_id, session.get("name") or "Super Admin", msg, note_type)
                _audit("Posted ticket reply", "support", "ticket", ticket_id)
                flash("Reply posted.", "success")
        else:
            status = request.form.get("status", "Open")
            priority = request.form.get("priority", "Medium")
            tech = request.form.get("assigned_to", type=int)
            update_platform_ticket(ticket_id, status, priority, tech)
            _audit("Updated support ticket", "support", "ticket", ticket_id, f"Status={status}, Priority={priority}")
            flash("Ticket updated.", "success")
        return redirect(url_for("saas.ticket_detail", ticket_id=ticket_id))

    ticket, comments = get_platform_ticket_detail(ticket_id)
    if not ticket:
        flash("Ticket not found.", "error")
        return redirect(url_for("saas.tickets"))
    technicians = [u for u in list_platform_users() if u.get("role") == "technician"]
    sla_info = evaluate_sla_status(ticket)
    return render_template("saas/ticket_detail.html", ticket=ticket, comments=comments, technicians=technicians, sla_info=sla_info)


@saas_bp.route("/system-health")
def system_health():
    ensure_saas_schema()
    return render_template("saas/system_health.html", health=get_system_health())


@saas_bp.route("/ai-monitoring")
def ai_monitoring():
    ensure_saas_schema()
    return render_template("saas/ai_monitoring.html", report=get_ai_monitoring_report())


@saas_bp.route("/audit-logs")
def audit_logs():
    ensure_saas_schema()
    cat = request.args.get("category", "").strip() or None
    return render_template("saas/audit_logs.html", logs=list_audit_logs(category=cat, limit=300), selected_category=cat or "")


@saas_bp.route("/notifications", methods=["GET", "POST"])
def notifications():
    ensure_saas_schema()
    if request.method == "POST":
        title = request.form.get("title", "").strip()
        message = request.form.get("message", "").strip()
        category = request.form.get("category", "update")
        company_id = request.form.get("company_id", type=int)
        if not title or not message:
            flash("Title and message are required.", "error")
        else:
            create_notification(company_id, title, message, category, session.get("name"))
            _audit("Sent platform notification", "notification", "company", company_id or "all", title)
            flash("Notification sent.", "success")
        return redirect(url_for("saas.notifications"))
    return render_template("saas/notifications.html", notifications=list_notifications(), companies=list_companies())


@saas_bp.route("/notifications/<int:notif_id>/delete", methods=["POST"])
def notification_delete(notif_id):
    delete_notification(notif_id)
    _audit("Deleted notification", "notification", "notification", notif_id)
    flash("Notification deleted.", "success")
    return redirect(url_for("saas.notifications"))


# ==================== 5. ANALYTICS & REPORTS ====================

@saas_bp.route("/analytics")
def analytics():
    ensure_saas_schema()
    return render_template("saas/analytics.html", cross=get_cross_org_analytics(), rev=get_revenue_analytics())


@saas_bp.route("/org-reports")
def org_reports():
    ensure_saas_schema()
    return render_template("saas/org_reports.html", cross=get_cross_org_analytics())


@saas_bp.route("/user-reports")
def user_reports():
    ensure_saas_schema()
    return render_template("saas/user_reports.html", cross=get_cross_org_analytics(), users=list_platform_users())


@saas_bp.route("/ticket-reports")
def ticket_reports():
    ensure_saas_schema()
    return render_template("saas/ticket_reports.html", cross=get_cross_org_analytics())


@saas_bp.route("/ai-reports")
def ai_reports():
    ensure_saas_schema()
    return render_template("saas/ai_reports.html", report=get_ai_monitoring_report())


# ==================== 6. ADMINISTRATION ====================

@saas_bp.route("/settings", methods=["GET", "POST"])
def settings():
    ensure_saas_schema()
    if request.method == "POST":
        for key in ("platform_name", "support_email"):
            platform_setting(key, request.form.get(key, "").strip())
        platform_setting("default_currency", "INR")
        platform_setting("platform_timezone", request.form.get("timezone", "UTC").strip())
        platform_setting("platform_logo_url", request.form.get("logo_url", "").strip())
        platform_setting("maintenance_mode", "1" if request.form.get("maintenance_mode") else "0")
        _audit("Updated general platform settings", "config")
        flash("Platform settings saved.", "success")
        return redirect(url_for("saas.settings"))
    return render_template("saas/settings.html", settings=_general_settings_dict())


@saas_bp.route("/email-settings", methods=["GET", "POST"])
def email_settings():
    ensure_saas_schema()
    if request.method == "POST":
        cfg = {k: request.form.get(k, "").strip() for k in DEFAULT_EMAIL_CONFIG}
        save_setting_json("email_configuration", cfg)
        _audit("Updated email templates and configuration", "config")
        flash("Email configuration saved.", "success")
        return redirect(url_for("saas.email_settings"))
    cfg = {**DEFAULT_EMAIL_CONFIG, **get_setting_json("email_configuration", {})}
    return render_template("saas/email_settings.html", email_cfg=cfg)


@saas_bp.route("/security-settings", methods=["GET", "POST"])
def security_settings():
    ensure_saas_schema()
    if request.method == "POST":
        policy = {
            "min_password_length": max(6, min(32, request.form.get("min_password_length", type=int) or 8)),
            "require_number": bool(request.form.get("require_number")),
            "require_special": bool(request.form.get("require_special")),
            "session_timeout_minutes": max(15, request.form.get("session_timeout_minutes", type=int) or 120),
            "impersonation_timeout_minutes": max(5, min(240, request.form.get("impersonation_timeout_minutes", type=int) or 30)),
            "max_login_attempts": max(3, request.form.get("max_login_attempts", type=int) or 5),
            "enforce_domain_signup": bool(request.form.get("enforce_domain_signup")),
            "maintenance_mode": bool(request.form.get("maintenance_mode")),
        }
        save_setting_json("security_policy", policy)
        platform_setting("maintenance_mode", "1" if policy["maintenance_mode"] else "0")
        _audit("Updated security policy", "security", details=str(policy))
        flash("Security settings saved.", "success")
        return redirect(url_for("saas.security_settings"))
    policy = {**DEFAULT_SECURITY_POLICY, **get_setting_json("security_policy", {})}
    return render_template("saas/security_settings.html", policy=policy)


@saas_bp.route("/backups", methods=["GET", "POST"])
def backups():
    ensure_saas_schema()
    if request.method == "POST":
        filename = create_backup_snapshot(session.get("name") or "Super Admin")
        _audit("Created database backup snapshot", "backup", "file", filename)
        flash(f"Backup snapshot {filename} created.", "success")
        return redirect(url_for("saas.backups"))
    retention_days = platform_setting("backup_retention_days") or "30"
    return render_template("saas/backups.html", backups=list_backups(), retention_days=retention_days)


@saas_bp.route("/backups/retention", methods=["POST"])
def backup_retention():
    days = max(1, request.form.get("retention_days", type=int) or 30)
    platform_setting("backup_retention_days", str(days))
    _audit("Updated backup retention policy", "backup", details=f"{days} days")
    flash("Retention policy saved.", "success")
    return redirect(url_for("saas.backups"))


@saas_bp.route("/backups/download/<filename>")
def download_backup(filename):
    safe = os.path.basename(filename)
    _audit("Downloaded backup snapshot", "backup", "file", safe)
    return send_from_directory(BACKUP_DIR, safe, as_attachment=True)


@saas_bp.route("/backups/delete/<filename>", methods=["POST"])
def remove_backup(filename):
    if delete_backup(filename):
        _audit("Deleted backup snapshot", "backup", "file", os.path.basename(filename))
        flash("Backup deleted.", "success")
    else:
        flash("Backup file not found.", "error")
    return redirect(url_for("saas.backups"))


@saas_bp.route("/export/<dataset>")
def export_csv(dataset):
    ensure_saas_schema()
    try:
        headers, rows = export_dataset_rows(dataset)
    except ValueError:
        flash("Invalid export dataset.", "error")
        return redirect(url_for("saas.backups"))

    output = io.StringIO()
    writer = csv.writer(output)
    writer.writerow(headers)
    for row in rows:
        writer.writerow([row.get(h, "") for h in headers])

    _audit(f"Exported CSV dataset: {dataset}", "backup", "dataset", dataset)
    return Response(
        output.getvalue(),
        mimetype="text/csv",
        headers={"Content-Disposition": f"attachment; filename=smartdesk_{dataset}.csv"},
    )


@saas_bp.route("/export/revenue/<fmt>")
def export_revenue_report(fmt):
    from app.services.revenue_service import (
        compute_revenue_reports,
        export_revenue_csv,
        export_revenue_excel,
        export_revenue_pdf,
    )
    ensure_saas_schema()
    fmt = (fmt or "csv").lower()
    if fmt not in ("csv", "excel", "xlsx", "pdf"):
        return "Unsupported export format", 400
    try:
        report = compute_revenue_reports(
            granularity=request.args.get("granularity") or "monthly",
            date_from=request.args.get("date_from") or None,
            date_to=request.args.get("date_to") or None,
            plan_id=request.args.get("plan_id") or None,
            company_id=request.args.get("company_id") or None,
        )
    except ValueError as exc:
        return str(exc), 400

    _audit(f"Exported Revenue Report ({fmt.upper()})", "billing", "report", fmt)
    if fmt == "pdf":
        return Response(
            export_revenue_pdf(report),
            mimetype="application/pdf",
            headers={"Content-Disposition": "attachment; filename=smartdesk_revenue_report.pdf"},
        )
    if fmt in ("excel", "xlsx"):
        return Response(
            export_revenue_excel(report),
            mimetype="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
            headers={"Content-Disposition": "attachment; filename=smartdesk_revenue_report.xlsx"},
        )
    return Response(
        export_revenue_csv(report),
        mimetype="text/csv",
        headers={"Content-Disposition": "attachment; filename=smartdesk_revenue_report.csv"},
    )


@saas_bp.route("/help-support", methods=["GET", "POST"])
def help_support():
    ensure_saas_schema()
    help_cfg = {**DEFAULT_HELP_DOCS, **get_setting_json("help_support_docs", {})}
    if request.method == "POST":
        action = request.form.get("action", "contact")
        if action == "add_faq":
            q = request.form.get("question", "").strip()
            a = request.form.get("answer", "").strip()
            if q and a:
                faqs = list(help_cfg.get("faqs", []))
                faqs.append({"q": q, "a": a})
                help_cfg["faqs"] = faqs
                save_setting_json("help_support_docs", help_cfg)
                _audit("Added Help FAQ entry", "config", details=q)
                flash("FAQ added.", "success")
        elif action == "delete_faq":
            idx = request.form.get("faq_index", type=int)
            faqs = list(help_cfg.get("faqs", []))
            if idx is not None and 0 <= idx < len(faqs):
                faqs.pop(idx)
                help_cfg["faqs"] = faqs
                save_setting_json("help_support_docs", help_cfg)
                flash("FAQ removed.", "success")
        else:
            help_cfg["support_phone"] = request.form.get("support_phone", "").strip()
            help_cfg["support_hours"] = request.form.get("support_hours", "").strip()
            help_cfg["docs_url"] = request.form.get("docs_url", "").strip()
            save_setting_json("help_support_docs", help_cfg)
            _audit("Updated Help & Support configuration", "config")
            flash("Help & Support settings saved.", "success")
        return redirect(url_for("saas.help_support"))
    return render_template("saas/help_support.html", help_cfg=help_cfg)

"""REST API endpoints for the SaaS Super Admin console and User Impersonation."""
import hmac
import os
import secrets
from datetime import date
from decimal import Decimal, InvalidOperation
from flask import request, session
from werkzeug.security import generate_password_hash

from app.models.saas_model import (
    add_platform_ticket_comment,
    assign_user_role,
    create_billing_record,
    create_company,
    create_impersonation_session,
    create_notification,
    delete_announcement,
    delete_billing_record,
    delete_company,
    delete_discount,
    delete_notification,
    delete_plan,
    delete_platform_user,
    delete_role,
    duplicate_role,
    ensure_saas_schema,
    finish_impersonation_session,
    get_announcement,
    get_billing_record,
    get_company,
    get_feature,
    get_impersonation_target,
    get_plan,
    get_platform_metrics,
    get_platform_ticket_detail,
    get_role,
    get_role_permissions,
    get_setting_json,
    list_announcements,
    list_audit_logs,
    list_billing_records,
    list_companies,
    list_discounts,
    list_features,
    list_global_activity,
    list_impersonatable_users,
    list_impersonation_history,
    list_login_activity,
    list_notifications,
    list_org_feature_rows,
    list_plan_history,
    list_plans,
    list_platform_tickets,
    list_platform_users,
    list_roles,
    list_subscriptions,
    log_saas_event,
    platform_setting,
    record_plan_history,
    renew_subscription,
    save_announcement,
    save_discount,
    save_feature,
    save_plan,
    save_role,
    save_role_permissions,
    save_setting_json,
    set_announcement_published,
    set_org_feature,
    set_plan_active,
    update_billing_status,
    update_company,
    update_platform_ticket,
    update_subscription,
    update_user_access,
)
from app.models.user_model import create_user, get_connection, get_user_by_email, get_user_by_id
from app.services.feature_service import FEATURE_CATEGORIES, evaluate_feature_for_org, get_feature_config, save_feature_config
from app.services.itsm_analytics_service import evaluate_sla_status
from app.services.rbac_service import GRANULAR_ACTIONS, PERMISSION_MODULES, PREDEFINED_DEFAULTS
from app.services.saas_admin_service import (
    DEFAULT_EMAIL_CONFIG,
    DEFAULT_HELP_DOCS,
    DEFAULT_ORG_FEATURES,
    DEFAULT_SECURITY_POLICY,
    create_backup_snapshot,
    delete_backup,
    get_ai_monitoring_report,
    get_cross_org_analytics,
    get_revenue_analytics,
    get_system_health,
    list_backups,
)

from .auth_api import _build_session_context
from .common import api_bp, api_error, api_ok, audit_saas, require_role


def _general_settings_dict():
    return {
        "platform_name": platform_setting("platform_name") or "SmartDesk AI",
        "support_email": platform_setting("support_email") or "",
        "default_currency": "INR",
        "timezone": platform_setting("platform_timezone") or "UTC",
        "logo_url": platform_setting("platform_logo_url") or "",
        "maintenance_mode": (platform_setting("maintenance_mode") or "0") == "1",
    }


def _validate_and_build_config(section, data):
    if section == "ticket_management":
        min_desc = int(data.get("require_min_description_len", 15))
        if min_desc < 0 or min_desc > 500:
            raise ValueError("Minimum description length must be between 0 and 500.")
        status = data.get("default_ticket_status", "Open")
        priority = data.get("default_priority", "Medium")
        if status not in ("Open", "In Progress", "Pending"):
            raise ValueError("Invalid default ticket status.")
        if priority not in ("Low", "Medium", "High", "Critical"):
            raise ValueError("Invalid default priority.")
        return {
            "allow_user_ticket_delete": bool(data.get("allow_user_ticket_delete")),
            "require_min_description_len": min_desc,
            "default_ticket_status": status,
            "default_priority": priority,
            "allow_manual_priority": bool(data.get("allow_manual_priority")),
            "auto_generate_ticket_number": bool(data.get("auto_generate_ticket_number")),
        }
    if section == "ai_chatbot":
        conf = float(data.get("ai_confidence_threshold", 0.45))
        if conf < 0 or conf > 1:
            raise ValueError("AI confidence threshold must be between 0.0 and 1.0.")
        return {
            "enable_ai_category_prediction": bool(data.get("enable_ai_category_prediction")),
            "enable_ai_priority_prediction": bool(data.get("enable_ai_priority_prediction")),
            "ai_confidence_threshold": round(conf, 2),
            "chatbot_enabled": bool(data.get("chatbot_enabled")),
            "chatbot_greeting": (data.get("chatbot_greeting") or "").strip(),
            "chatbot_fallback_message": (data.get("chatbot_fallback_message") or "").strip(),
        }
    if section == "technician_team":
        cap = int(data.get("max_open_tickets_per_tech", 25))
        if cap < 1 or cap > 500:
            raise ValueError("Max open tickets per technician must be between 1 and 500.")
        return {
            "auto_assign_technician": bool(data.get("auto_assign_technician")),
            "max_open_tickets_per_tech": cap,
            "allow_tech_ticket_delete": bool(data.get("allow_tech_ticket_delete")),
            "default_teams": (data.get("default_teams") or "Hardware, Software, Networking").strip(),
        }
    if section == "sla_escalation":
        warn = int(data.get("warning_threshold_minutes", 60))
        fr = int(data.get("default_first_response_minutes", 30))
        res = int(data.get("default_resolution_hours", 24))
        if warn < 5 or fr < 1 or res < 1:
            raise ValueError("SLA numeric thresholds must be positive integers.")
        return {
            "enable_sla_tracking": bool(data.get("enable_sla_tracking")),
            "auto_escalate_breached": bool(data.get("auto_escalate_breached")),
            "warning_threshold_minutes": warn,
            "default_first_response_minutes": fr,
            "default_resolution_hours": res,
        }
    if section == "email_notifications":
        return {
            "notify_on_ticket_create": bool(data.get("notify_on_ticket_create")),
            "notify_on_status_change": bool(data.get("notify_on_status_change")),
            "notify_on_sla_breach": bool(data.get("notify_on_sla_breach")),
            "sender_name": (data.get("sender_name") or "SmartDesk AI Alerts").strip(),
            "reply_to_email": (data.get("reply_to_email") or "").strip(),
        }
    if section == "file_attachments":
        max_mb = int(data.get("max_file_size_mb", 10))
        max_files = int(data.get("max_files_per_ticket", 5))
        exts = ",".join(e.strip().lower().lstrip(".") for e in (data.get("allowed_extensions") or "").split(",") if e.strip())
        if max_mb < 1 or max_mb > 100:
            raise ValueError("Max file size must be between 1 and 100 MB.")
        if max_files < 1 or max_files > 20:
            raise ValueError("Max files per ticket must be between 1 and 20.")
        if not exts:
            raise ValueError("Specify at least one allowed file extension.")
        return {
            "attachments_enabled": bool(data.get("attachments_enabled")),
            "max_file_size_mb": max_mb,
            "max_files_per_ticket": max_files,
            "allowed_extensions": exts,
        }
    if section == "security_organization":
        min_pw = int(data.get("min_password_length", 6))
        sess_mins = int(data.get("session_timeout_minutes", 120))
        if min_pw < 6 or min_pw > 32:
            raise ValueError("Minimum password length must be between 6 and 32.")
        if sess_mins < 15 or sess_mins > 1440:
            raise ValueError("Session timeout must be between 15 and 1440 minutes.")
        return {
            "default_timezone": (data.get("default_timezone") or "Asia/Kolkata").strip(),
            "default_language": (data.get("default_language") or "en").strip(),
            "auto_approve_orgs": bool(data.get("auto_approve_orgs")),
            "enforce_domain_signup": bool(data.get("enforce_domain_signup")),
            "min_password_length": min_pw,
            "session_timeout_minutes": sess_mins,
        }
    raise ValueError("Unsupported configuration section.")


# ==================== 1. WORKSPACE ====================

@api_bp.route("/saas/dashboard", methods=["GET"])
def api_saas_dashboard():
    err = require_role("super_admin")
    if err:
        return err
    ensure_saas_schema()
    companies = list_companies()
    return api_ok({
        "metrics": get_platform_metrics(),
        "companies": companies,
        "pending_requests": sum(1 for c in companies if c.get("status") == "pending"),
        "rev": get_revenue_analytics(),
        "cross": get_cross_org_analytics(),
        "activity": list_global_activity(limit=8),
        "health": get_system_health(),
    })


@api_bp.route("/saas/companies", methods=["GET", "POST"])
def api_saas_companies():
    err = require_role("super_admin")
    if err:
        return err
    ensure_saas_schema()
    if request.method == "POST":
        body = request.get_json(silent=True) or {}
        name = (body.get("name") or "").strip()
        domain = (body.get("domain") or "").strip()
        email_org = (body.get("email") or "").strip().lower() or None
        contact_number = (body.get("contact_number") or "").strip() or None
        org_type = (body.get("org_type") or "").strip() or None
        admin_name = (body.get("admin_name") or "").strip()
        email = (body.get("admin_email") or "").strip().lower()
        password = body.get("admin_password") or ""
        plan_id = int(body["plan_id"]) if str(body.get("plan_id") or "").isdigit() else None
        if not all((name, admin_name, email, password, plan_id)) or len(password) < 8:
            return api_error("Enter organization and administrator details. Passwords need at least 8 characters.", 400)
        if get_user_by_email(email):
            return api_error("That administrator email already has an account.", 409)
        try:
            company_id = create_company(
                name, domain, plan_id,
                email=email_org, contact_number=contact_number, org_type=org_type,
            )
            create_user(admin_name, email, generate_password_hash(password), "company_admin", company_id=company_id)
            audit_saas("Created organization", "organization", "company", company_id, f"Org: {name}, Admin: {email}")
            return api_ok({"message": "Organization and Company Admin account created.", "company_id": company_id}, 201)
        except Exception as exc:
            return api_error(str(exc) if isinstance(exc, ValueError) else "Could not create the organization.", 400)

    return api_ok({
        "companies": list_companies(),
        "plans": list_plans(),
        "active_plans": list_plans(active_only=True),
    })


@api_bp.route("/saas/companies/<int:company_id>", methods=["GET", "PUT", "DELETE"])
def api_saas_company_detail(company_id):
    err = require_role("super_admin")
    if err:
        return err
    ensure_saas_schema()
    if request.method == "DELETE":
        try:
            delete_company(company_id)
            audit_saas("Deleted organization", "organization", "company", company_id)
            return api_ok({"message": "Organization deleted."})
        except ValueError as exc:
            return api_error(str(exc), 400)

    company = get_company(company_id)
    if not company:
        return api_error("Organization not found.", 404)

    if request.method == "PUT":
        body = request.get_json(silent=True) or {}
        name = (body.get("name") or "").strip()
        domain = (body.get("domain") or "").strip()
        email = (body.get("email") or "").strip().lower()
        contact_number = (body.get("contact_number") or "").strip()
        org_type = (body.get("org_type") or "").strip()
        status = (body.get("status") or "active").strip().lower()
        plan_id = int(body["plan_id"]) if str(body.get("plan_id") or "").isdigit() else None
        if not name:
            return api_error("Organization name is required.", 400)
        try:
            update_company(
                company_id, name, domain, status,
                email=email, contact_number=contact_number, org_type=org_type,
            )
            if plan_id:
                sub_st = company.get("subscription_status") or "active"
                if sub_st not in ("trialing", "active", "past_due", "suspended", "canceled", "expired"):
                    sub_st = "active"
                update_subscription(company_id, plan_id, sub_st, company.get("subscription_ends"))
            audit_saas("Updated organization details", "organization", "company", company_id, f"Name: {name}, Status: {status}")
            return api_ok({"message": "Organization updated.", "company": get_company(company_id)})
        except ValueError as exc:
            return api_error(str(exc), 400)

    return api_ok({"company": company, "plans": list_plans()})


@api_bp.route("/saas/companies/<int:company_id>/status", methods=["POST"])
def api_saas_company_status(company_id):
    err = require_role("super_admin")
    if err:
        return err
    status = ((request.get_json(silent=True) or {}).get("status") or "").strip().lower()
    if status not in ("active", "suspended", "pending", "rejected"):
        return api_error("Choose a valid organization status.", 400)
    connection = get_connection()
    cursor = connection.cursor()
    cursor.execute("UPDATE companies SET status=%s WHERE id=%s", (status, company_id))
    connection.commit()
    cursor.close()
    connection.close()
    audit_saas(f"Changed organization status to {status}", "organization", "company", company_id)
    return api_ok({"message": "Organization status updated."})


@api_bp.route("/saas/users", methods=["GET"])
def api_saas_users():
    err = require_role("super_admin")
    if err:
        return err
    ensure_saas_schema()
    return api_ok({"users": list_platform_users(), "companies": list_companies()})


@api_bp.route("/saas/users/<int:user_id>/access", methods=["POST"])
def api_saas_user_access(user_id):
    err = require_role("super_admin")
    if err:
        return err
    status = ((request.get_json(silent=True) or {}).get("status") or "").strip().lower()
    try:
        if user_id == session.get("user_id"):
            raise ValueError("You cannot modify your own active Super Admin session.")
        update_user_access(user_id, status)
        audit_saas(f"Updated user status to {status}", "security", "user", user_id)
        return api_ok({"message": f"User account marked as {status}."})
    except ValueError as exc:
        return api_error(str(exc), 400)


@api_bp.route("/saas/users/<int:user_id>", methods=["DELETE"])
def api_saas_user_delete(user_id):
    err = require_role("super_admin")
    if err:
        return err
    try:
        if user_id == session.get("user_id"):
            raise ValueError("You cannot delete your own Super Admin account.")
        deleted_email = delete_platform_user(user_id)
        audit_saas("Deleted user account", "security", "user", user_id, deleted_email)
        return api_ok({"message": "User account deleted."})
    except ValueError as exc:
        return api_error(str(exc), 400)


@api_bp.route("/saas/activity-logs", methods=["GET"])
def api_saas_activity_logs():
    err = require_role("super_admin")
    if err:
        return err
    ensure_saas_schema()
    return api_ok({
        "events": list_global_activity(limit=200),
        "login_logs": list_login_activity(limit=150),
    })


# ==================== IMPERSONATION ====================

@api_bp.route("/saas/impersonation", methods=["GET"])
def api_saas_impersonation():
    err = require_role("super_admin")
    if err:
        return err
    ensure_saas_schema()
    company_id = request.args.get("company_id", type=int)
    user_q = (request.args.get("user_q") or "").strip()
    session.setdefault("saas_csrf_token", secrets.token_urlsafe(32))
    return api_ok({
        "companies": list_companies(),
        "users": list_impersonatable_users(company_id, user_q) if company_id else [],
        "history": list_impersonation_history(
            search=(request.args.get("q") or "").strip(),
            company_id=request.args.get("history_company_id", type=int),
            role=(request.args.get("role") or "").strip() or None,
        ),
        "csrf_token": session["saas_csrf_token"],
    })


@api_bp.route("/saas/impersonation/start", methods=["POST"])
def api_saas_impersonation_start():
    err = require_role("super_admin")
    if err:
        return err
    body = request.get_json(silent=True) or {}
    expected = session.get("saas_csrf_token", "")
    provided = body.get("csrf_token") or ""
    if not expected or not hmac.compare_digest(expected, provided):
        return api_error("Your security token expired. Please refresh and try again.", 400)
    if session.get("impersonation_id") or session.get("role") != "super_admin":
        return api_error("An authorized Super Admin session is required.", 403)

    company_id = int(body["company_id"]) if str(body.get("company_id") or "").isdigit() else None
    user_id = int(body["user_id"]) if str(body.get("user_id") or "").isdigit() else None
    reason = (body.get("reason") or "").strip()
    if not company_id or not user_id or len(reason) < 10 or len(reason) > 1000:
        return api_error("Select an organization and user, and provide a reason of 10-1000 characters.", 400)

    target = get_impersonation_target(company_id, user_id)
    role = ((target or {}).get("role") or "").lower()
    if (not target or role not in ("admin", "company_admin", "technician", "user") or
            target.get("status") not in ("active", "enabled") or
            target.get("company_status") != "active" or
            target.get("subscription_status") in ("suspended", "canceled", "expired")):
        return api_error("That user is unavailable for impersonation.", 400)

    policy = {**DEFAULT_SECURITY_POLICY, **get_setting_json("security_policy", {})}
    timeout = max(5, min(240, int(policy.get("impersonation_timeout_minutes") or 30)))
    try:
        admin = get_user_by_id(session.get("user_id"))
        sid, expires_at = create_impersonation_session(
            session.get("user_id"), session.get("name") or "Super Admin",
            admin.get("email") if admin else None, target, reason,
            (request.headers.get("X-Forwarded-For") or request.remote_addr or "")[:64], timeout,
        )
    except Exception:
        return api_error("Unable to start the impersonation session. Please retry.", 500)

    try:
        log_saas_event(
            session.get("user_id"), session.get("name") or "Super Admin",
            admin.get("email") if admin else None, "Started user impersonation",
            "security", "impersonation", sid,
            details=f"Target {target['name']} ({target['email']}); {target['company_name']}; reason: {reason}",
            ip_address=request.remote_addr,
        )
    except Exception:
        pass

    original = {
        "user_id": session.get("user_id"),
        "name": session.get("name") or "Super Admin",
        "login_activity_id": session.get("login_activity_id"),
    }
    session.clear()
    session.update({
        "user_id": target["id"],
        "name": target["name"],
        "role": "company_admin" if role == "admin" else role,
        "custom_role_key": target.get("custom_role_key"),
        "company_id": target["company_id"],
        "login_activity_id": original.get("login_activity_id"),
        "impersonation_id": sid,
        "impersonator_id": original["user_id"],
        "impersonation_csrf_token": secrets.token_urlsafe(32),
        "impersonator_name": original["name"],
        "impersonation_started_at": date.today().isoformat(),
        "impersonation_expires_at": expires_at.isoformat() if hasattr(expires_at, "isoformat") else str(expires_at),
        "impersonation_info": {
            "target_name": target["name"],
            "target_email": target["email"],
            "target_role": "Company Admin" if role in ("admin", "company_admin") else role.title(),
            "company_name": target["company_name"],
            "reason": reason,
        },
    })
    return api_ok(_build_session_context())


@api_bp.route("/saas/impersonation/exit", methods=["POST"])
def api_saas_impersonation_exit():
    if not session.get("impersonation_id"):
        return api_error("No active impersonation session.", 400)
    body = request.get_json(silent=True) or {}
    expected = session.get("impersonation_csrf_token", "")
    provided = body.get("csrf_token") or ""
    if not expected or not hmac.compare_digest(expected, provided):
        return api_error("Invalid security token", 400)
    from app.routes.saas_routes import _restore_impersonator
    _restore_impersonator("manual")
    ctx = _build_session_context()
    ctx["message"] = "You have returned to your Super Admin session."
    return api_ok(ctx)


# ==================== 2. PLATFORM MANAGEMENT ====================

@api_bp.route("/saas/platform-config", methods=["GET", "POST"])
def api_saas_platform_config():
    err = require_role("super_admin")
    if err:
        return err
    ensure_saas_schema()
    companies = list_companies()
    features = list_features()
    plans = list_plans()

    if request.method == "POST":
        body = request.get_json(silent=True) or {}
        action = body.get("action", "org_features")
        try:
            if action == "create_feature":
                fkey = (body.get("feature_key") or "").strip().lower().replace(" ", "_")
                fname = (body.get("name") or "").strip()
                fcat = (body.get("category") or "Ticketing").strip()
                fdesc = (body.get("description") or "").strip()
                if not fkey or not fname:
                    raise ValueError("Feature key and display name are required.")
                if fcat not in FEATURE_CATEGORIES:
                    raise ValueError("Select a valid feature category.")
                allowed_plans = ",".join(body.get("allowed_plans") or [])
                rollout_mode = body.get("rollout_mode", "all")
                rollout_orgs = ",".join(str(x) for x in (body.get("rollout_orgs") or []))
                save_feature(
                    fkey, fname, fcat, fdesc,
                    is_enabled=bool(body.get("is_enabled", True)),
                    maintenance_mode=bool(body.get("maintenance_mode", False)),
                    maintenance_message=(body.get("maintenance_message") or "").strip(),
                    allowed_plans=allowed_plans,
                    rollout_mode=rollout_mode,
                    rollout_orgs=rollout_orgs,
                    create_if_missing=True,
                )
                audit_saas("Added/updated platform feature", "platform", "feature", fkey, f"{fname} ({fcat})")
                return api_ok({"message": f"Feature '{fname}' saved to catalogue."}, 201)

            if action in ("org_features", "features"):
                cid = int(body["company_id"]) if str(body.get("company_id") or "").isdigit() else None
                if not cid:
                    raise ValueError("Select an organization first.")
                flags = body.get("features") or {}
                legacy_flags = {}
                for f in features:
                    fkey = f["feature_key"]
                    enabled = bool(flags.get(fkey, False))
                    set_org_feature(cid, fkey, enabled)
                    if fkey in DEFAULT_ORG_FEATURES:
                        legacy_flags[fkey] = enabled
                save_setting_json(f"org_features:{cid}", legacy_flags)
                audit_saas("Updated organization feature access", "platform", "company", cid, f"{len(features)} features evaluated")
                return api_ok({"message": "Organization feature permissions updated."})

            if action == "config_section":
                section = body.get("section", "")
                validated = _validate_and_build_config(section, body.get("config") or body)
                save_feature_config(section, validated)
                audit_saas(f"Updated feature configuration: {section}", "config", "section", section)
                return api_ok({"message": f"Configuration saved for {section.replace('_', ' ').title()}."})

        except (ValueError, TypeError) as exc:
            return api_error(str(exc), 400)

    selected_cid = request.args.get("company_id", type=int) or (companies[0]["id"] if companies else None)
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

    return api_ok({
        "companies": companies,
        "features": features,
        "categories": FEATURE_CATEGORIES,
        "plans": plans,
        "selected_org": selected_org,
        "selected_org_matrix": selected_org_matrix,
        "cfg": get_feature_config(),
        "summary": {
            "total": len(features),
            "enabled": sum(1 for f in features if f.get("is_enabled") and not f.get("maintenance_mode")),
            "maintenance": sum(1 for f in features if f.get("maintenance_mode")),
            "restricted": sum(1 for f in features if f.get("allowed_plans") or f.get("rollout_mode") == "selected"),
            "total_usage": sum(int(f.get("usage_count") or 0) for f in features),
        },
    })


@api_bp.route("/saas/features/<feature_key>/toggle", methods=["POST"])
def api_saas_feature_toggle(feature_key):
    err = require_role("super_admin")
    if err:
        return err
    ensure_saas_schema()
    feature = get_feature(feature_key)
    if not feature:
        return api_error("Feature not found.", 404)
    mode = (request.get_json(silent=True) or {}).get("mode", "global")
    is_enabled = bool(feature.get("is_enabled"))
    maint = bool(feature.get("maintenance_mode"))
    if mode == "global":
        is_enabled = not is_enabled
    elif mode == "maintenance":
        maint = not maint
    save_feature(
        feature_key, feature["name"], feature["category"], feature.get("description") or "",
        is_enabled=is_enabled, maintenance_mode=maint,
        maintenance_message=feature.get("maintenance_message") or "",
        allowed_plans=feature.get("allowed_plans") or "",
        rollout_mode=feature.get("rollout_mode") or "all",
        rollout_orgs=feature.get("rollout_orgs") or "",
    )
    audit_saas(f"Toggled feature {mode}: {feature_key}", "platform", "feature", feature_key, f"enabled={is_enabled}, maintenance={maint}")
    return api_ok({"message": f"Updated status for {feature['name']}."})


@api_bp.route("/saas/features/<feature_key>", methods=["GET", "POST"])
def api_saas_feature_detail(feature_key):
    err = require_role("super_admin")
    if err:
        return err
    ensure_saas_schema()
    feature = get_feature(feature_key)
    if not feature:
        return api_error("Feature not found in catalogue.", 404)

    companies = list_companies()
    plans = list_plans()
    if request.method == "POST":
        body = request.get_json(silent=True) or {}
        action = body.get("action", "update_feature")
        try:
            if action == "update_feature":
                name = (body.get("name") or "").strip()
                category = (body.get("category") or feature["category"]).strip()
                if not name:
                    raise ValueError("Feature name cannot be empty.")
                if category not in FEATURE_CATEGORIES:
                    raise ValueError("Choose a valid feature category.")
                allowed_plans = ",".join(body.get("allowed_plans") or [])
                rollout_mode = body.get("rollout_mode", "all")
                rollout_orgs = ",".join(str(x) for x in (body.get("rollout_orgs") or []))
                save_feature(
                    feature_key, name, category, (body.get("description") or "").strip(),
                    is_enabled=bool(body.get("is_enabled")),
                    maintenance_mode=bool(body.get("maintenance_mode")),
                    maintenance_message=(body.get("maintenance_message") or "").strip(),
                    allowed_plans=allowed_plans, rollout_mode=rollout_mode, rollout_orgs=rollout_orgs,
                )
                audit_saas(f"Updated feature settings: {feature_key}", "platform", "feature", feature_key, f"rollout={rollout_mode}")
                return api_ok({"message": f"Saved settings for {name}."})
            elif action == "org_override":
                cid = int(body["company_id"]) if str(body.get("company_id") or "").isdigit() else None
                if not cid:
                    raise ValueError("Invalid organization selected.")
                enabled = bool(body.get("is_enabled"))
                set_org_feature(cid, feature_key, enabled)
                if feature_key in DEFAULT_ORG_FEATURES:
                    legacy = get_setting_json(f"org_features:{cid}", {})
                    if not isinstance(legacy, dict):
                        legacy = {}
                    legacy[feature_key] = enabled
                    save_setting_json(f"org_features:{cid}", legacy)
                audit_saas(f"Toggled {feature_key} for org #{cid}", "platform", "company", cid, f"enabled={enabled}")
                return api_ok({"message": "Organization access override updated."})
        except ValueError as exc:
            return api_error(str(exc), 400)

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
    return api_ok({
        "feature": feature,
        "categories": FEATURE_CATEGORIES,
        "plans": plans,
        "companies": companies,
        "selected_plans": [p.strip().lower() for p in (feature.get("allowed_plans") or "").split(",") if p.strip()],
        "selected_rollout_orgs": [o.strip() for o in (feature.get("rollout_orgs") or "").split(",") if o.strip()],
        "org_statuses": org_statuses,
    })


@api_bp.route("/saas/roles", methods=["GET", "POST"])
def api_saas_roles():
    err = require_role("super_admin")
    if err:
        return err
    ensure_saas_schema()
    companies = list_companies()
    all_roles = list_roles()
    users_list = list_platform_users()

    if request.method == "POST":
        body = request.get_json(silent=True) or {}
        action = body.get("action", "create_role")
        try:
            if action == "create_role":
                name = (body.get("name") or "").strip()
                role_key_raw = (body.get("role_key") or name).strip().lower()
                base_role = (body.get("base_role") or "user").strip().lower()
                company_id = int(body["company_id"]) if str(body.get("company_id") or "").isdigit() else None
                desc = (body.get("description") or "").strip()
                if not name:
                    raise ValueError("Role name is required.")
                if base_role not in ("company_admin", "technician", "user"):
                    raise ValueError("Custom roles must inherit Company Admin, Technician, or User baseline.")
                slug = role_key_raw.replace(" ", "_")
                full_key = f"org_{company_id}_{slug}" if company_id and not slug.startswith(f"org_{company_id}_") else slug
                created_key = save_role(
                    full_key, name, desc, company_id, base_role,
                    is_active=bool(body.get("is_active", True)),
                    created_by=session.get("name"),
                    create_only=True,
                )
                matrix = body.get("matrix") or PREDEFINED_DEFAULTS.get(base_role, PREDEFINED_DEFAULTS["user"])
                save_role_permissions(created_key, matrix)
                audit_saas(f"Created custom role: {name}", "rbac", "role", created_key, f"base={base_role}")
                return api_ok({"message": f"Role '{name}' created with permission matrix.", "role_key": created_key}, 201)

            if action == "assign_user_role":
                uid = int(body["user_id"]) if str(body.get("user_id") or "").isdigit() else None
                target_rkey = (body.get("role_key") or "").strip()
                if not uid or not target_rkey:
                    raise ValueError("Select both a user account and a target role.")
                _, assigned_role = assign_user_role(uid, target_rkey, acting_company_id=None, allow_super_admin=False)
                audit_saas(f"Reassigned user role to {assigned_role['name']}", "rbac", "user", uid, f"role={target_rkey}")
                return api_ok({"message": f"Updated user role to {assigned_role['name']}."})
        except ValueError as exc:
            return api_error(str(exc), 400)

    role_counts = {}
    for u in users_list:
        ekey = u.get("effective_role_key") or ("company_admin" if u.get("role") == "admin" else u.get("role"))
        role_counts[ekey] = role_counts.get(ekey, 0) + 1
    role_perm_stats = {}
    for r in all_roles:
        rk = r["role_key"]
        rm = get_role_permissions(rk)
        role_perm_stats[rk] = {
            "granted": sum(1 for mods in rm.values() for v in mods.values() if v),
            "modules": sum(1 for mods in rm.values() if any(mods.values())),
            "matrix": rm,
        }
    return api_ok({
        "roles": all_roles,
        "companies": companies,
        "users": users_list,
        "role_counts": role_counts,
        "role_perm_stats": role_perm_stats,
        "modules": PERMISSION_MODULES,
        "actions": GRANULAR_ACTIONS,
        "rbac_logs": list_audit_logs(category="rbac", limit=40),
        "summary": {
            "total": len(all_roles),
            "system": sum(1 for r in all_roles if r.get("is_system")),
            "custom": sum(1 for r in all_roles if not r.get("is_system")),
            "org_scoped": sum(1 for r in all_roles if r.get("company_id") is not None),
            "assigned_users": len(users_list),
        },
    })


@api_bp.route("/saas/roles/<role_key>", methods=["GET", "PUT", "DELETE"])
def api_saas_role_detail(role_key):
    err = require_role("super_admin")
    if err:
        return err
    ensure_saas_schema()
    if request.method == "DELETE":
        try:
            delete_role(role_key, acting_company_id=None)
            audit_saas(f"Deleted custom role {role_key}", "rbac", "role", role_key)
            return api_ok({"message": "Custom role deleted and assigned users reverted safely."})
        except ValueError as exc:
            return api_error(str(exc), 400)

    role = get_role(role_key)
    if not role:
        return api_error("Role not found.", 404)

    if request.method == "PUT":
        body = request.get_json(silent=True) or {}
        try:
            name = (body.get("name") or role["name"]).strip()
            desc = (body.get("description") or "").strip()
            is_active = True if role_key == "super_admin" else bool(body.get("is_active", True))
            if not name:
                raise ValueError("Role name cannot be empty.")
            save_role(role_key, name, desc, role.get("company_id"), role["base_role"], is_active=is_active, create_only=False)
            matrix_in = body.get("matrix") or {}
            matrix = {
                m["key"]: {act: bool((matrix_in.get(m["key"]) or {}).get(act)) for act in GRANULAR_ACTIONS}
                for m in PERMISSION_MODULES
            }
            save_role_permissions(role_key, matrix)
            audit_saas(f"Updated RBAC matrix for role {role_key}", "rbac", "role", role_key, f"active={is_active}")
            return api_ok({"message": f"Saved permissions and metadata for {name}."})
        except ValueError as exc:
            return api_error(str(exc), 400)

    matrix = get_role_permissions(role_key)
    return api_ok({
        "role": role,
        "matrix": matrix,
        "modules": PERMISSION_MODULES,
        "actions": GRANULAR_ACTIONS,
        "assigned_users": [u for u in list_platform_users() if (u.get("effective_role_key") or u.get("role")) == role_key],
        "role_logs": [l for l in list_audit_logs(category="rbac", limit=60) if l.get("target_id") == role_key],
        "granted_total": sum(1 for m in matrix.values() for v in m.values() if v),
    })


@api_bp.route("/saas/roles/<role_key>/duplicate", methods=["POST"])
def api_saas_role_duplicate(role_key):
    err = require_role("super_admin")
    if err:
        return err
    ensure_saas_schema()
    body = request.get_json(silent=True) or {}
    try:
        src = get_role(role_key)
        if not src:
            raise ValueError("Source role not found.")
        new_name = (body.get("new_name") or f"{src['name']} Copy").strip()
        cid = int(body["company_id"]) if str(body.get("company_id") or "").isdigit() else None
        new_key = duplicate_role(role_key, new_name, company_id=cid, created_by=session.get("name"))
        audit_saas(f"Duplicated role {role_key} -> {new_key}", "rbac", "role", new_key, new_name)
        return api_ok({"message": f"Duplicated role into '{new_name}'.", "role_key": new_key}, 201)
    except ValueError as exc:
        return api_error(str(exc), 400)


@api_bp.route("/saas/announcements", methods=["GET", "POST"])
def api_saas_announcements():
    err = require_role("super_admin")
    if err:
        return err
    ensure_saas_schema()
    from app.services.announcement_service import (
        ANNOUNCEMENT_CATEGORIES,
        ANNOUNCEMENT_PRIORITIES,
        _as_datetime,
        list_announcements_with_metrics,
        parse_csv_tokens,
        sanitize_announcement_html,
        strip_html_tags,
    )

    if request.method == "POST":
        body = request.get_json(silent=True) or {}
        title = (body.get("title") or "").strip()
        raw_message = (body.get("message") or "").strip()
        is_html = bool(body.get("is_html", True))
        message = sanitize_announcement_html(raw_message) if is_html else raw_message
        plain_msg = strip_html_tags(message)
        if not title or not plain_msg:
            return api_error("Title and description are required.", 400)

        category = (body.get("category") or "General Notices").strip()
        if category not in ANNOUNCEMENT_CATEGORIES:
            return api_error("Select a valid announcement category.", 400)

        priority = (body.get("priority") or "Medium").strip()
        if priority not in ANNOUNCEMENT_PRIORITIES:
            return api_error("Select a valid priority (Low, Medium, High, or Critical).", 400)

        audience_type = (body.get("audience_type") or "all").strip().lower()
        if audience_type not in ("all", "organizations", "roles", "users"):
            return api_error("Invalid target audience type.", 400)

        target_org_ids = ",".join(str(x) for x in parse_csv_tokens(body.get("target_org_ids")) if x.isdigit())
        target_roles = ",".join(parse_csv_tokens(body.get("target_roles")))
        target_user_ids = ",".join(str(x) for x in parse_csv_tokens(body.get("target_user_ids")) if x.isdigit())

        if audience_type == "organizations" and not target_org_ids:
            return api_error("Select at least one target organization.", 400)
        if audience_type == "roles" and not target_roles:
            return api_error("Select at least one target role.", 400)
        if audience_type == "users" and not target_user_ids:
            return api_error("Select at least one target user.", 400)

        publish_at_raw = (body.get("publish_at") or "").strip() or None
        expires_at_raw = (body.get("expires_at") or "").strip() or None
        publish_dt = _as_datetime(publish_at_raw) if publish_at_raw else None
        expires_dt = _as_datetime(expires_at_raw) if expires_at_raw else None
        if publish_at_raw and not publish_dt:
            return api_error("Invalid publication date/time format.", 400)
        if expires_at_raw and not expires_dt:
            return api_error("Invalid expiry date/time format.", 400)
        if publish_dt and expires_dt and expires_dt <= publish_dt:
            return api_error("Expiry date/time must be after the scheduled publication time.", 400)

        severity = body.get("severity")
        if not severity:
            severity = "warning" if priority in ("High", "Critical") or category in ("Maintenance", "Security Alerts") else "info"

        is_published = 1 if body.get("is_published", True) else 0
        ann_id = int(body["ann_id"]) if str(body.get("ann_id") or "").isdigit() else None
        saved_id = save_announcement(
            title,
            message,
            audience=body.get("audience", "all"),
            severity=severity,
            is_published=is_published,
            created_by=session.get("name"),
            ann_id=ann_id,
            category=category,
            priority=priority,
            audience_type=audience_type,
            target_org_ids=target_org_ids or None,
            target_roles=target_roles or None,
            target_user_ids=target_user_ids or None,
            publish_at=publish_dt,
            expires_at=expires_dt,
            is_html=1 if is_html else 0,
        )
        audit_saas(
            f"{'Updated' if ann_id else 'Created'} platform announcement ({category}, {priority})",
            "announcement",
            "announcement",
            saved_id,
            title,
        )
        anns, summary = list_announcements_with_metrics()
        return api_ok({
            "message": "Announcement saved.",
            "id": saved_id,
            "announcements": anns,
            "summary": summary,
        }, 201 if not ann_id else 200)

    anns, summary = list_announcements_with_metrics()
    return api_ok({
        "announcements": anns,
        "summary": summary,
        "categories": list(ANNOUNCEMENT_CATEGORIES),
        "priorities": list(ANNOUNCEMENT_PRIORITIES),
        "companies": list_companies(),
        "roles": [r for r in list_roles() if r["role_key"] != "super_admin"],
        "users": [u for u in list_platform_users() if (u.get("role") or "").lower() != "super_admin"],
    })


@api_bp.route("/saas/announcements/<int:ann_id>/publish", methods=["POST"])
def api_saas_announcement_publish(ann_id):
    err = require_role("super_admin")
    if err:
        return err
    ensure_saas_schema()
    if not get_announcement(ann_id):
        return api_error("Announcement not found.", 404)
    set_announcement_published(ann_id, True)
    audit_saas("Published announcement", "announcement", "announcement", ann_id)
    from app.services.announcement_service import list_announcements_with_metrics
    anns, summary = list_announcements_with_metrics()
    return api_ok({"message": "Announcement published.", "announcements": anns, "summary": summary})


@api_bp.route("/saas/announcements/<int:ann_id>/unpublish", methods=["POST"])
def api_saas_announcement_unpublish(ann_id):
    err = require_role("super_admin")
    if err:
        return err
    ensure_saas_schema()
    if not get_announcement(ann_id):
        return api_error("Announcement not found.", 404)
    set_announcement_published(ann_id, False)
    audit_saas("Unpublished announcement (moved to Draft)", "announcement", "announcement", ann_id)
    from app.services.announcement_service import list_announcements_with_metrics
    anns, summary = list_announcements_with_metrics()
    return api_ok({"message": "Announcement moved to Draft.", "announcements": anns, "summary": summary})


@api_bp.route("/saas/announcements/<int:ann_id>/tracking", methods=["GET"])
def api_saas_announcement_tracking(ann_id):
    err = require_role("super_admin")
    if err:
        return err
    ensure_saas_schema()
    from app.services.announcement_service import get_announcement_tracking
    tracking = get_announcement_tracking(ann_id)
    if not tracking:
        return api_error("Announcement not found.", 404)
    return api_ok(tracking)


@api_bp.route("/saas/announcements/<int:ann_id>", methods=["DELETE"])
def api_saas_announcement_delete(ann_id):
    err = require_role("super_admin")
    if err:
        return err
    delete_announcement(ann_id)
    audit_saas("Deleted announcement", "announcement", "announcement", ann_id)
    return api_ok({"message": "Announcement deleted."})


# ==================== 3. REVENUE & BILLING ====================

@api_bp.route("/saas/plans", methods=["GET", "POST"])
def api_saas_plans():
    err = require_role("super_admin")
    if err:
        return err
    ensure_saas_schema()
    from app.services.plan_service import (
        compute_plan_analytics,
        sync_plan_features_to_catalogue,
    )

    if request.method == "POST":
        body = request.get_json(silent=True) or {}
        try:
            name = (body.get("name") or "").strip()
            code = (body.get("code") or "").strip().lower().replace(" ", "_")
            if not name or not code:
                raise ValueError("Plan name and code are required.")

            is_custom = bool(body.get("is_custom_pricing", False))
            price = Decimal("0.00") if is_custom and str(body.get("price", "")).strip() == "" else Decimal(str(body.get("price", "0")))
            yearly_price = Decimal("0.00") if is_custom and str(body.get("yearly_price", "")).strip() == "" else Decimal(str(body.get("yearly_price", "0")))
            if price < 0 or yearly_price < 0:
                raise ValueError("INR pricing cannot be negative.")

            seat_limit = int(body.get("seat_limit") or 25)
            employee_limit = int(body.get("employee_limit") or seat_limit)
            technician_limit = int(body.get("technician_limit") or 5)
            ticket_limit = int(body.get("ticket_limit") or 1000)
            attachment_limit_mb = int(body.get("attachment_limit_mb") or 10)
            ai_chatbot_limit = int(body.get("ai_chatbot_limit") or 500)
            trial_days = int(body.get("trial_days") if body.get("trial_days") is not None else 14)

            if min(seat_limit, employee_limit, technician_limit, ticket_limit, attachment_limit_mb) < 1:
                raise ValueError("All seat, ticket, and attachment limits must be at least 1.")
            if ai_chatbot_limit < 0 or trial_days < 0:
                raise ValueError("AI limits and trial days cannot be negative.")

            inc_raw = body.get("included_features")
            if isinstance(inc_raw, list):
                included_features = ",".join(str(x).strip() for x in inc_raw if str(x).strip())
            else:
                included_features = (inc_raw or "").strip()

            data = {
                "name": name,
                "code": code,
                "price": price,
                "yearly_price": yearly_price,
                "is_custom_pricing": 1 if is_custom else 0,
                "custom_pricing_label": (body.get("custom_pricing_label") or ("Custom Pricing" if is_custom else "")).strip() or None,
                "description": (body.get("description") or "").strip(),
                "billing_interval": body.get("billing_interval") or "monthly",
                "seat_limit": seat_limit,
                "employee_limit": employee_limit,
                "technician_limit": technician_limit,
                "ticket_limit": ticket_limit,
                "attachment_limit_mb": attachment_limit_mb,
                "ai_chatbot_limit": ai_chatbot_limit,
                "features": (body.get("features") or "").strip(),
                "included_features": included_features,
                "trial_days": trial_days,
                "trial_eligible": 1 if body.get("trial_eligible", True) else 0,
                "display_order": int(body.get("display_order") or 10),
                "is_active": 1 if body.get("is_active", True) else 0,
            }
            pid = int(body["plan_id"]) if str(body.get("plan_id") or "").isdigit() else None
            prev = get_plan(pid) if pid else None
            saved_id = save_plan(data, pid)
            sync_plan_features_to_catalogue()

            if prev:
                price_changed = (
                    Decimal(str(prev.get("price") or 0)) != price
                    or Decimal(str(prev.get("yearly_price") or 0)) != yearly_price
                    or bool(prev.get("is_custom_pricing")) != is_custom
                )
                change_type = "price_change" if price_changed else "updated"
                summary_txt = f"Monthly: ₹{price}, Yearly: ₹{yearly_price}, Seats: {seat_limit}, Tickets: {ticket_limit}"
            else:
                change_type = "created"
                summary_txt = f"Created plan ({'Custom Pricing' if is_custom else f'₹{price}/mo'})"

            record_plan_history(saved_id, name, code, change_type, session.get("name"), prev, data, summary_txt)
            audit_saas(f"{'Updated' if pid else 'Created'} subscription plan: {name}", "billing", "plan", saved_id, summary_txt)
            return api_ok({
                "message": "Subscription plan saved.",
                "plan_id": saved_id,
                "plans": list_plans(),
                "history": list_plan_history(100),
                "analytics": compute_plan_analytics(),
            }, 201 if not pid else 200)
        except (KeyError, ValueError, InvalidOperation, TypeError) as exc:
            return api_error(str(exc) or "Enter valid plan details, INR prices, and usage limits.", 400)

    return api_ok({
        "plans": list_plans(),
        "features": list_features(),
        "discounts": list_discounts(),
        "history": list_plan_history(100),
        "analytics": compute_plan_analytics(),
        "subscriptions": list_subscriptions(),
        "companies": list_companies(),
    })


@api_bp.route("/saas/plans/<int:plan_id>/toggle", methods=["POST"])
def api_saas_plan_toggle(plan_id):
    err = require_role("super_admin")
    if err:
        return err
    ensure_saas_schema()
    from app.services.plan_service import compute_plan_analytics, sync_plan_features_to_catalogue
    plan = get_plan(plan_id)
    if not plan:
        return api_error("Plan not found.", 404)
    if plan.get("code") == "legacy":
        return api_error("Legacy compatibility plan state cannot be toggled.", 400)
    next_state = not bool(plan.get("is_active"))
    set_plan_active(plan_id, next_state)
    sync_plan_features_to_catalogue()
    action_word = "activated" if next_state else "deactivated"
    record_plan_history(plan_id, plan["name"], plan["code"], action_word, session.get("name"), plan, {**plan, "is_active": 1 if next_state else 0}, f"Plan {action_word}")
    audit_saas(f"{action_word.title()} plan: {plan['name']}", "billing", "plan", plan_id)
    return api_ok({
        "message": f"Plan '{plan['name']}' {action_word}.",
        "plans": list_plans(),
        "history": list_plan_history(100),
        "analytics": compute_plan_analytics(),
    })


@api_bp.route("/saas/plans/seed-defaults", methods=["POST"])
def api_saas_plans_seed_defaults():
    err = require_role("super_admin")
    if err:
        return err
    ensure_saas_schema()
    from app.services.plan_service import compute_plan_analytics, seed_default_inr_plans
    created = seed_default_inr_plans(session.get("name") or "Super Admin")
    audit_saas("Seeded default INR plans", "billing", "plan", details=f"created={created}")
    return api_ok({
        "message": f"Ensured Starter, Professional, and Enterprise defaults ({created} newly added).",
        "plans": list_plans(),
        "history": list_plan_history(100),
        "analytics": compute_plan_analytics(),
    })


@api_bp.route("/saas/plans/<int:plan_id>", methods=["DELETE"])
def api_saas_plan_delete(plan_id):
    err = require_role("super_admin")
    if err:
        return err
    plan = get_plan(plan_id)
    try:
        delete_plan(plan_id)
        if plan:
            record_plan_history(plan_id, plan["name"], plan["code"], "deleted", session.get("name"), plan, None, "Plan permanently deleted")
        audit_saas("Deleted plan", "billing", "plan", plan_id)
        return api_ok({"message": "Plan deleted."})
    except ValueError as exc:
        return api_error(str(exc), 400)


@api_bp.route("/saas/discounts", methods=["GET", "POST"])
def api_saas_discounts():
    err = require_role("super_admin")
    if err:
        return err
    ensure_saas_schema()
    if request.method == "POST":
        body = request.get_json(silent=True) or {}
        try:
            code = (body.get("code") or "").strip().upper()
            name = (body.get("name") or "").strip()
            dtype = (body.get("discount_type") or "percent").strip().lower()
            dval = Decimal(str(body.get("discount_value") or "0"))
            if not code or not name:
                raise ValueError("Promo code and title are required.")
            if dtype not in ("percent", "fixed"):
                raise ValueError("Discount type must be percent or fixed.")
            if dval <= 0 or (dtype == "percent" and dval > 100):
                raise ValueError("Enter a valid discount value (1–100% for percent, >0 INR for fixed).")
            valid_from = body.get("valid_from") or None
            valid_until = body.get("valid_until") or None
            if valid_from:
                date.fromisoformat(str(valid_from))
            if valid_until:
                date.fromisoformat(str(valid_until))
            if valid_from and valid_until and date.fromisoformat(str(valid_until)) < date.fromisoformat(str(valid_from)):
                raise ValueError("Offer expiry date must be on or after the start date.")

            apps_raw = body.get("applicable_plan_codes")
            app_str = ",".join(str(x).strip().lower() for x in apps_raw if str(x).strip()) if isinstance(apps_raw, list) else str(apps_raw or "").strip().lower()
            max_red = int(body["max_redemptions"]) if str(body.get("max_redemptions") or "").isdigit() else None
            did = int(body["discount_id"]) if str(body.get("discount_id") or "").isdigit() else None

            saved_id = save_discount({
                "code": code,
                "name": name,
                "discount_type": dtype,
                "discount_value": dval,
                "applicable_plan_codes": app_str,
                "valid_from": valid_from,
                "valid_until": valid_until,
                "max_redemptions": max_red,
                "is_active": bool(body.get("is_active", True)),
            }, did)
            audit_saas(f"{'Updated' if did else 'Created'} discount coupon {code}", "billing", "discount", saved_id, f"{dtype}={dval}")
            return api_ok({"message": f"Discount code '{code}' saved.", "discounts": list_discounts()}, 201 if not did else 200)
        except (ValueError, InvalidOperation, TypeError) as exc:
            return api_error(str(exc), 400)

    return api_ok({"discounts": list_discounts()})


@api_bp.route("/saas/discounts/validate", methods=["POST"])
def api_saas_discount_validate():
    err = require_role("super_admin")
    if err:
        return err
    body = request.get_json(silent=True) or {}
    from app.services.plan_service import validate_and_apply_discount
    plan = get_plan(int(body["plan_id"])) if str(body.get("plan_id") or "").isdigit() else None
    if not plan:
        return api_error("Select a valid subscription plan.", 400)
    cycle = (body.get("billing_cycle") or "monthly").lower()
    base_price = plan.get("yearly_price") if cycle == "yearly" else plan.get("price")
    try:
        res = validate_and_apply_discount(body.get("code"), plan.get("code"), base_price)
        return api_ok(res)
    except ValueError as exc:
        return api_error(str(exc), 400)


@api_bp.route("/saas/discounts/<int:discount_id>", methods=["DELETE"])
def api_saas_discount_delete(discount_id):
    err = require_role("super_admin")
    if err:
        return err
    delete_discount(discount_id)
    audit_saas("Deleted discount coupon", "billing", "discount", discount_id)
    return api_ok({"message": "Discount coupon deleted."})


@api_bp.route("/saas/subscriptions", methods=["GET"])
def api_saas_subscriptions():
    err = require_role("super_admin")
    if err:
        return err
    ensure_saas_schema()
    from app.services.plan_service import compute_plan_analytics, compute_subscription_reports
    reports = compute_subscription_reports()
    return api_ok({
        "subscriptions": reports["subscriptions"],
        "overview": reports["overview"],
        "expiring_soon": reports["expiring_soon"],
        "unassigned_companies": reports["unassigned_companies"],
        "organization_reports": reports["organization_reports"],
        "history": reports["history"],
        "plans": list_plans(),
        "companies": list_companies(),
        "discounts": list_discounts(active_only=True),
        "analytics": compute_plan_analytics(),
    })


@api_bp.route("/saas/subscriptions/<int:company_id>", methods=["GET"])
def api_saas_subscription_detail(company_id):
    err = require_role("super_admin")
    if err:
        return err
    ensure_saas_schema()
    from app.services.plan_service import get_organization_subscription_detail
    try:
        detail = get_organization_subscription_detail(company_id)
        detail["plans"] = list_plans()
        detail["discounts"] = list_discounts(active_only=True)
        return api_ok(detail)
    except ValueError as exc:
        return api_error(str(exc), 404)


@api_bp.route("/saas/subscriptions/<int:company_id>/action", methods=["POST"])
def api_saas_subscription_action(company_id):
    err = require_role("super_admin")
    if err:
        return err
    ensure_saas_schema()
    body = request.get_json(silent=True) or {}
    action = (body.get("action") or "").strip()
    plan_id = int(body["plan_id"]) if str(body.get("plan_id") or "").isdigit() else None
    actor = session.get("user_name") or session.get("name") or "Super Admin"
    try:
        from app.models.saas_model import get_subscription_by_company, record_subscription_history
        from app.services.plan_service import (
            cancel_organization_subscription,
            change_organization_plan,
            manage_organization_trial,
            renew_organization_subscription,
            send_subscription_reminder,
        )

        if action in ("renew", "renew_30", "renew_90", "renew_365"):
            days_map = {"renew_30": 30, "renew_90": 90, "renew_365": 365}
            days = int(body["days"]) if str(body.get("days") or "").isdigit() else days_map.get(action)
            custom_ends_on = body.get("ends_on") or None
            res = renew_organization_subscription(
                company_id,
                days=days,
                custom_ends_on=custom_ends_on,
                record_invoice=bool(body.get("record_invoice", False)),
                actor_name=actor,
            )
            audit_saas("Renewed subscription", "billing", "company", company_id, f"Ends {res['ends_on']}")
            return api_ok({"message": f"Subscription renewed until {res['ends_on']}.", "renewal": res})

        elif action == "cancel":
            res = cancel_organization_subscription(
                company_id,
                reason=body.get("reason") or "",
                effective_date=body.get("effective_date") or None,
                immediate=bool(body.get("immediate", True)),
                actor_name=actor,
            )
            audit_saas("Canceled subscription", "billing", "company", company_id, f"Effective {res['effective_date']} · {res['reason']}")
            return api_ok({"message": f"Subscription updated ({res['status']}, effective {res['effective_date']}).", "cancellation": res})

        elif action in ("start_trial", "extend_trial", "expire_trial", "convert_trial"):
            days = int(body["days"]) if str(body.get("days") or "").isdigit() else (7 if action == "extend_trial" else 14)
            res = manage_organization_trial(
                company_id,
                action,
                days=days,
                plan_id=plan_id,
                billing_cycle=body.get("billing_cycle") or "monthly",
                discount_code=body.get("discount_code"),
                custom_price_inr=body.get("custom_price_inr"),
                record_invoice=bool(body.get("record_invoice", True)),
                actor_name=actor,
            )
            audit_saas(f"Trial management: {action}", "billing", "company", company_id, res.get("message"))
            return api_ok(res)

        elif action == "send_reminder":
            res = send_subscription_reminder(company_id, actor_name=actor)
            audit_saas("Sent subscription expiry reminder", "billing", "company", company_id, res.get("notification_message"))
            return api_ok(res)

        elif action in ("activate", "suspend", "past_due", "mark_expired"):
            status_map = {
                "activate": "active",
                "suspend": "suspended",
                "past_due": "past_due",
                "mark_expired": "expired",
            }
            cur_sub = get_subscription_by_company(company_id)
            target_plan_id = plan_id or (cur_sub.get("plan_id") if cur_sub else None)
            if not target_plan_id:
                raise ValueError("Plan ID required.")
            target_status = status_map[action]
            update_subscription(
                company_id,
                target_plan_id,
                target_status,
                ends_on=cur_sub.get("ends_on") if cur_sub else None,
                billing_cycle=cur_sub.get("billing_cycle") if cur_sub else "monthly",
                discount_code=cur_sub.get("discount_code") if cur_sub else None,
                trial_ends_on=cur_sub.get("trial_ends_on") if cur_sub else None,
                custom_price_inr=cur_sub.get("custom_price_inr") if cur_sub else None,
                cancellation_reason=None if target_status == "active" else (cur_sub.get("cancellation_reason") if cur_sub else None),
                canceled_effective_on=None if target_status == "active" else (cur_sub.get("canceled_effective_on") if cur_sub else None),
            )
            comp = get_company(company_id)
            record_subscription_history(
                company_id,
                comp["name"] if comp else f"Org #{company_id}",
                f"status_{target_status}",
                actor,
                subscription_id=cur_sub.get("id") if cur_sub else None,
                plan_id=target_plan_id,
                plan_name=cur_sub.get("plan_name") if cur_sub else None,
                previous_status=cur_sub.get("status") if cur_sub else None,
                new_status=target_status,
                billing_cycle=cur_sub.get("billing_cycle") if cur_sub else None,
                effective_date=date.today(),
                details=f"Subscription status changed to {target_status}.",
            )
            create_notification(
                company_id,
                f"Subscription Status: {target_status.replace('_', ' ').title()}",
                f"Your organization's subscription status has been updated to {target_status}.",
                "subscription",
                actor,
            )
            audit_saas(f"Subscription {action}", "billing", "company", company_id, f"Status -> {target_status}")
            return api_ok({"message": f"Subscription updated to {target_status}."})

        elif action in ("change_plan", "assign_plan"):
            if not plan_id:
                raise ValueError("Choose a target subscription plan.")
            status = body.get("status", "active")
            ends_on = date.fromisoformat(body["ends_on"]) if body.get("ends_on") else None
            res = change_organization_plan(
                company_id,
                plan_id,
                billing_cycle=body.get("billing_cycle") or "monthly",
                status=status,
                discount_code=body.get("discount_code"),
                custom_price_inr=body.get("custom_price_inr"),
                ends_on=ends_on,
                record_invoice=bool(body.get("record_invoice", False)),
                force_downgrade=bool(body.get("force_downgrade", False)),
                actor_name=actor,
                reason=body.get("reason"),
            )
            audit_saas(
                "Changed organization subscription plan",
                "billing",
                "company",
                company_id,
                f"Plan #{plan_id} ({res['billing_cycle']}), Status: {res['status']}, Final INR: {res['final_inr']}",
            )
            return api_ok({"message": f"Assigned {res['plan']} ({res['billing_cycle']}) to {res['company']}.", "assignment": res})
        return api_error("Invalid subscription action.", 400)
    except ValueError as exc:
        return api_error(str(exc), 400)


@api_bp.route("/saas/billing", methods=["GET", "POST"])
def api_saas_billing():
    err = require_role("super_admin")
    if err:
        return err
    ensure_saas_schema()
    actor = session.get("user_name") or session.get("name") or "Super Admin"
    from app.services.billing_service import (
        compute_billing_dashboard_and_reports,
        create_gst_invoice,
        reject_sensitive_payment_fields,
    )

    if request.method == "POST":
        body = request.get_json(silent=True) or {}
        try:
            reject_sensitive_payment_fields(body)
            cid = int(body["company_id"])
            amount = Decimal(str(body.get("amount", "0")))
            status = body.get("status", "pending")
            due_on = body.get("due_on") or None
            if amount <= 0 or status not in ("pending", "paid", "overdue", "void", "failed"):
                raise ValueError("Enter a positive INR amount and valid invoice status.")
            if due_on:
                date.fromisoformat(due_on)
            res = create_gst_invoice(
                cid,
                amount,
                (body.get("description") or "Platform Subscription Charge").strip(),
                status=status,
                due_on=due_on,
                payment_method=body.get("payment_method") or None,
                apply_gst=bool(body.get("apply_gst", True)),
                gst_rate=body.get("gst_rate") if body.get("gst_rate") not in (None, "") else None,
                tax_inclusive=bool(body.get("tax_inclusive", False)),
            )
            audit_saas(
                "Created INR billing invoice",
                "billing",
                "company",
                cid,
                f"INV-{res['record_id']} · Total INR {res['total_inr']:.2f} (GST {res['gst_rate']}%)",
            )
            dash = compute_billing_dashboard_and_reports(period=request.args.get("period", "monthly"))
            dash["message"] = f"Invoice INV-{res['record_id']} created (Total INR {res['total_inr']:,.2f})."
            dash["invoice"] = res
            return api_ok(dash, 201)
        except (KeyError, InvalidOperation, TypeError):
            return api_error("Enter valid billing details.", 400)
        except ValueError as exc:
            return api_error(str(exc), 400)

    period = request.args.get("period", "monthly")
    if period not in ("daily", "monthly", "yearly"):
        period = "monthly"
    return api_ok(compute_billing_dashboard_and_reports(period=period))


@api_bp.route("/saas/billing/<int:record_id>/status", methods=["POST"])
def api_saas_billing_status(record_id):
    err = require_role("super_admin")
    if err:
        return err
    ensure_saas_schema()
    status = (request.get_json(silent=True) or {}).get("status")
    try:
        update_billing_status(record_id, status)
        audit_saas(f"Updated invoice #{record_id} to {status}", "billing", "invoice", record_id)
        return api_ok({"message": "Payment status updated."})
    except ValueError as exc:
        return api_error(str(exc), 400)


@api_bp.route("/saas/billing/<int:record_id>", methods=["DELETE"])
def api_saas_billing_delete(record_id):
    err = require_role("super_admin")
    if err:
        return err
    ensure_saas_schema()
    rec = get_billing_record(record_id)
    if not rec:
        return api_error("Invoice not found.", 404)
    from app.models.saas_model import list_payment_transactions
    linked_txns = [t for t in list_payment_transactions(limit=500) if t.get("billing_record_id") == record_id]
    if linked_txns or rec.get("status") in ("paid", "refunded"):
        return api_error("Paid/refunded invoices or records linked to immutable transactions cannot be deleted. Issue a refund or mark Void instead.", 400)
    delete_billing_record(record_id)
    audit_saas(f"Deleted invoice #{record_id}", "billing", "invoice", record_id)
    return api_ok({"message": "Billing record removed."})


@api_bp.route("/saas/billing/transactions", methods=["GET", "POST"])
def api_saas_billing_transactions():
    err = require_role("super_admin")
    if err:
        return err
    ensure_saas_schema()
    from app.models.saas_model import list_payment_transactions
    from app.services.billing_service import record_payment_transaction
    if request.method == "POST":
        body = request.get_json(silent=True) or {}
        actor = session.get("user_name") or session.get("name") or "Super Admin"
        try:
            res = record_payment_transaction(body, actor_name=actor)
            audit_saas(
                f"Recorded payment transaction {res['transaction_ref']}",
                "billing",
                "transaction",
                res["id"],
                f"Status={res['status']}, Amount INR {res['amount_inr']}",
            )
            return api_ok({"message": f"Transaction {res['transaction_ref']} recorded ({res['status']}).", "transaction": res}, 201)
        except ValueError as exc:
            return api_error(str(exc), 400)
    return api_ok({"transactions": list_payment_transactions()})


@api_bp.route("/saas/billing/transactions/<int:txn_id>", methods=["GET"])
def api_saas_billing_transaction_detail(txn_id):
    err = require_role("super_admin")
    if err:
        return err
    ensure_saas_schema()
    from app.models.saas_model import get_payment_transaction, get_transaction_refund_total, list_refund_requests
    from app.services.billing_service import get_gateway_status, get_tax_config
    txn = get_payment_transaction(txn_id)
    if not txn:
        return api_error("Payment transaction not found.", 404)
    refunds = [r for r in list_refund_requests() if int(r["transaction_id"]) == txn_id]
    refunded_total = get_transaction_refund_total(txn_id)
    return api_ok({
        "transaction": txn,
        "refunds": refunds,
        "refunded_total_inr": refunded_total,
        "refundable_remaining_inr": max(0.0, round(float(txn["amount_inr"] or 0) - refunded_total, 2)),
        "gateway_status": get_gateway_status(),
        "tax_config": get_tax_config(),
    })


@api_bp.route("/saas/billing/verify-gateway", methods=["POST"])
def api_saas_billing_verify_gateway():
    err = require_role("super_admin")
    if err:
        return err
    ensure_saas_schema()
    body = request.get_json(silent=True) or {}
    actor = session.get("user_name") or session.get("name") or "Super Admin"
    from app.services.billing_service import verify_gateway_payment
    try:
        res = verify_gateway_payment(body, actor_name=actor)
        audit_saas("Verified gateway payment signature", "billing", "transaction", res["transaction_id"], res["transaction_ref"])
        return api_ok({"message": f"Gateway signature verified for {res['transaction_ref']}.", "verification": res})
    except ValueError as exc:
        return api_error(str(exc), 400)


@api_bp.route("/webhooks/razorpay", methods=["POST"])
def api_razorpay_webhook():
    ensure_saas_schema()
    from app.services.billing_service import process_razorpay_webhook
    try:
        res = process_razorpay_webhook(request.get_data() or b"", request.headers.get("X-Razorpay-Signature"))
        return api_ok(res)
    except ValueError as exc:
        return api_error(str(exc), 400)


@api_bp.route("/saas/billing/transactions/<int:txn_id>/retry", methods=["POST"])
def api_saas_billing_transaction_retry(txn_id):
    err = require_role("super_admin")
    if err:
        return err
    ensure_saas_schema()
    body = request.get_json(silent=True) or {}
    actor = session.get("user_name") or session.get("name") or "Super Admin"
    from app.services.billing_service import handle_failed_transaction
    try:
        res = handle_failed_transaction(txn_id, body.get("action") or "send_retry_notice", actor_name=actor, note=body.get("note"))
        audit_saas("Payment retry / follow-up", "billing", "transaction", txn_id, res["message"])
        return api_ok(res)
    except ValueError as exc:
        return api_error(str(exc), 400)


@api_bp.route("/saas/billing/transactions/<int:txn_id>/refund", methods=["POST"])
def api_saas_billing_initiate_refund(txn_id):
    err = require_role("super_admin")
    if err:
        return err
    ensure_saas_schema()
    body = request.get_json(silent=True) or {}
    actor = session.get("user_name") or session.get("name") or "Super Admin"
    from app.services.billing_service import initiate_refund_request
    try:
        res = initiate_refund_request(txn_id, body.get("amount_inr"), body.get("reason") or "", actor_name=actor)
        audit_saas(f"Initiated refund {res['refund_ref']}", "billing", "transaction", txn_id, f"INR {res['amount_inr']}")
        return api_ok({"message": f"Refund request {res['refund_ref']} submitted.", "refund": res}, 201)
    except ValueError as exc:
        return api_error(str(exc), 400)


@api_bp.route("/saas/billing/refunds/<int:refund_id>/review", methods=["POST"])
def api_saas_billing_review_refund(refund_id):
    err = require_role("super_admin")
    if err:
        return err
    ensure_saas_schema()
    body = request.get_json(silent=True) or {}
    actor = session.get("user_name") or session.get("name") or "Super Admin"
    from app.services.billing_service import review_refund_request
    try:
        res = review_refund_request(
            refund_id,
            body.get("decision") or "",
            actor_name=actor,
            review_note=body.get("review_note"),
            gateway_refund_id=body.get("gateway_refund_id"),
        )
        audit_saas(f"Reviewed refund #{refund_id} ({body.get('decision')})", "billing", "refund", refund_id, res["message"])
        return api_ok(res)
    except ValueError as exc:
        return api_error(str(exc), 400)


@api_bp.route("/saas/billing/reconcile", methods=["POST"])
def api_saas_billing_reconcile():
    err = require_role("super_admin")
    if err:
        return err
    ensure_saas_schema()
    actor = session.get("user_name") or session.get("name") or "Super Admin"
    from app.services.billing_service import reconcile_transactions
    res = reconcile_transactions(actor_name=actor)
    audit_saas("Ran payment reconciliation", "billing", "reconciliation", None, f"Matched={res['summary']['matched']}, Mismatch={res['summary']['mismatch']}")
    return api_ok({"message": f"Reconciliation completed ({res['summary']['matched']} matched, {res['summary']['mismatch']} mismatches).", "reconciliation": res})


@api_bp.route("/saas/billing/recurring/<int:company_id>", methods=["POST"])
def api_saas_billing_recurring_generate(company_id):
    err = require_role("super_admin")
    if err:
        return err
    ensure_saas_schema()
    actor = session.get("user_name") or session.get("name") or "Super Admin"
    from app.services.billing_service import generate_recurring_invoice_for_company
    try:
        res = generate_recurring_invoice_for_company(company_id, actor_name=actor)
        audit_saas("Generated recurring renewal invoice", "billing", "company", company_id, f"INV-{res['record_id']} INR {res['total_inr']}")
        return api_ok({"message": f"Generated recurring invoice INV-{res['record_id']} (INR {res['total_inr']:,.2f}).", "invoice": res}, 201)
    except ValueError as exc:
        return api_error(str(exc), 400)


@api_bp.route("/saas/billing/tax-config", methods=["POST"])
def api_saas_billing_tax_config():
    err = require_role("super_admin")
    if err:
        return err
    ensure_saas_schema()
    body = request.get_json(silent=True) or {}
    from app.services.billing_service import save_tax_config
    try:
        cfg = save_tax_config(body)
        audit_saas("Updated Tax & GST configuration", "billing", "settings", None, f"GST {cfg['gst_rate']}% ({cfg['tax_mode']})")
        return api_ok({"message": "Tax & GST settings saved.", "tax_config": cfg})
    except ValueError as exc:
        return api_error(str(exc), 400)


@api_bp.route("/saas/billing/payment-methods", methods=["POST"])
def api_saas_billing_payment_methods():
    err = require_role("super_admin")
    if err:
        return err
    ensure_saas_schema()
    body = request.get_json(silent=True) or {}
    from app.services.billing_service import save_payment_methods_config
    try:
        cfg = save_payment_methods_config(body)
        audit_saas("Updated supported payment methods", "billing", "settings")
        return api_ok({"message": "Payment methods configuration updated.", "payment_methods": cfg})
    except ValueError as exc:
        return api_error(str(exc), 400)


@api_bp.route("/saas/invoices", methods=["GET", "POST"])
def api_saas_invoices():
    err = require_role("super_admin")
    if err:
        return err
    ensure_saas_schema()
    actor = session.get("user_name") or session.get("name") or "Super Admin"
    from app.services.invoice_service import compute_invoices_dashboard, create_organization_invoice

    if request.method == "POST":
        body = request.get_json(silent=True) or {}
        try:
            cid = int(body["company_id"])
            res = create_organization_invoice(
                cid,
                body.get("plan_price_inr") or body.get("amount") or 0,
                body.get("description") or "Organization Invoice",
                status=body.get("status") or "issued",
                discount_inr=body.get("discount_inr") or 0,
                additional_charges_inr=body.get("additional_charges_inr") or 0,
                apply_gst=bool(body.get("apply_gst", True)),
                gst_rate=body.get("gst_rate") if body.get("gst_rate") not in (None, "") else None,
                due_on=body.get("due_on") or None,
                plan_id=int(body["plan_id"]) if str(body.get("plan_id") or "").isdigit() else None,
                plan_name=body.get("plan_name") or None,
                billing_cycle=body.get("billing_cycle") or None,
                billing_period_start=body.get("billing_period_start") or None,
                billing_period_end=body.get("billing_period_end") or None,
                billing_event_key=body.get("billing_event_key") or None,
                notes=body.get("notes") or None,
                actor_name=actor,
            )
            audit_saas(
                f"Created invoice {res['invoice_number']}",
                "billing",
                "invoice",
                res["id"],
                f"Status={res['status']}, Total INR {res['breakdown']['total_inr']}",
            )
            dash = compute_invoices_dashboard(period=request.args.get("period", "monthly"))
            dash["message"] = f"Invoice {res['invoice_number']} created ({res['status']})."
            dash["invoice"] = res
            return api_ok(dash, 201)
        except (KeyError, ValueError, InvalidOperation, TypeError) as exc:
            return api_error(str(exc) or "Enter valid invoice details.", 400)

    period = request.args.get("period", "monthly")
    if period not in ("monthly", "yearly"):
        period = "monthly"
    dash = compute_invoices_dashboard(period=period)
    dash["plans"] = list_plans()
    return api_ok(dash)


@api_bp.route("/saas/invoices/<int:record_id>", methods=["GET", "PUT"])
def api_saas_invoice_detail(record_id):
    err = require_role("super_admin")
    if err:
        return err
    ensure_saas_schema()
    actor = session.get("user_name") or session.get("name") or "Super Admin"
    from app.services.invoice_service import edit_draft_invoice, get_invoice_full_detail
    if request.method == "PUT":
        body = request.get_json(silent=True) or {}
        try:
            res = edit_draft_invoice(record_id, body, actor_name=actor)
            audit_saas(f"Edited draft invoice #{record_id}", "billing", "invoice", record_id, f"Total INR {res['total_inr']}")
            detail = get_invoice_full_detail(record_id)
            detail["message"] = "Draft invoice updated."
            detail["settings"] = _general_settings_dict()
            return api_ok(detail)
        except (ValueError, InvalidOperation) as exc:
            return api_error(str(exc), 400)
    try:
        detail = get_invoice_full_detail(record_id)
        detail["settings"] = _general_settings_dict()
        return api_ok(detail)
    except ValueError as exc:
        return api_error(str(exc), 404)


@api_bp.route("/saas/invoices/<int:record_id>/action", methods=["POST"])
def api_saas_invoice_action(record_id):
    err = require_role("super_admin")
    if err:
        return err
    ensure_saas_schema()
    body = request.get_json(silent=True) or {}
    action = (body.get("action") or "").strip().lower()
    actor = session.get("user_name") or session.get("name") or "Super Admin"
    from app.services.invoice_service import (
        email_organization_invoice,
        issue_credit_note,
        transition_invoice_status,
    )
    try:
        if action in ("issue", "cancel", "sync_payment_status"):
            res = transition_invoice_status(record_id, action, reason=body.get("reason"), actor_name=actor)
            audit_saas(f"Invoice #{record_id} {action}", "billing", "invoice", record_id, res["message"])
            return api_ok(res)
        elif action == "email":
            res = email_organization_invoice(record_id, recipient_email=body.get("recipient_email"), actor_name=actor)
            audit_saas(f"Emailed invoice #{record_id}", "billing", "invoice", record_id, res["emailed_to"])
            return api_ok(res)
        elif action == "credit_note":
            res = issue_credit_note(
                record_id,
                body.get("amount_inr"),
                body.get("reason") or "",
                note_type=body.get("note_type") or "credit_note",
                actor_name=actor,
            )
            audit_saas(f"Issued credit note {res['credit_note_number']}", "billing", "invoice", record_id, f"INR {res['amount_inr']}")
            return api_ok({"message": f"Credit note {res['credit_note_number']} issued (INR {res['amount_inr']:,.2f}).", "credit_note": res}, 201)
        return api_error("Unsupported invoice action.", 400)
    except (ValueError, InvalidOperation) as exc:
        return api_error(str(exc), 400)


@api_bp.route("/saas/invoices/company-billing-profile/<int:company_id>", methods=["POST"])
def api_saas_company_billing_profile(company_id):
    err = require_role("super_admin")
    if err:
        return err
    ensure_saas_schema()
    body = request.get_json(silent=True) or {}
    from app.models.saas_model import save_company_billing_profile
    if not get_company(company_id):
        return api_error("Organization not found.", 404)
    save_company_billing_profile(
        company_id,
        billing_address=(body.get("billing_address") or "").strip(),
        billing_state=(body.get("billing_state") or "").strip(),
        billing_gstin=(body.get("billing_gstin") or "").strip(),
        billing_email=(body.get("billing_email") or "").strip(),
    )
    audit_saas("Updated organization billing profile", "billing", "company", company_id)
    return api_ok({"message": "Organization billing profile saved."})


@api_bp.route("/saas/revenue-reports", methods=["GET"])
def api_saas_revenue_reports():
    err = require_role("super_admin")
    if err:
        return err
    ensure_saas_schema()
    from app.services.revenue_service import compute_revenue_reports
    granularity = request.args.get("granularity") or request.args.get("period") or "monthly"
    try:
        report = compute_revenue_reports(
            granularity=granularity,
            date_from=request.args.get("date_from") or None,
            date_to=request.args.get("date_to") or None,
            plan_id=request.args.get("plan_id") or None,
            company_id=request.args.get("company_id") or None,
        )
        return api_ok({**report, "rev": get_revenue_analytics()})
    except ValueError as exc:
        return api_error(str(exc), 400)


# ==================== 4. SUPPORT & OPERATIONS ====================

@api_bp.route("/saas/tickets", methods=["GET"])
def api_saas_tickets():
    err = require_role("super_admin")
    if err:
        return err
    ensure_saas_schema()
    all_tickets = list_platform_tickets()
    for t in all_tickets:
        t["sla_info"] = evaluate_sla_status(t)
    return api_ok({"tickets": all_tickets, "companies": list_companies()})


@api_bp.route("/saas/tickets/<int:ticket_id>", methods=["GET", "POST", "PUT"])
def api_saas_ticket_detail(ticket_id):
    err = require_role("super_admin")
    if err:
        return err
    ensure_saas_schema()
    if request.method in ("POST", "PUT"):
        body = request.get_json(silent=True) or {}
        action = body.get("action", "update")
        if action == "comment":
            msg = (body.get("message") or "").strip()
            note_type = body.get("type", "public")
            if msg:
                add_platform_ticket_comment(ticket_id, session.get("name") or "Super Admin", msg, note_type)
                audit_saas("Posted ticket reply", "support", "ticket", ticket_id)
                return api_ok({"message": "Reply posted."})
            return api_error("Reply message is required.", 400)
        status = body.get("status", "Open")
        priority = body.get("priority", "Medium")
        tech = int(body["assigned_to"]) if str(body.get("assigned_to") or "").isdigit() else None
        update_platform_ticket(ticket_id, status, priority, tech)
        audit_saas("Updated support ticket", "support", "ticket", ticket_id, f"Status={status}, Priority={priority}")
        return api_ok({"message": "Ticket updated."})

    ticket, comments = get_platform_ticket_detail(ticket_id)
    if not ticket:
        return api_error("Ticket not found.", 404)
    return api_ok({
        "ticket": ticket,
        "comments": comments,
        "technicians": [u for u in list_platform_users() if u.get("role") == "technician"],
        "sla_info": evaluate_sla_status(ticket),
    })


@api_bp.route("/saas/system-health", methods=["GET"])
def api_saas_system_health():
    err = require_role("super_admin")
    if err:
        return err
    ensure_saas_schema()
    return api_ok({"health": get_system_health()})


@api_bp.route("/saas/ai-monitoring", methods=["GET"])
def api_saas_ai_monitoring():
    err = require_role("super_admin")
    if err:
        return err
    ensure_saas_schema()
    return api_ok({"report": get_ai_monitoring_report()})


@api_bp.route("/saas/audit-logs", methods=["GET"])
def api_saas_audit_logs():
    err = require_role("super_admin")
    if err:
        return err
    ensure_saas_schema()
    cat = (request.args.get("category") or "").strip() or None
    return api_ok({"logs": list_audit_logs(category=cat, limit=300), "selected_category": cat or ""})


@api_bp.route("/saas/notifications", methods=["GET", "POST"])
def api_saas_notifications():
    err = require_role("super_admin")
    if err:
        return err
    ensure_saas_schema()
    if request.method == "POST":
        body = request.get_json(silent=True) or {}
        title = (body.get("title") or "").strip()
        message = (body.get("message") or "").strip()
        if not title or not message:
            return api_error("Title and message are required.", 400)
        cid = int(body["company_id"]) if str(body.get("company_id") or "").isdigit() else None
        create_notification(cid, title, message, body.get("category", "update"), session.get("name"))
        audit_saas("Sent platform notification", "notification", "company", cid or "all", title)
        return api_ok({"message": "Notification sent.", "notifications": list_notifications()}, 201)
    return api_ok({"notifications": list_notifications(), "companies": list_companies()})


@api_bp.route("/saas/notifications/<int:notif_id>", methods=["DELETE"])
def api_saas_notification_delete(notif_id):
    err = require_role("super_admin")
    if err:
        return err
    delete_notification(notif_id)
    audit_saas("Deleted notification", "notification", "notification", notif_id)
    return api_ok({"message": "Notification deleted."})


# ==================== 5. ANALYTICS & REPORTS ====================

@api_bp.route("/saas/analytics", methods=["GET"])
def api_saas_analytics():
    err = require_role("super_admin")
    if err:
        return err
    ensure_saas_schema()
    return api_ok({
        "cross": get_cross_org_analytics(),
        "rev": get_revenue_analytics(),
        "users": list_platform_users(),
        "ai_report": get_ai_monitoring_report(),
    })


# ==================== 6. ADMINISTRATION ====================

@api_bp.route("/saas/settings", methods=["GET", "POST"])
def api_saas_settings():
    err = require_role("super_admin")
    if err:
        return err
    ensure_saas_schema()
    if request.method == "POST":
        body = request.get_json(silent=True) or {}
        platform_setting("platform_name", (body.get("platform_name") or "").strip())
        platform_setting("support_email", (body.get("support_email") or "").strip())
        platform_setting("default_currency", "INR")
        platform_setting("platform_timezone", (body.get("timezone") or "UTC").strip())
        platform_setting("platform_logo_url", (body.get("logo_url") or "").strip())
        platform_setting("maintenance_mode", "1" if body.get("maintenance_mode") else "0")
        audit_saas("Updated general platform settings", "config")
        return api_ok({"message": "Platform settings saved.", "settings": _general_settings_dict()})
    return api_ok({"settings": _general_settings_dict()})


@api_bp.route("/saas/email-settings", methods=["GET", "POST"])
def api_saas_email_settings():
    err = require_role("super_admin")
    if err:
        return err
    ensure_saas_schema()
    if request.method == "POST":
        body = request.get_json(silent=True) or {}
        cfg = {k: str(body.get(k, "")).strip() for k in DEFAULT_EMAIL_CONFIG}
        save_setting_json("email_configuration", cfg)
        audit_saas("Updated email templates and configuration", "config")
        return api_ok({"message": "Email configuration saved.", "email_cfg": cfg})
    cfg = {**DEFAULT_EMAIL_CONFIG, **get_setting_json("email_configuration", {})}
    return api_ok({"email_cfg": cfg})


@api_bp.route("/saas/security-settings", methods=["GET", "POST"])
def api_saas_security_settings():
    err = require_role("super_admin")
    if err:
        return err
    ensure_saas_schema()
    if request.method == "POST":
        body = request.get_json(silent=True) or {}
        policy = {
            "min_password_length": max(6, min(32, int(body.get("min_password_length") or 8))),
            "require_number": bool(body.get("require_number")),
            "require_special": bool(body.get("require_special")),
            "session_timeout_minutes": max(15, int(body.get("session_timeout_minutes") or 120)),
            "impersonation_timeout_minutes": max(5, min(240, int(body.get("impersonation_timeout_minutes") or 30))),
            "max_login_attempts": max(3, int(body.get("max_login_attempts") or 5)),
            "enforce_domain_signup": bool(body.get("enforce_domain_signup")),
            "maintenance_mode": bool(body.get("maintenance_mode")),
        }
        save_setting_json("security_policy", policy)
        platform_setting("maintenance_mode", "1" if policy["maintenance_mode"] else "0")
        audit_saas("Updated security policy", "security", details=str(policy))
        return api_ok({"message": "Security settings saved.", "policy": policy})
    return api_ok({"policy": {**DEFAULT_SECURITY_POLICY, **get_setting_json("security_policy", {})}})


@api_bp.route("/saas/backups", methods=["GET", "POST"])
def api_saas_backups():
    err = require_role("super_admin")
    if err:
        return err
    ensure_saas_schema()
    if request.method == "POST":
        body = request.get_json(silent=True) or {}
        if body.get("action") == "retention":
            days = max(1, int(body.get("retention_days") or 30))
            platform_setting("backup_retention_days", str(days))
            audit_saas("Updated backup retention policy", "backup", details=f"{days} days")
            return api_ok({"message": "Retention policy saved.", "retention_days": str(days)})
        filename = create_backup_snapshot(session.get("name") or "Super Admin")
        audit_saas("Created database backup snapshot", "backup", "file", filename)
        return api_ok({"message": f"Backup snapshot {filename} created.", "backups": list_backups()}, 201)
    return api_ok({"backups": list_backups(), "retention_days": platform_setting("backup_retention_days") or "30"})


@api_bp.route("/saas/backups/<filename>", methods=["DELETE"])
def api_saas_delete_backup(filename):
    err = require_role("super_admin")
    if err:
        return err
    if delete_backup(filename):
        audit_saas("Deleted backup snapshot", "backup", "file", os.path.basename(filename))
        return api_ok({"message": "Backup deleted."})
    return api_error("Backup file not found.", 404)


@api_bp.route("/saas/help-support", methods=["GET", "POST"])
def api_saas_help_support():
    err = require_role("super_admin")
    if err:
        return err
    ensure_saas_schema()
    help_cfg = {**DEFAULT_HELP_DOCS, **get_setting_json("help_support_docs", {})}
    if request.method == "POST":
        body = request.get_json(silent=True) or {}
        action = body.get("action", "contact")
        if action == "add_faq":
            q = (body.get("question") or "").strip()
            a = (body.get("answer") or "").strip()
            if not q or not a:
                return api_error("Question and answer are required.", 400)
            faqs = list(help_cfg.get("faqs", []))
            faqs.append({"q": q, "a": a})
            help_cfg["faqs"] = faqs
            save_setting_json("help_support_docs", help_cfg)
            audit_saas("Added Help FAQ entry", "config", details=q)
            return api_ok({"message": "FAQ added.", "help_cfg": help_cfg}, 201)
        elif action == "delete_faq":
            idx = body.get("faq_index")
            faqs = list(help_cfg.get("faqs", []))
            if idx is None or not (0 <= int(idx) < len(faqs)):
                return api_error("Invalid FAQ index.", 400)
            faqs.pop(int(idx))
            help_cfg["faqs"] = faqs
            save_setting_json("help_support_docs", help_cfg)
            return api_ok({"message": "FAQ removed.", "help_cfg": help_cfg})
        else:
            help_cfg["support_phone"] = (body.get("support_phone") or "").strip()
            help_cfg["support_hours"] = (body.get("support_hours") or "").strip()
            help_cfg["docs_url"] = (body.get("docs_url") or "").strip()
            save_setting_json("help_support_docs", help_cfg)
            audit_saas("Updated Help & Support configuration", "config")
            return api_ok({"message": "Help & Support settings saved.", "help_cfg": help_cfg})
    return api_ok({"help_cfg": help_cfg})

"""Shared helpers, auth/RBAC/feature guards, and JSON serialization for REST API routes."""
from datetime import date, datetime
from decimal import Decimal
from flask import Blueprint, jsonify, request, session
from app.models.saas_model import log_saas_event
from app.models.user_model import get_user_by_id
from app.services.feature_service import check_feature_access
from app.services.rbac_service import has_permission

api_bp = Blueprint("api", __name__, url_prefix="/api")


def json_safe(obj):
    if isinstance(obj, dict):
        return {k: json_safe(v) for k, v in obj.items()}
    if isinstance(obj, (list, tuple)):
        return [json_safe(v) for v in obj]
    if isinstance(obj, (datetime, date)):
        return obj.isoformat()
    if isinstance(obj, Decimal):
        return float(obj)
    return obj


def api_ok(payload=None, status=200):
    data = json_safe(payload if payload is not None else {"ok": True})
    return jsonify(data), status


def api_error(message, status=400, **extra):
    payload = {"error": message, **extra}
    return jsonify(json_safe(payload)), status


def require_auth():
    if not session.get("user_id"):
        return api_error("Authentication required.", 401)
    return None


def require_role(*roles):
    auth_err = require_auth()
    if auth_err:
        return auth_err
    current = (session.get("role") or "").lower()
    allowed = {r.lower() for r in roles}
    if current not in allowed:
        return api_error("You do not have access to this workspace.", 403)
    if current != "super_admin" and not session.get("company_id"):
        return api_error("Workspace organization is unavailable.", 403)
    return None


def enforce_feature(feature_key, feature_name, track=True):
    access = check_feature_access(feature_key, session.get("company_id"), track=track)
    if not access.get("allowed"):
        return api_error(
            access.get("reason") or f"{feature_name} is disabled.",
            403,
            code=access.get("code") or "feature_disabled",
            feature_name=feature_name,
        )
    return None


def enforce_perm(module_key, action="view"):
    if not has_permission(module_key, action):
        return api_error(
            f"You do not have permission to {action} ({module_key}).",
            403,
            code="permission_denied",
            module_key=module_key,
            action=action,
        )
    return None


def audit_saas(action, category="admin", target_type=None, target_id=None, details=None):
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

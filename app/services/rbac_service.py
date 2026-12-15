"""Granular Role-Based Access Control (RBAC) Matrix & Backend Permission Enforcement."""

from flask import has_request_context, jsonify, render_template, request, session

GRANULAR_ACTIONS = ["view", "create", "edit", "delete", "approve", "export", "manage"]

PERMISSION_MODULES = [
    {"key": "tickets.core", "module": "Tickets", "submodule": "Core Ticket Queue & Lifecycle"},
    {"key": "tickets.comments", "module": "Tickets", "submodule": "Public Replies & Internal Notes"},
    {"key": "tickets.attachments", "module": "Tickets", "submodule": "File Attachments & Downloads"},
    {"key": "tickets.ai", "module": "AI & Automation", "submodule": "AI Classification & Insights"},
    {"key": "chatbot.assistant", "module": "AI & Automation", "submodule": "AI Support Chatbot"},
    {"key": "automation.workflows", "module": "AI & Automation", "submodule": "Workflow Automation Rules"},
    {"key": "kb.articles", "module": "Knowledge Base", "submodule": "Articles & Troubleshooting"},
    {"key": "sla.rules", "module": "SLA & Operations", "submodule": "SLA Policies & Escalation"},
    {"key": "reports.analytics", "module": "Analytics", "submodule": "Dashboards, Reports & Exports"},
    {"key": "users.directory", "module": "Organization Admin", "submodule": "Users & Team Roster"},
    {"key": "roles.access", "module": "Organization Admin", "submodule": "Roles & Permissions"},
    {"key": "platform.orgs", "module": "SaaS Control Plane", "submodule": "Organizations & Subscriptions"},
    {"key": "platform.billing", "module": "SaaS Control Plane", "submodule": "Plans, Billing & Invoices"},
    {"key": "platform.system", "module": "SaaS Control Plane", "submodule": "Feature Config, Health & Backups"},
]

PREDEFINED_DEFAULTS = {
    "super_admin": {m["key"]: {a: True for a in GRANULAR_ACTIONS} for m in PERMISSION_MODULES},
    "company_admin": {
        "tickets.core": {"view": True, "create": True, "edit": True, "delete": True, "approve": True, "export": True, "manage": True},
        "tickets.comments": {"view": True, "create": True, "edit": True, "delete": False, "approve": False, "export": False, "manage": True},
        "tickets.attachments": {"view": True, "create": True, "edit": False, "delete": True, "approve": False, "export": False, "manage": True},
        "tickets.ai": {"view": True, "create": False, "edit": False, "delete": False, "approve": False, "export": False, "manage": True},
        "chatbot.assistant": {"view": False, "create": False, "edit": False, "delete": False, "approve": False, "export": False, "manage": False},
        "automation.workflows": {"view": True, "create": True, "edit": True, "delete": True, "approve": False, "export": False, "manage": True},
        "kb.articles": {"view": True, "create": True, "edit": True, "delete": True, "approve": True, "export": False, "manage": True},
        "sla.rules": {"view": True, "create": True, "edit": True, "delete": False, "approve": False, "export": False, "manage": True},
        "reports.analytics": {"view": True, "create": False, "edit": False, "delete": False, "approve": False, "export": True, "manage": True},
        "users.directory": {"view": True, "create": True, "edit": True, "delete": True, "approve": True, "export": True, "manage": True},
        "roles.access": {"view": True, "create": True, "edit": True, "delete": True, "approve": False, "export": False, "manage": True},
        "platform.orgs": {a: False for a in GRANULAR_ACTIONS},
        "platform.billing": {a: False for a in GRANULAR_ACTIONS},
        "platform.system": {a: False for a in GRANULAR_ACTIONS},
    },
    "technician": {
        "tickets.core": {"view": True, "create": False, "edit": True, "delete": False, "approve": True, "export": True, "manage": False},
        "tickets.comments": {"view": True, "create": True, "edit": False, "delete": False, "approve": False, "export": False, "manage": False},
        "tickets.attachments": {"view": True, "create": False, "edit": False, "delete": False, "approve": False, "export": False, "manage": False},
        "tickets.ai": {"view": True, "create": False, "edit": False, "delete": False, "approve": False, "export": False, "manage": False},
        "chatbot.assistant": {a: False for a in GRANULAR_ACTIONS},
        "automation.workflows": {a: False for a in GRANULAR_ACTIONS},
        "kb.articles": {"view": True, "create": False, "edit": False, "delete": False, "approve": False, "export": False, "manage": False},
        "sla.rules": {"view": True, "create": False, "edit": False, "delete": False, "approve": False, "export": False, "manage": False},
        "reports.analytics": {"view": True, "create": False, "edit": False, "delete": False, "approve": False, "export": True, "manage": False},
        "users.directory": {a: False for a in GRANULAR_ACTIONS},
        "roles.access": {a: False for a in GRANULAR_ACTIONS},
        "platform.orgs": {a: False for a in GRANULAR_ACTIONS},
        "platform.billing": {a: False for a in GRANULAR_ACTIONS},
        "platform.system": {a: False for a in GRANULAR_ACTIONS},
    },
    "user": {
        "tickets.core": {"view": True, "create": True, "edit": False, "delete": True, "approve": False, "export": False, "manage": False},
        "tickets.comments": {"view": True, "create": True, "edit": False, "delete": False, "approve": False, "export": False, "manage": False},
        "tickets.attachments": {"view": True, "create": True, "edit": False, "delete": False, "approve": False, "export": False, "manage": False},
        "tickets.ai": {"view": True, "create": False, "edit": False, "delete": False, "approve": False, "export": False, "manage": False},
        "chatbot.assistant": {"view": True, "create": True, "edit": False, "delete": False, "approve": False, "export": False, "manage": False},
        "automation.workflows": {a: False for a in GRANULAR_ACTIONS},
        "kb.articles": {"view": True, "create": False, "edit": False, "delete": False, "approve": False, "export": False, "manage": False},
        "sla.rules": {a: False for a in GRANULAR_ACTIONS},
        "reports.analytics": {a: False for a in GRANULAR_ACTIONS},
        "users.directory": {a: False for a in GRANULAR_ACTIONS},
        "roles.access": {a: False for a in GRANULAR_ACTIONS},
        "platform.orgs": {a: False for a in GRANULAR_ACTIONS},
        "platform.billing": {a: False for a in GRANULAR_ACTIONS},
        "platform.system": {a: False for a in GRANULAR_ACTIONS},
    },
}


def seed_default_role_permissions_rows():
    rows = []
    for rkey, mods in PREDEFINED_DEFAULTS.items():
        for mkey, acts in mods.items():
            rows.append((
                rkey,
                mkey,
                int(bool(acts.get("view"))),
                int(bool(acts.get("create"))),
                int(bool(acts.get("edit"))),
                int(bool(acts.get("delete"))),
                int(bool(acts.get("approve"))),
                int(bool(acts.get("export"))),
                int(bool(acts.get("manage"))),
            ))
    return rows


def _normalize_role_key(role, custom_role_key=None):
    if custom_role_key:
        return str(custom_role_key).strip().lower()
    raw = (role or "user").strip().lower()
    return "company_admin" if raw == "admin" else raw


def get_effective_permissions(role=None, custom_role_key=None, company_id=None):
    """Fetch effective permission matrix for current or provided role safely."""
    if role is None and has_request_context():
        role = session.get("role")
    if custom_role_key is None and has_request_context():
        custom_role_key = session.get("custom_role_key")
    if company_id is None and has_request_context():
        company_id = session.get("company_id")

    norm_base = _normalize_role_key(role)
    if norm_base == "super_admin":
        return PREDEFINED_DEFAULTS["super_admin"]

    eff_key = _normalize_role_key(role, custom_role_key)
    try:
        from app.models.saas_model import ensure_saas_schema, get_role, get_role_permissions
        ensure_saas_schema()
        role_row = get_role(eff_key)
        if not role_row:
            eff_key = norm_base
            role_row = get_role(eff_key)
        if role_row:
            if not role_row.get("is_active", 1):
                return {m["key"]: {a: False for a in GRANULAR_ACTIONS} for m in PERMISSION_MODULES}
            if role_row.get("company_id") is not None and company_id and role_row.get("company_id") != company_id:
                eff_key = norm_base
            db_perms = get_role_permissions(eff_key)
            if db_perms:
                fallback = PREDEFINED_DEFAULTS.get(norm_base, PREDEFINED_DEFAULTS["user"])
                return {m["key"]: db_perms.get(m["key"], fallback.get(m["key"], {a: False for a in GRANULAR_ACTIONS})) for m in PERMISSION_MODULES}
    except Exception:
        pass
    return PREDEFINED_DEFAULTS.get(norm_base, PREDEFINED_DEFAULTS["user"])


def has_permission(module_key, action="view", role=None, custom_role_key=None, company_id=None):
    if action not in GRANULAR_ACTIONS:
        return False
    matrix = get_effective_permissions(role=role, custom_role_key=custom_role_key, company_id=company_id)
    return bool(matrix.get(module_key, {}).get(action, False))


def deny_permission(module_key, action="view", is_api=False):
    label = next((f"{m['module']} · {m['submodule']}" for m in PERMISSION_MODULES if m["key"] == module_key), module_key)
    msg = f"Permission denied: your assigned role does not allow '{action}' access on {label}."
    if is_api or (has_request_context() and "/api/" in request.path):
        return jsonify({"error": msg}), 403
    return render_template("feature_blocked.html", feature_name=label, reason=msg, code="permission_denied"), 403

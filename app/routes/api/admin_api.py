"""REST API endpoints for Company Admin console."""
from flask import request, session
from werkzeug.security import generate_password_hash

from app.models.automation_model import get_rules, save_rules
from app.models.saas_model import (
    add_category,
    add_department,
    assign_user_role,
    create_invitation,
    deactivate_category,
    deactivate_department,
    delete_role,
    ensure_saas_schema,
    ensure_within_plan,
    get_company,
    get_role,
    get_role_permissions,
    list_categories,
    list_departments,
    list_invitations,
    list_roles,
    log_saas_event,
    revoke_invitation,
    save_role,
    save_role_permissions,
    update_company,
    update_company_user_status,
)
from app.models.sla_model import get_sla_rules
from app.models.ticket_model import (
    add_comment,
    bulk_update_tickets_status,
    get_all_tickets,
    get_ticket_by_id,
    get_ticket_comments,
    update_ticket_status,
)
from app.models.user_model import create_user, delete_user, get_all_users, get_connection, get_user_by_email, update_user
from app.services.feature_service import get_feature_config
from app.services.itsm_analytics_service import (
    classify_ticket_text,
    compute_dashboard_metrics,
    detect_urgency_signal,
    evaluate_sla_status,
    recommend_technicians,
)
from app.services.rbac_service import GRANULAR_ACTIONS, PERMISSION_MODULES, PREDEFINED_DEFAULTS

from .common import api_bp, api_error, api_ok, enforce_feature, enforce_perm, require_role


@api_bp.route("/admin/dashboard", methods=["GET"])
def api_admin_dashboard():
    err = require_role("admin", "company_admin")
    if err:
        return err
    tickets = get_all_tickets()
    users = get_all_users()
    metrics = compute_dashboard_metrics(tickets, users)
    for t in tickets:
        t["sla_info"] = evaluate_sla_status(t)
    return api_ok({
        "tickets": tickets[:50],
        "metrics": metrics,
        "total": metrics["total"],
        "open_tickets": metrics["open_tickets"],
        "resolved": metrics["resolved"],
        "sla_breach": metrics["overdue_count"],
        "total_tech": metrics["total_tech"],
        "available_tech": metrics["available_tech"],
        "category_count": metrics["category_count"],
    })


@api_bp.route("/admin/tickets", methods=["GET"])
def api_admin_tickets():
    err = require_role("admin", "company_admin")
    if err:
        return err
    perm_err = enforce_perm("tickets.core", "view")
    if perm_err:
        return perm_err
    feat_err = enforce_feature("ticket_management", "Ticket Management", track=True)
    if feat_err:
        return feat_err

    tickets = get_all_tickets()
    for t in tickets:
        t["sla_info"] = evaluate_sla_status(t)
    categories = sorted({t["category"] for t in tickets if t.get("category")})
    return api_ok({"tickets": tickets, "categories": categories})


@api_bp.route("/admin/tickets/bulk", methods=["POST"])
def api_admin_bulk_tickets():
    err = require_role("admin", "company_admin")
    if err:
        return err
    perm_err = enforce_perm("tickets.core", "edit")
    if perm_err:
        return perm_err

    body = request.get_json(silent=True) or {}
    ticket_ids = [int(i) for i in (body.get("ticket_ids") or []) if str(i).isdigit()]
    new_status = body.get("status")
    if new_status not in ("Open", "In Progress", "Pending", "Resolved", "Closed"):
        return api_error("Choose a valid ticket status.", 400)
    if not ticket_ids:
        return api_error("Select at least one ticket.", 400)
    bulk_update_tickets_status(ticket_ids, new_status)
    return api_ok({"message": f"Updated {len(ticket_ids)} ticket(s) to {new_status}."})


@api_bp.route("/admin/ticket/<int:ticket_id>", methods=["GET", "PUT"])
def api_admin_ticket_detail(ticket_id):
    err = require_role("admin", "company_admin")
    if err:
        return err

    if request.method == "PUT":
        perm_err = enforce_perm("tickets.core", "edit")
        if perm_err:
            return perm_err
        if not get_ticket_by_id(ticket_id):
            return api_error("Ticket not found", 404)
        body = request.get_json(silent=True) or {}
        status = body.get("status")
        technician = body.get("technician")
        priority = body.get("priority")
        if status not in ("Open", "In Progress", "Pending", "Resolved", "Closed"):
            return api_error("Choose a valid ticket status.", 400)
        if priority not in (None, "", "Low", "Medium", "High", "Critical"):
            return api_error("Choose a valid ticket priority.", 400)
        try:
            technician = int(technician) if technician not in (None, "", "dinesh") else None
        except Exception:
            technician = None
        update_ticket_status(ticket_id, status, technician, priority=priority)
        return api_ok({"message": "Ticket updated successfully."})

    perm_err = enforce_perm("tickets.core", "view")
    if perm_err:
        return perm_err
    ticket = get_ticket_by_id(ticket_id)
    if not ticket:
        return api_error("Ticket not found", 404)

    comments = get_ticket_comments(ticket_id)
    users = get_all_users()
    technicians = [u for u in users if u["role"] == "technician"]
    all_tickets = get_all_tickets()
    return api_ok({
        "ticket": ticket,
        "comments": comments,
        "technicians": technicians,
        "sla_info": evaluate_sla_status(ticket),
        "urgency": detect_urgency_signal(ticket),
        "ai_analysis": classify_ticket_text(f"{ticket.get('title', '')} {ticket.get('description', '')}"),
        "recommended_agents": recommend_technicians(ticket, technicians, all_tickets),
    })


@api_bp.route("/admin/ticket/<int:ticket_id>/comment", methods=["POST"])
def api_admin_ticket_comment(ticket_id):
    err = require_role("admin", "company_admin")
    if err:
        return err
    perm_err = enforce_perm("tickets.comments", "create")
    if perm_err:
        return perm_err
    if not get_ticket_by_id(ticket_id):
        return api_error("Ticket not found", 404)
    body = request.get_json(silent=True) or {}
    message = (body.get("message") or "").strip()
    note_type = body.get("type") or "admin"
    if not message:
        return api_error("Comment message is required.", 400)
    add_comment(ticket_id, session["name"], message, note_type)
    return api_ok({"message": "Note added.", "comments": get_ticket_comments(ticket_id)}, 201)


@api_bp.route("/admin/ai-insights", methods=["GET"])
def api_admin_ai_insights():
    err = require_role("admin", "company_admin")
    if err:
        return err
    perm_err = enforce_perm("tickets.ai", "view")
    if perm_err:
        return perm_err
    feat_err = enforce_feature("ai_triage", "AI Ticket Classification & Insights", track=True)
    if feat_err:
        return feat_err

    tickets = get_all_tickets()
    users = get_all_users()
    metrics = compute_dashboard_metrics(tickets, users)
    flagged_tickets = []
    for t in tickets[:30]:
        sig = detect_urgency_signal(t)
        if sig["level"] in ("danger", "warning"):
            t_copy = dict(t)
            t_copy["urgency"] = sig
            flagged_tickets.append(t_copy)
    return api_ok({
        "metrics": metrics,
        "flagged_tickets": flagged_tickets[:8],
        "technicians": [u for u in users if u["role"] == "technician"],
    })


@api_bp.route("/admin/reports", methods=["GET"])
def api_admin_reports():
    err = require_role("admin", "company_admin")
    if err:
        return err
    perm_err = enforce_perm("reports.analytics", "view")
    if perm_err:
        return perm_err
    feat_err = enforce_feature("reports_export", "Analytics & Reports", track=True)
    if feat_err:
        return feat_err
    tickets = get_all_tickets()
    users = get_all_users()
    metrics = compute_dashboard_metrics(tickets, users)
    return api_ok({
        "total": metrics["total"],
        "open_tickets": metrics["open_tickets"],
        "resolved": metrics["resolved"],
        "metrics": metrics,
    })


@api_bp.route("/admin/automation", methods=["GET", "POST"])
def api_admin_automation():
    err = require_role("admin", "company_admin")
    if err:
        return err
    perm_err = enforce_perm("automation.workflows", "manage")
    if perm_err:
        return perm_err
    feat_err = enforce_feature("automation_rules", "Workflow Automation", track=True)
    if feat_err:
        return feat_err

    if request.method == "POST":
        body = request.get_json(silent=True) or {}
        data = {
            "assignment": body.get("assignment"),
            "auto_close": body.get("auto_close"),
            "notify_technician": 1 if body.get("notify_technician") else 0,
            "notify_user": 1 if body.get("notify_user") else 0,
        }
        save_rules(data)
        return api_ok({"message": "Automation rules saved.", "rules": get_rules()})

    return api_ok({"rules": get_rules()})


@api_bp.route("/admin/settings", methods=["GET"])
def api_admin_settings():
    err = require_role("admin", "company_admin")
    if err:
        return err
    perm_err = enforce_perm("users.directory", "view")
    if perm_err:
        return perm_err

    ensure_saas_schema()
    cid = session.get("company_id")
    users = get_all_users()
    sla_rules = get_sla_rules()
    org_roles = [r for r in list_roles(company_id=cid, include_global=True) if r["role_key"] != "super_admin"]
    org_perm_modules = [m for m in PERMISSION_MODULES if not m["key"].startswith("platform.")]
    role_matrices = {r["role_key"]: get_role_permissions(r["role_key"]) for r in org_roles}
    return api_ok({
        "users": users,
        "sla_rules": sla_rules,
        "categories": list_categories(cid, include_inactive=True),
        "departments": list_departments(cid, include_inactive=True),
        "invitations": list_invitations(cid),
        "org_roles": org_roles,
        "org_perm_modules": org_perm_modules,
        "role_matrices": role_matrices,
        "actions": GRANULAR_ACTIONS,
    })


@api_bp.route("/admin/users", methods=["POST"])
def api_admin_add_user():
    err = require_role("admin", "company_admin")
    if err:
        return err
    perm_err = enforce_perm("users.directory", "create")
    if perm_err:
        return perm_err

    body = request.get_json(silent=True) or {}
    name = (body.get("name") or "").strip()
    email = (body.get("email") or "").strip()
    password = body.get("password") or ""
    role = (body.get("role") or "user").strip().lower()
    team = body.get("team")
    department = (body.get("department") or "").strip() or None

    if not name or not email or not password:
        return api_error("Name, email, and password are required.", 400)
    if role == "super_admin":
        return api_error("Super Admin role cannot be assigned at organization level.", 400)
    if get_user_by_email(email):
        return api_error("Email already exists.", 409)
    try:
        ensure_within_plan(session.get("company_id"), "seats")
        if role in ("user", "technician"):
            ensure_within_plan(session.get("company_id"), "employees" if role == "user" else "technicians")
    except ValueError as exc:
        return api_error(str(exc), 400)

    sec_cfg = get_feature_config("security_organization")
    min_pw = max(6, int(sec_cfg.get("min_password_length") or 6))
    if len(password) < min_pw:
        return api_error(f"Password must be at least {min_pw} characters.", 400)

    create_user(
        name,
        email,
        generate_password_hash(password),
        role,
        team,
        company_id=session.get("company_id"),
        department=department,
    )
    return api_ok({"message": "User added successfully!"}, 201)


@api_bp.route("/admin/users/<int:user_id>", methods=["PUT", "DELETE"])
def api_admin_manage_user(user_id):
    err = require_role("admin", "company_admin")
    if err:
        return err
    if request.method == "DELETE":
        perm_err = enforce_perm("users.directory", "delete")
        if perm_err:
            return perm_err
        delete_user(user_id)
        return api_ok({"message": "User deleted."})

    perm_err = enforce_perm("users.directory", "edit")
    if perm_err:
        return perm_err
    body = request.get_json(silent=True) or {}
    name = (body.get("name") or "").strip()
    email = (body.get("email") or "").strip()
    department = body.get("department")
    team = body.get("team")
    if not name or not email:
        return api_error("Name and email are required.", 400)
    update_user(user_id, name, email, department=department, team=team)
    return api_ok({"message": "User updated."})


@api_bp.route("/admin/users/<int:user_id>/approve", methods=["POST"])
def api_admin_approve_user(user_id):
    err = require_role("admin", "company_admin")
    if err:
        return err
    perm_err = enforce_perm("users.directory", "edit")
    if perm_err:
        return perm_err
    cid = session.get("company_id")
    try:
        usr = update_company_user_status(cid, user_id, "active")
        log_saas_event(
            session.get("user_id"), session.get("name"), None,
            f"Organization Admin approved user #{user_id} ({usr.get('email')})",
            category="security", target_type="user", target_id=user_id, details=f"org={cid}",
        )
        return api_ok({"message": f"Approved {usr.get('name') or 'user'} for workspace access."})
    except ValueError as exc:
        return api_error(str(exc), 400)


@api_bp.route("/admin/users/<int:user_id>/reject", methods=["POST"])
def api_admin_reject_user(user_id):
    err = require_role("admin", "company_admin")
    if err:
        return err
    perm_err = enforce_perm("users.directory", "edit")
    if perm_err:
        return perm_err
    cid = session.get("company_id")
    try:
        usr = update_company_user_status(cid, user_id, "rejected")
        log_saas_event(
            session.get("user_id"), session.get("name"), None,
            f"Organization Admin rejected user #{user_id} ({usr.get('email')})",
            category="security", target_type="user", target_id=user_id, details=f"org={cid}",
        )
        return api_ok({"message": f"Declined registration for {usr.get('name') or 'user'}."})
    except ValueError as exc:
        return api_error(str(exc), 400)


@api_bp.route("/admin/users/<int:user_id>/status", methods=["POST"])
def api_admin_user_status(user_id):
    err = require_role("admin", "company_admin")
    if err:
        return err
    perm_err = enforce_perm("users.directory", "edit")
    if perm_err:
        return perm_err
    if user_id == session.get("user_id"):
        return api_error("You cannot suspend your own active admin account.", 400)
    status = ((request.get_json(silent=True) or {}).get("status") or "").strip().lower()
    if status not in ("active", "suspended"):
        return api_error("Status must be 'active' or 'suspended'.", 400)
    cid = session.get("company_id")
    try:
        usr = update_company_user_status(cid, user_id, status)
        log_saas_event(
            session.get("user_id"), session.get("name"), None,
            f"Organization Admin set user #{user_id} status to {status}",
            category="security", target_type="user", target_id=user_id, details=f"org={cid}",
        )
        return api_ok({"message": f"{usr.get('name') or 'User'} marked as {status}."})
    except ValueError as exc:
        return api_error(str(exc), 400)


@api_bp.route("/admin/invitations", methods=["GET", "POST"])
def api_admin_invitations():
    err = require_role("admin", "company_admin")
    if err:
        return err
    ensure_saas_schema()
    cid = session.get("company_id")
    if request.method == "POST":
        perm_err = enforce_perm("users.directory", "create")
        if perm_err:
            return perm_err
        body = request.get_json(silent=True) or {}
        email = (body.get("email") or "").strip().lower() or None
        role = (body.get("role") or "user").strip().lower()
        team = (body.get("team") or "").strip() or None
        department = (body.get("department") or "").strip() or None
        try:
            inv = create_invitation(
                cid,
                email=email,
                role=role,
                team=team,
                department=department,
                invited_by=session.get("user_id"),
            )
            return api_ok({
                "message": "Organization invitation created.",
                "invitation": inv,
                "invitations": list_invitations(cid),
            }, 201)
        except ValueError as exc:
            return api_error(str(exc), 400)
    return api_ok({"invitations": list_invitations(cid)})


@api_bp.route("/admin/invitations/<int:invite_id>", methods=["DELETE"])
def api_admin_revoke_invitation(invite_id):
    err = require_role("admin", "company_admin")
    if err:
        return err
    perm_err = enforce_perm("users.directory", "delete")
    if perm_err:
        return perm_err
    ensure_saas_schema()
    cid = session.get("company_id")
    if not revoke_invitation(cid, invite_id):
        return api_error("Pending invitation not found.", 404)
    return api_ok({"message": "Invitation revoked.", "invitations": list_invitations(cid)})


@api_bp.route("/admin/departments", methods=["GET", "POST"])
def api_admin_departments():
    err = require_role("admin", "company_admin")
    if err:
        return err
    ensure_saas_schema()
    cid = session.get("company_id")
    if request.method == "POST":
        body = request.get_json(silent=True) or {}
        name = (body.get("name") or "").strip()
        description = (body.get("description") or "").strip()
        try:
            add_department(cid, name, description)
            return api_ok({
                "message": "Department added.",
                "departments": list_departments(cid, include_inactive=True),
            }, 201)
        except ValueError as exc:
            return api_error(str(exc), 400)
    return api_ok({"departments": list_departments(cid, include_inactive=True)})


@api_bp.route("/admin/departments/<int:dept_id>/deactivate", methods=["POST"])
def api_admin_deactivate_department(dept_id):
    err = require_role("admin", "company_admin")
    if err:
        return err
    ensure_saas_schema()
    cid = session.get("company_id")
    deactivate_department(cid, dept_id)
    return api_ok({
        "message": "Department deactivated.",
        "departments": list_departments(cid, include_inactive=True),
    })


@api_bp.route("/admin/users/<int:user_id>/assign-role", methods=["POST"])
def api_admin_assign_role(user_id):
    err = require_role("admin", "company_admin")
    if err:
        return err
    perm_err = enforce_perm("roles.access", "edit")
    if perm_err:
        return perm_err
    body = request.get_json(silent=True) or {}
    target_role = (body.get("role_key") or "").strip()
    if not target_role:
        return api_error("Choose a role to assign.", 400)
    try:
        _, role_row = assign_user_role(
            user_id, target_role, acting_company_id=session.get("company_id"), allow_super_admin=False
        )
        log_saas_event(
            session.get("user_id"), session.get("name"), None,
            f"Company Admin reassigned user #{user_id} to {role_row['name']}",
            category="rbac", target_type="user", target_id=user_id, details=f"org={session.get('company_id')}",
        )
        return api_ok({"message": f"Updated user role to {role_row['name']}."})
    except ValueError as exc:
        return api_error(str(exc), 400)


@api_bp.route("/admin/roles", methods=["POST"])
def api_admin_create_role():
    err = require_role("admin", "company_admin")
    if err:
        return err
    perm_err = enforce_perm("roles.access", "create")
    if perm_err:
        return perm_err

    cid = session.get("company_id")
    body = request.get_json(silent=True) or {}
    name = (body.get("name") or "").strip()
    base_role = (body.get("base_role") or "user").strip().lower()
    desc = (body.get("description") or "").strip()
    if not name:
        return api_error("Role name is required.", 400)
    if base_role not in ("technician", "user"):
        return api_error("Organization custom roles must use Technician or End User baseline.", 400)
    try:
        key = save_role(
            f"org_{cid}_{name.lower().replace(' ', '_')}", name, desc, cid, base_role,
            is_active=1, created_by=session.get("name"), create_only=True,
        )
        save_role_permissions(key, {
            m["key"]: PREDEFINED_DEFAULTS[base_role].get(m["key"], {})
            for m in PERMISSION_MODULES if not m["key"].startswith("platform.")
        })
        log_saas_event(
            session.get("user_id"), session.get("name"), None,
            f"Company Admin created org role: {name}", category="rbac", target_type="role", target_id=key,
        )
        return api_ok({"message": f"Organization role '{name}' created.", "role_key": key}, 201)
    except ValueError as exc:
        return api_error(str(exc), 400)


@api_bp.route("/admin/roles/<role_key>", methods=["PUT", "DELETE"])
def api_admin_manage_role(role_key):
    err = require_role("admin", "company_admin")
    if err:
        return err

    cid = session.get("company_id")
    if request.method == "DELETE":
        perm_err = enforce_perm("roles.access", "delete")
        if perm_err:
            return perm_err
        try:
            delete_role(role_key, acting_company_id=cid)
            log_saas_event(
                session.get("user_id"), session.get("name"), None,
                f"Company Admin deleted org role: {role_key}", category="rbac", target_type="role", target_id=role_key,
            )
            return api_ok({"message": "Custom organization role deleted."})
        except ValueError as exc:
            return api_error(str(exc), 400)

    perm_err = enforce_perm("roles.access", "manage")
    if perm_err:
        return perm_err
    role = get_role(role_key)
    if not role or role.get("is_system") or role.get("company_id") != cid:
        return api_error("You can only edit custom roles created for your own organization.", 403)
    body = request.get_json(silent=True) or {}
    matrix_in = body.get("matrix") or {}
    matrix = {}
    for m in PERMISSION_MODULES:
        if m["key"].startswith("platform."):
            continue
        row = matrix_in.get(m["key"]) or {}
        matrix[m["key"]] = {act: bool(row.get(act)) for act in GRANULAR_ACTIONS}
    save_role_permissions(role_key, matrix)
    log_saas_event(
        session.get("user_id"), session.get("name"), None,
        f"Company Admin updated org role permissions: {role_key}", category="rbac", target_type="role", target_id=role_key,
    )
    return api_ok({"message": f"Permissions updated for '{role['name']}'."})


@api_bp.route("/admin/sla", methods=["POST"])
def api_admin_update_sla():
    err = require_role("admin", "company_admin")
    if err:
        return err
    perm_err = enforce_perm("sla.rules", "manage")
    if perm_err:
        return perm_err
    feat_err = enforce_feature("sla_escalation", "SLA & Auto-Escalation", track=True)
    if feat_err:
        return feat_err

    body = request.get_json(silent=True) or {}
    updates = body.get("rules") or []
    cid = session.get("company_id")
    connection = get_connection()
    cursor = connection.cursor()
    for item in updates:
        sla_id = item.get("id")
        first = item.get("first_response_minutes")
        resolution = item.get("resolution_hours")
        cursor.execute(
            "UPDATE sla_rules SET first_response_minutes=%s, resolution_hours=%s WHERE id=%s AND company_id=%s",
            (first, resolution, sla_id, cid),
        )
    connection.commit()
    cursor.close()
    connection.close()
    return api_ok({"message": "SLA updated successfully!", "sla_rules": get_sla_rules()})


@api_bp.route("/admin/company", methods=["GET", "PUT"])
def api_admin_company():
    err = require_role("admin", "company_admin")
    if err:
        return err
    ensure_saas_schema()
    cid = session.get("company_id")
    if request.method == "PUT":
        body = request.get_json(silent=True) or {}
        name = (body.get("name") or "").strip()
        domain = (body.get("domain") or "").strip().lower().lstrip("@")
        email = (body.get("email") or "").strip().lower()
        contact_number = (body.get("contact_number") or "").strip()
        org_type = (body.get("org_type") or "").strip()
        if not name:
            return api_error("Organization name is required.", 400)
        current = get_company(cid) or {}
        try:
            update_company(
                cid,
                name,
                domain,
                current.get("status") or "active",
                email=email,
                contact_number=contact_number,
                org_type=org_type,
            )
            return api_ok({"message": "Organization settings saved.", "company": get_company(cid)})
        except ValueError as exc:
            return api_error(str(exc), 400)
    return api_ok({"company": get_company(cid)})


@api_bp.route("/admin/categories", methods=["POST"])
def api_admin_add_category():
    err = require_role("admin", "company_admin")
    if err:
        return err
    body = request.get_json(silent=True) or {}
    name = (body.get("name") or "").strip()
    team = (body.get("team") or "Software").strip()
    description = (body.get("description") or "").strip()
    if not name or team not in ("Hardware", "Software", "Networking"):
        return api_error("Enter a category name and select a valid support team.", 400)
    try:
        add_category(session.get("company_id"), name, team, description)
        return api_ok({"message": "Ticket category added.", "categories": list_categories(session.get("company_id"), include_inactive=True)}, 201)
    except Exception:
        return api_error("That category already exists or could not be saved.", 400)


@api_bp.route("/admin/categories/<int:category_id>/deactivate", methods=["POST"])
def api_admin_deactivate_category(category_id):
    err = require_role("admin", "company_admin")
    if err:
        return err
    deactivate_category(session.get("company_id"), category_id)
    return api_ok({"message": "Category deactivated. Existing ticket history is retained.", "categories": list_categories(session.get("company_id"), include_inactive=True)})

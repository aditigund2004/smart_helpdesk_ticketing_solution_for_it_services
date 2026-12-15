from datetime import datetime
from collections import Counter
from flask import Blueprint, flash, render_template, session, redirect, url_for, request
from app.models.ticket_model import (
    add_comment,
    bulk_update_tickets_status,
    get_all_tickets,
    get_ticket_by_id,
    get_ticket_comments,
    update_ticket_status,
)
from app.models.automation_model import get_rules, save_rules
from app.models.user_model import get_all_users, get_user_by_email, create_user, update_user, delete_user
from app.models.sla_model import get_sla_rules
from app.services.itsm_analytics_service import (
    classify_ticket_text,
    compute_dashboard_metrics,
    detect_urgency_signal,
    evaluate_sla_status,
    recommend_technicians,
)
from app.services.feature_service import check_feature_access
from app.services.rbac_service import (
    GRANULAR_ACTIONS, PERMISSION_MODULES, PREDEFINED_DEFAULTS,
    deny_permission, has_permission,
)
from werkzeug.security import generate_password_hash


def _enforce_admin_feature(feature_key, feature_name):
    access = check_feature_access(feature_key, session.get("company_id"), track=True)
    if not access["allowed"]:
        return render_template("feature_blocked.html", feature_name=feature_name, reason=access["reason"], code=access["code"]), 403
    return None


def _enforce_admin_perm(module_key, action="view"):
    if not has_permission(module_key, action):
        return deny_permission(module_key, action)
    return None

admin_bp = Blueprint("admin", __name__, url_prefix="/admin")


@admin_bp.before_request
def require_company_admin():
    if session.get("role") not in ("admin", "company_admin") or not session.get("company_id"):
        return redirect(url_for("auth.login"))

@admin_bp.route("/dashboard")
def dashboard():

    if session.get("role") not in ("admin", "company_admin"):
        return redirect(url_for("auth.login"))

    tickets = get_all_tickets()
    users = get_all_users()
    metrics = compute_dashboard_metrics(tickets, users)

    return render_template(
        "admin/dashboard.html",
        tickets=tickets,
        total=metrics["total"],
        open_tickets=metrics["open_tickets"],
        resolved=metrics["resolved"],
        sla_breach=metrics["overdue_count"],
        total_tech=metrics["total_tech"],
        available_tech=metrics["available_tech"],
        category_count=metrics["category_count"],
        metrics=metrics
    )
    

@admin_bp.route("/settings")
def settings():

    if "user_id" not in session:
        return redirect(url_for("auth.login"))
    denied = _enforce_admin_perm("users.directory", "view")
    if denied:
        return denied

    from app.models.saas_model import (
        ensure_saas_schema, get_role_permissions, list_categories, list_roles,
    )
    ensure_saas_schema()
    cid = session.get("company_id")
    users = get_all_users()
    sla_rules = get_sla_rules()   # 👈 ADD THIS
    org_roles = list_roles(company_id=cid, include_global=True)
    org_roles = [r for r in org_roles if r["role_key"] != "super_admin"]
    org_perm_modules = [m for m in PERMISSION_MODULES if not m["key"].startswith("platform.")]
    role_matrices = {r["role_key"]: get_role_permissions(r["role_key"]) for r in org_roles}

    return render_template(
        "admin/settings.html",
        users=users,
        user_name=session["name"],
        sla_rules=sla_rules,
        categories=list_categories(cid, include_inactive=True),
        org_roles=org_roles,
        org_perm_modules=org_perm_modules,
        perm_actions=GRANULAR_ACTIONS,
        role_matrices=role_matrices,
    )


# ➕ ADD USER
@admin_bp.route("/add-user", methods=["POST"])
def add_user():
    denied = _enforce_admin_perm("users.directory", "create")
    if denied:
        return denied
    role = request.form.get("role", "user").strip().lower()
    if role not in ("user", "technician"):
        flash("Company Admin accounts can be created by the platform administrator.", "error")
        return redirect(url_for("admin.settings"))
    password = request.form.get("password", "")
    team = request.form.get("team")
    if len(password) < 8:
        flash("Use a password with at least 8 characters.", "error")
        return redirect(url_for("admin.settings"))
    if role == "technician" and team not in ("Hardware", "Software", "Networking"):
        flash("Select a support team for the technician.", "error")
        return redirect(url_for("admin.settings"))
    try:
        if get_user_by_email(request.form["email"]):
            flash("That email address already has an account.", "error")
            return redirect(url_for("admin.settings"))
        create_user(request.form["name"], request.form["email"], generate_password_hash(password),
                    role, team, company_id=session.get("company_id"))
    except ValueError as exc:
        flash(str(exc), "error")
        return redirect(url_for("admin.settings"))
    except Exception:
        flash("Could not add this teammate. Check the email address and try again.", "error")
        return redirect(url_for("admin.settings"))
    flash("Company teammate added successfully.", "success")
    return redirect(url_for("admin.settings"))


# ✏️ UPDATE USER
@admin_bp.route("/update-user/<int:user_id>", methods=["POST"])
def update_user_route(user_id):
    denied = _enforce_admin_perm("users.directory", "edit")
    if denied:
        return denied
    from app.models.user_model import get_user_by_id
    target = get_user_by_id(user_id)
    if not target or target.get("company_id") != session.get("company_id") or target.get("role") == "super_admin":
        flash("You can only modify users within your own organization.", "error")
        return redirect(url_for("admin.settings"))
    update_user(user_id, request.form["name"], request.form["email"])
    return redirect(url_for("admin.settings"))


# ❌ DELETE USER
@admin_bp.route("/delete-user/<int:user_id>")
def delete_user_route(user_id):
    denied = _enforce_admin_perm("users.directory", "delete")
    if denied:
        return denied
    from app.models.user_model import get_user_by_id
    target = get_user_by_id(user_id)
    if not target or target.get("company_id") != session.get("company_id") or target.get("role") == "super_admin":
        flash("You can only delete users within your own organization.", "error")
        return redirect(url_for("admin.settings"))
    delete_user(user_id)
    return redirect(url_for("admin.settings"))


@admin_bp.route("/assign-role/<int:user_id>", methods=["POST"])
def assign_org_user_role(user_id):
    denied = _enforce_admin_perm("roles.access", "manage")
    if denied:
        return denied
    from app.models.saas_model import assign_user_role, log_saas_event
    target_role = (request.form.get("role_key") or "").strip()
    try:
        usr, role_row = assign_user_role(
            user_id, target_role, acting_company_id=session.get("company_id"), allow_super_admin=False
        )
        log_saas_event(
            session.get("user_id"), session.get("name"), None,
            f"Company Admin reassigned user #{user_id} to {role_row['name']}",
            category="rbac", target_type="user", target_id=user_id, details=f"org={session.get('company_id')}",
        )
        flash(f"Updated user role to {role_row['name']}.", "success")
    except ValueError as exc:
        flash(str(exc), "error")
    return redirect(url_for("admin.settings"))


@admin_bp.route("/roles/create", methods=["POST"])
def create_org_role():
    denied = _enforce_admin_perm("roles.access", "create")
    if denied:
        return denied
    from app.models.saas_model import log_saas_event, save_role, save_role_permissions
    cid = session.get("company_id")
    name = (request.form.get("name") or "").strip()
    base_role = (request.form.get("base_role") or "user").strip().lower()
    desc = (request.form.get("description") or "").strip()
    if not name:
        flash("Role name is required.", "error")
        return redirect(url_for("admin.settings") + "#roles")
    if base_role not in ("technician", "user"):
        flash("Organization custom roles must use Technician or End User baseline.", "error")
        return redirect(url_for("admin.settings") + "#roles")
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
        flash(f"Organization role '{name}' created.", "success")
    except ValueError as exc:
        flash(str(exc), "error")
    return redirect(url_for("admin.settings") + "#roles")


@admin_bp.route("/roles/<role_key>/permissions", methods=["POST"])
def update_org_role_perms(role_key):
    denied = _enforce_admin_perm("roles.access", "manage")
    if denied:
        return denied
    from app.models.saas_model import get_role, log_saas_event, save_role_permissions
    cid = session.get("company_id")
    role = get_role(role_key)
    if not role or role.get("is_system") or role.get("company_id") != cid:
        flash("You can only edit custom roles created for your own organization.", "error")
        return redirect(url_for("admin.settings") + "#roles")
    matrix = {}
    for m in PERMISSION_MODULES:
        if m["key"].startswith("platform."):
            continue
        matrix[m["key"]] = {act: bool(request.form.get(f"perm_{m['key']}_{act}")) for act in GRANULAR_ACTIONS}
    save_role_permissions(role_key, matrix)
    log_saas_event(
        session.get("user_id"), session.get("name"), None,
        f"Company Admin updated org role permissions: {role_key}", category="rbac", target_type="role", target_id=role_key,
    )
    flash(f"Permissions updated for '{role['name']}'.", "success")
    return redirect(url_for("admin.settings") + "#roles")


@admin_bp.route("/roles/<role_key>/delete", methods=["POST"])
def delete_org_role(role_key):
    denied = _enforce_admin_perm("roles.access", "delete")
    if denied:
        return denied
    from app.models.saas_model import delete_role, log_saas_event
    try:
        delete_role(role_key, acting_company_id=session.get("company_id"))
        log_saas_event(
            session.get("user_id"), session.get("name"), None,
            f"Company Admin deleted org role: {role_key}", category="rbac", target_type="role", target_id=role_key,
        )
        flash("Custom organization role deleted.", "success")
    except ValueError as exc:
        flash(str(exc), "error")
    return redirect(url_for("admin.settings") + "#roles")

@admin_bp.route("/ticket/<int:id>")
def ticket_details(id):
    denied = _enforce_admin_perm("tickets.core", "view")
    if denied:
        return denied
    ticket = get_ticket_by_id(id)
    if not ticket:
        return "Ticket not found", 404
    comments = get_ticket_comments(id)

    users = get_all_users()
    all_tickets = get_all_tickets()
    technicians = [u for u in users if u["role"] == "technician"]

    sla_info = evaluate_sla_status(ticket)
    urgency = detect_urgency_signal(ticket)
    ai_analysis = classify_ticket_text(f"{ticket.get('title', '')} {ticket.get('description', '')}")
    recommended_techs = recommend_technicians(ticket, technicians, all_tickets)

    return render_template(
        "admin/ticket_details.html",
        ticket=ticket,
        comments=comments,
        technicians=technicians,
        sla_info=sla_info,
        urgency=urgency,
        ai_analysis=ai_analysis,
        recommended_techs=recommended_techs,
    )
    
    
# ✅ ADD COMMENT
@admin_bp.route("/ticket/<int:id>/comment", methods=["POST"])
def add_ticket_comment(id):
    denied = _enforce_admin_perm("tickets.comments", "create")
    if denied:
        return denied
    if not get_ticket_by_id(id):
        return "Ticket not found", 404
    message = request.form["message"]
    type = request.form["type"]

    add_comment(id, session.get("name") or "Admin", message, type)
    flash("Comment posted successfully.", "success")

    return redirect(f"/admin/ticket/{id}")


@admin_bp.route("/ticket/<int:id>/update", methods=["POST"])
def update_ticket(id):
    denied = _enforce_admin_perm("tickets.core", "edit")
    if denied:
        return denied
    if not get_ticket_by_id(id):
        return "Ticket not found", 404

    status = request.form.get("status")
    technician = request.form.get("technician")
    priority = request.form.get("priority")
    if status not in ("Open", "In Progress", "Pending", "Resolved", "Closed"):
        flash("Choose a valid ticket status.", "error")
        return redirect(f"/admin/ticket/{id}")
    if priority not in (None, "", "Low", "Medium", "High", "Critical"):
        flash("Choose a valid ticket priority.", "error")
        return redirect(f"/admin/ticket/{id}")

    try:
        technician = int(technician) if technician not in [None, "", "dinesh"] else None
    except Exception:
        technician = None

    update_ticket_status(id, status, technician, priority=priority)
    flash("Ticket updated successfully.", "success")

    return redirect(f"/admin/ticket/{id}")


@admin_bp.route("/tickets/bulk-update", methods=["POST"])
def bulk_update_tickets():
    if session.get("role") not in ("admin", "company_admin"):
        return redirect(url_for("auth.login"))
    denied = _enforce_admin_perm("tickets.core", "edit")
    if denied:
        return denied

    raw_ids = request.form.getlist("ticket_ids")
    new_status = request.form.get("bulk_status")
    if new_status not in ("Open", "In Progress", "Pending", "Resolved", "Closed"):
        flash("Choose a valid ticket status.", "error")
        return redirect(url_for("admin.ticket_management"))
    ticket_ids = [int(i) for i in raw_ids if i.isdigit()]

    if ticket_ids and new_status:
        bulk_update_tickets_status(ticket_ids, new_status)
        flash(f"Updated {len(ticket_ids)} ticket(s) to {new_status}.", "success")

    return redirect(url_for("admin.ticket_management"))


@admin_bp.route("/ticket-management")
def ticket_management():

    if session.get("role") not in ("admin", "company_admin"):
        return redirect(url_for("auth.login"))
    denied = _enforce_admin_perm("tickets.core", "view")
    if denied:
        return denied
    blocked = _enforce_admin_feature("ticket_management", "Ticket Management")
    if blocked:
        return blocked

    tickets = get_all_tickets()
    for t in tickets:
        t["sla_info"] = evaluate_sla_status(t)

    categories = sorted({t["category"] for t in tickets if t.get("category")})

    return render_template(
        "admin/ticket_management.html",
        tickets=tickets,
        categories=categories,
        initial_filter=request.args.get("filter", ""),
        initial_query=request.args.get("q", ""),
    )
    
    
    
@admin_bp.route("/reports")
def reports():

    if session.get("role") not in ("admin", "company_admin"):
        return redirect(url_for("auth.login"))
    denied = _enforce_admin_perm("reports.analytics", "view")
    if denied:
        return denied
    blocked = _enforce_admin_feature("reports_export", "Analytics & Reports")
    if blocked:
        return blocked

    tickets = get_all_tickets()
    users = get_all_users()
    metrics = compute_dashboard_metrics(tickets, users)

    return render_template(
        "admin/reports.html",
        total=metrics["total"],
        open_tickets=metrics["open_tickets"],
        resolved=metrics["resolved"],
        metrics=metrics
    )


@admin_bp.route("/ai-insights")
def ai_insights():
    if session.get("role") not in ("admin", "company_admin"):
        return redirect(url_for("auth.login"))
    denied = _enforce_admin_perm("tickets.ai", "view")
    if denied:
        return denied
    blocked = _enforce_admin_feature("ai_triage", "AI Ticket Classification & Insights")
    if blocked:
        return blocked

    tickets = get_all_tickets()
    users = get_all_users()
    metrics = compute_dashboard_metrics(tickets, users)
    technicians = [u for u in users if u["role"] == "technician"]
    flagged_tickets = []
    for t in tickets[:30]:
        sig = detect_urgency_signal(t)
        if sig["level"] in ("danger", "warning"):
            t_copy = dict(t)
            t_copy["urgency"] = sig
            flagged_tickets.append(t_copy)

    return render_template(
        "admin/ai_insights.html",
        layout_template="admin/layout.html",
        metrics=metrics,
        flagged_tickets=flagged_tickets[:8],
        technicians=technicians,
    )
    
    
@admin_bp.route("/knowledge-base")
def knowledge_base():

    if session.get("role") not in ("admin", "company_admin"):
        return redirect(url_for("auth.login_page"))
    denied = _enforce_admin_perm("kb.articles", "view")
    if denied:
        return denied
    blocked = _enforce_admin_feature("knowledge_base", "Knowledge Base")
    if blocked:
        return blocked

    return render_template("admin/knowledge_base.html")

@admin_bp.route("/automation", methods=["GET", "POST"])
def automation():

    if session.get("role") not in ("admin", "company_admin"):
        return redirect(url_for("auth.login"))
    denied = _enforce_admin_perm("automation.workflows", "manage")
    if denied:
        return denied
    blocked = _enforce_admin_feature("automation_rules", "Workflow Automation")
    if blocked:
        return blocked

    if request.method == "POST":

        data = {
            "assignment": request.form.get("assignment"),
            "auto_close": request.form.get("auto_close"),
            "notify_technician": 1 if request.form.get("notify_technician") else 0,
            "notify_user": 1 if request.form.get("notify_user") else 0
        }

        save_rules(data)

        return redirect(url_for("admin.automation"))

    rules = get_rules()

    return render_template("admin/automation.html", rules=rules)



@admin_bp.route("/update-sla", methods=["POST"])
def update_sla():
    denied = _enforce_admin_perm("sla.rules", "manage")
    if denied:
        return denied
    blocked = _enforce_admin_feature("sla_escalation", "SLA & Auto-Escalation")
    if blocked:
        return blocked

    from app.models.user_model import get_connection

    connection = get_connection()
    cursor = connection.cursor()

    cursor.execute("SELECT id FROM sla_rules WHERE company_id=%s", (session.get("company_id"),))
    sla_ids = cursor.fetchall()

    for (sla_id,) in sla_ids:
        first = request.form.get(f"first_response_{sla_id}")
        resolution = request.form.get(f"resolution_{sla_id}")

        cursor.execute("""
            UPDATE sla_rules
            SET first_response_minutes=%s,
                resolution_hours=%s
            WHERE id=%s AND company_id=%s
        """, (first, resolution, sla_id, session.get("company_id")))

    connection.commit()
    cursor.close()
    connection.close()

    flash("SLA updated successfully!", "success")

    return redirect(url_for("admin.settings"))


@admin_bp.route("/company", methods=["GET", "POST"])
def company_settings():
    from app.models.saas_model import get_company
    from app.models.user_model import get_connection
    company_id = session.get("company_id")
    if request.method == "POST":
        name = request.form.get("name", "").strip()
        domain = request.form.get("domain", "").strip().lower().lstrip("@")
        if not name:
            flash("Organization name is required.", "error")
        else:
            connection = get_connection(); cursor = connection.cursor()
            cursor.execute("UPDATE companies SET name=%s, domain=%s WHERE id=%s",
                           (name, domain or None, company_id))
            connection.commit(); cursor.close(); connection.close()
            flash("Organization settings saved.", "success")
        return redirect(url_for("admin.company_settings"))
    return render_template("admin/company_settings.html", company=get_company(company_id))


@admin_bp.route("/categories/add", methods=["POST"])
def add_company_category():
    from app.models.saas_model import add_category
    name = request.form.get("name", "").strip()
    team = request.form.get("team", "Software").strip()
    description = request.form.get("description", "").strip()
    if not name or team not in ("Hardware", "Software", "Networking"):
        flash("Enter a category name and select a valid support team.", "error")
    else:
        try:
            add_category(session.get("company_id"), name, team, description)
            flash("Ticket category added.", "success")
        except Exception:
            flash("That category already exists or could not be saved.", "error")
    return redirect(url_for("admin.settings") + "#categories")


@admin_bp.route("/categories/<int:category_id>/deactivate", methods=["POST"])
def deactivate_company_category(category_id):
    from app.models.saas_model import deactivate_category
    deactivate_category(session.get("company_id"), category_id)
    flash("Category deactivated. Existing ticket history is retained.", "success")
    return redirect(url_for("admin.settings") + "#categories")

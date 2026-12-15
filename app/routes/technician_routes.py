from flask import Blueprint, render_template, request, session, redirect, url_for, flash, jsonify
from app.models.ticket_model import (
    add_comment,
    bulk_update_tickets_status,
    delete_ticket,
    get_all_tickets,
    get_technician_tickets,
    get_ticket_by_id,
    get_ticket_comments,
    update_ticket_status,
)
from app.models.user_model import get_all_users
from app.services.itsm_analytics_service import (
    classify_ticket_text,
    compute_dashboard_metrics,
    detect_urgency_signal,
    evaluate_sla_status,
)
from app.utils.auth_guard import role_required
from app.services.feature_service import check_feature_access, get_feature_config
from app.services.rbac_service import deny_permission, has_permission

technician_bp = Blueprint("technician", __name__, url_prefix="/technician")


def _enforce_tech_feature(feature_key, feature_name):
    access = check_feature_access(feature_key, session.get("company_id"), track=True)
    if not access["allowed"]:
        return render_template("feature_blocked.html", feature_name=feature_name, reason=access["reason"], code=access["code"]), 403
    return None


def _enforce_tech_perm(module_key, action="view"):
    if not has_permission(module_key, action):
        return deny_permission(module_key, action)
    return None

@technician_bp.route("/dashboard")
def dashboard():
    
    if "user_id" not in session or session.get("role") != "technician":
        return redirect(url_for("auth.login"))
    denied = _enforce_tech_perm("tickets.core", "view")
    if denied:
        return denied

    technician_id = session["user_id"]

    tickets = get_technician_tickets(technician_id)
    metrics = compute_dashboard_metrics(tickets, [])

    return render_template(
        "technician/dashboard.html",
        tickets=tickets,
        total=metrics["total"],
        open_tickets=metrics["open_tickets"],
        in_progress=metrics["in_progress"],
        resolved=metrics["resolved"],
        metrics=metrics
    )
    
    
    
@technician_bp.route("/ticket-management")
def ticket_management():
    if session.get("role") != "technician":
        return redirect(url_for("auth.login"))
    denied = _enforce_tech_perm("tickets.core", "view")
    if denied:
        return denied

    tickets = get_all_tickets()
    for t in tickets:
        t["sla_info"] = evaluate_sla_status(t)
    categories = sorted({t["category"] for t in tickets if t.get("category")})

    return render_template(
        "technician/ticket_management.html",
        tickets=tickets,
        categories=categories,
        initial_filter=request.args.get("filter", ""),
        initial_query=request.args.get("q", ""),
    )
    

@technician_bp.route("/update-ticket/<int:ticket_id>", methods=["POST"])
def update_ticket(ticket_id):

    if session.get("role") != "technician":
        return redirect(url_for("auth.login"))
    denied = _enforce_tech_perm("tickets.core", "edit")
    if denied:
        return denied

    if not get_ticket_by_id(ticket_id):
        return "Ticket not found", 404

    status = request.form.get("status")
    priority = request.form.get("priority")
    if status not in ("Open", "In Progress", "Pending", "Resolved", "Closed"):
        flash("Choose a valid ticket status.", "error")
        return redirect(url_for("technician.dashboard"))
    if priority not in (None, "", "Low", "Medium", "High", "Critical"):
        flash("Choose a valid ticket priority.", "error")
        return redirect(url_for("technician.dashboard"))

    update_ticket_status(ticket_id, status, session["user_id"], priority=priority)
    flash("Ticket status updated.", "success")

    return redirect(url_for("technician.dashboard"))


@technician_bp.route("/tickets/bulk-update", methods=["POST"])
def bulk_update_tickets():
    if session.get("role") != "technician":
        return redirect(url_for("auth.login"))
    denied = _enforce_tech_perm("tickets.core", "edit")
    if denied:
        return denied

    raw_ids = request.form.getlist("ticket_ids")
    new_status = request.form.get("bulk_status")
    if new_status not in ("Open", "In Progress", "Pending", "Resolved", "Closed"):
        flash("Choose a valid ticket status.", "error")
        return redirect(url_for("technician.ticket_management"))
    ticket_ids = [int(i) for i in raw_ids if i.isdigit()]

    if ticket_ids and new_status:
        bulk_update_tickets_status(ticket_ids, new_status)
        flash(f"Updated {len(ticket_ids)} ticket(s) to {new_status}.", "success")

    return redirect(url_for("technician.ticket_management"))

    

@technician_bp.route("/analytics")
def analytics():
    if not has_permission("reports.analytics", "view"):
        return deny_permission("reports.analytics", "view", is_api=True)
    access = check_feature_access("reports_export", session.get("company_id"), track=True)
    if not access["allowed"]:
        return jsonify({"error": access["reason"]}), 403
    tickets = get_all_tickets()
    users = get_all_users()
    metrics = compute_dashboard_metrics(tickets, users)

    status_data = {
        "Open": metrics["status_count"].get("Open", 0),
        "In Progress": metrics["status_count"].get("In Progress", 0),
        "Resolved": metrics["status_count"].get("Resolved", 0),
    }

    return jsonify({
        "total": metrics["total"],
        "status": status_data,
        "category": metrics["category_count"],
        "priority": metrics["priority_count"],
        "trend_labels": metrics["trend_labels"],
        "trend_values": metrics["trend_values"],
        "overdue_count": metrics["overdue_count"],
        "sla_compliance_pct": metrics["sla_compliance_pct"],
        "avg_resolution_hours": metrics["avg_resolution_hours"],
    })



@technician_bp.route("/reports")
def reports():
    if session.get("role") != "technician":
        return redirect(url_for("auth.login"))
    denied = _enforce_tech_perm("reports.analytics", "view")
    if denied:
        return denied
    blocked = _enforce_tech_feature("reports_export", "Analytics & Reports")
    if blocked:
        return blocked

    tickets = get_all_tickets()
    users = get_all_users()
    metrics = compute_dashboard_metrics(tickets, users)

    return render_template("technician/reports.html", metrics=metrics)


@technician_bp.route("/ai-insights")
def ai_insights():
    if session.get("role") != "technician":
        return redirect(url_for("auth.login"))
    denied = _enforce_tech_perm("tickets.ai", "view")
    if denied:
        return denied
    blocked = _enforce_tech_feature("ai_triage", "AI Ticket Classification & Insights")
    if blocked:
        return blocked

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

    return render_template(
        "admin/ai_insights.html",
        layout_template="technician/layout.html",
        metrics=metrics,
        flagged_tickets=flagged_tickets[:8],
        technicians=[u for u in users if u["role"] == "technician"],
    )


@technician_bp.route("/knowledge-base")
def knowledge_base():
    if session.get("role") != "technician":
        return redirect(url_for("auth.login"))
    denied = _enforce_tech_perm("kb.articles", "view")
    if denied:
        return denied
    blocked = _enforce_tech_feature("knowledge_base", "Knowledge Base")
    if blocked:
        return blocked
    return render_template("technician/knowledge_base.html")



@technician_bp.route("/ticket/<int:ticket_id>", methods=["GET", "POST"])
@role_required("technician")
def ticket_details(ticket_id):

    if session.get("role") != "technician":
        return redirect(url_for("auth.login"))
    denied = _enforce_tech_perm("tickets.core", "view")
    if denied:
        return denied

    ticket = get_ticket_by_id(ticket_id)
    if not ticket:
        return "Ticket not found", 404

    # SECURITY CHECK
    if ticket["assigned_to"] != session["user_id"]:
        return "Unauthorized Access", 403

    if request.method == "POST":
        denied_c = _enforce_tech_perm("tickets.comments", "create")
        if denied_c:
            return denied_c
        message = request.form.get("message")
        note_type = request.form.get("type", "technician")

        if message:
            add_comment(ticket_id, session["name"], message, note_type)
            flash("Update posted.", "success")

        return redirect(url_for("technician.ticket_details", ticket_id=ticket_id))

    comments = get_ticket_comments(ticket_id)
    sla_info = evaluate_sla_status(ticket)
    urgency = detect_urgency_signal(ticket)
    ai_analysis = classify_ticket_text(f"{ticket.get('title', '')} {ticket.get('description', '')}")

    return render_template(
        "technician/ticket_detail_technician.html",
        ticket=ticket,
        comments=comments,
        sla_info=sla_info,
        urgency=urgency,
        ai_analysis=ai_analysis,
        layout="technician/layout.html",
    )
    
@technician_bp.route("/resolve-ticket/<int:ticket_id>", methods=["POST"])
def resolve_ticket(ticket_id):

    if session.get("role") != "technician" or not get_ticket_by_id(ticket_id):
        return "Ticket not found", 404
    denied = _enforce_tech_perm("tickets.core", "edit")
    if denied:
        return denied

    update_ticket_status(ticket_id, "Resolved", session["user_id"])

    return redirect(url_for("technician.dashboard"))



@technician_bp.route("/delete-ticket/<int:ticket_id>", methods=["POST"])
def delete_ticket_route(ticket_id):

    if session.get("role") != "technician":
        return redirect(url_for("auth.login"))
    denied = _enforce_tech_perm("tickets.core", "delete")
    if denied:
        return denied

    if not get_feature_config("technician_team").get("allow_tech_ticket_delete", False):
        flash("Technician ticket deletion is disabled by platform configuration.", "error")
        return redirect(url_for("technician.ticket_management"))

    ticket = get_ticket_by_id(ticket_id)
    if not ticket:
        return "Ticket not found", 404

    delete_ticket(ticket_id)

    return redirect(url_for("technician.ticket_management"))

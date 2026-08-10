from flask import Blueprint, render_template, request, session, redirect, url_for
# from torch import layout
from app.models.ticket_model import add_comment, get_all_tickets, get_ticket_comments, update_ticket_status, get_ticket_by_id, get_technician_tickets
from flask import jsonify
from app.utils.auth_guard import role_required
from app.models.ticket_model import delete_ticket

technician_bp = Blueprint("technician", __name__, url_prefix="/technician")

@technician_bp.route("/dashboard")
def dashboard():
    
    if "user_id" not in session or session["role"] != "technician":
        return redirect(url_for("auth.login"))

    if session.get("role") != "technician":
        return redirect(url_for("auth.login"))

    technician_id = session["user_id"]

    tickets = get_technician_tickets(technician_id)

    total = len(tickets)
    open_tickets = len([t for t in tickets if t["status"] == "Open"])
    in_progress = len([t for t in tickets if t["status"] == "In Progress"])
    resolved = len([t for t in tickets if t["status"] == "Resolved"])

    return render_template(
        "technician/dashboard.html",
        tickets=tickets,
        total=total,
        open_tickets=open_tickets,
        in_progress=in_progress,
        resolved=resolved
    )
    
    
    
@technician_bp.route("/ticket-management")
def ticket_management():
    if session.get("role") != "technician":
        return redirect(url_for("auth.login"))

    tickets = get_all_tickets()

    return render_template(
        "technician/ticket_management.html",
        tickets=tickets
    )
    

@technician_bp.route("/update-ticket/<int:ticket_id>", methods=["POST"])
def update_ticket(ticket_id):

    if session.get("role") != "technician":
        return redirect(url_for("auth.login"))

    status = request.form.get("status")

    update_ticket_status(ticket_id, status, session["user_id"])

    return redirect(url_for("technician.dashboard"))

    

@technician_bp.route("/analytics")
def analytics():
    tickets = get_all_tickets()

    total = len(tickets)

    status_data = {
        "Open": 0,
        "In Progress": 0,
        "Resolved": 0
    }

    category_data = {}
    priority_data = {}

    for t in tickets:
        # Status
        status_data[t["status"]] += 1

        # Category
        cat = t["category"]
        category_data[cat] = category_data.get(cat, 0) + 1

        # Priority
        pri = t["priority"]
        priority_data[pri] = priority_data.get(pri, 0) + 1

    return jsonify({
        "total": total,
        "status": status_data,
        "category": category_data,
        "priority": priority_data
    })



@technician_bp.route("/reports")
def reports():
    if session.get("role") != "technician":
        return redirect(url_for("auth.login"))

    return render_template("technician/reports.html")



@technician_bp.route("/ticket/<int:ticket_id>", methods=["GET", "POST"])
@role_required("technician")
def ticket_details(ticket_id):

    if session.get("role") != "technician":
        return redirect(url_for("auth.login"))

    ticket = get_ticket_by_id(ticket_id)

    # SECURITY CHECK
    if ticket["assigned_to"] != session["user_id"]:
        return "Unauthorized Access", 403

    if request.method == "POST":
        message = request.form.get("message")

        if message:
            add_comment(ticket_id, session["name"], message, "technician")

        return redirect(url_for("technician.ticket_details", ticket_id=ticket_id))

    comments = get_ticket_comments(ticket_id)

    return render_template(
        "technician/ticket_detail_technician.html",
        ticket=ticket,
        comments=comments,
        layout="technician/layout.html",
        # layout=layout
    )
    
@technician_bp.route("/resolve-ticket/<int:ticket_id>", methods=["POST"])
def resolve_ticket(ticket_id):

    update_ticket_status(ticket_id, "Resolved", session["user_id"])

    return redirect(url_for("technician.dashboard"))



@technician_bp.route("/delete-ticket/<int:ticket_id>", methods=["POST"])
def delete_ticket_route(ticket_id):

    if session.get("role") != "technician":
        return redirect(url_for("auth.login"))

    delete_ticket(ticket_id)

    return redirect(url_for("technician.ticket_management"))
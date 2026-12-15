from flask import Blueprint, redirect, render_template, session, url_for

from app.models.ticket_model import get_user_tickets

user_bp = Blueprint("user", __name__)


@user_bp.before_request
def require_employee():
    if session.get("role") != "user" or not session.get("user_id"):
        return redirect(url_for("auth.login"))

@user_bp.route("/dashboard")
def dashboard():
    
    if "user_id" not in session:
        return redirect(url_for("auth.login"))
    
    tickets = get_user_tickets(session["user_id"])

    print("TICKETS:", tickets)  # ✅ debug
    
    open_count = len([t for t in tickets if t["status"] == "Open"])
    in_progress = len([t for t in tickets if t["status"] == "In Progress"])
    resolved = len([t for t in tickets if t["status"] == "Resolved"])
    
    return render_template(
        "user/user_dashboard.html",
        title="User Dashboard",
        user_name=session.get("user_name"),
        role=session.get("role"),
        layout="user/user_dashboard.html",
        tickets=tickets,
        open_count=open_count,
        in_progress=in_progress,
        resolved=resolved
    )


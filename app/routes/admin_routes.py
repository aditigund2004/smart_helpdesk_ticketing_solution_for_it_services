from datetime import datetime
from collections import Counter
from flask import Blueprint, flash, render_template, session, redirect, url_for
from app.models.ticket_model import add_comment, get_all_tickets, get_ticket_by_id, get_ticket_comments, update_ticket_status
from app.models.automation_model import get_rules, save_rules
from flask import Blueprint, render_template, session, redirect, url_for, request
from app.models.user_model import get_all_users, create_user, update_user, delete_user

from app.models.sla_model import get_sla_rules   # 👈 ADD THIS

admin_bp = Blueprint("admin", __name__, url_prefix="/admin")

@admin_bp.route("/dashboard")
def dashboard():

    if "role" not in session or session["role"] != "admin":
        return redirect(url_for("auth.login"))

    tickets = get_all_tickets()
    users = get_all_users()
    
    categories = [t["category"] for t in tickets if t.get("category")]
    category_count = dict(Counter(categories))

    total = len(tickets)
    open_tickets = len([t for t in tickets if t["status"] == "Open"])
    resolved = len([t for t in tickets if t["status"] == "Resolved"])

    # 🔥 SLA BREACH CALCULATION
    now = datetime.now()
    sla_breach = len([
        t for t in tickets
        if t["status"] != "Resolved" and t.get("resolution_due") and now > t["resolution_due"]
    ])

    # 🔥 TECHNICIAN COUNT
    technicians = [u for u in users if u["role"] == "technician"]
    total_tech = len(technicians)

    # 🔥 AVAILABLE TECH (example logic)
    available_tech = len([t for t in technicians if t.get("status") == "available"])

    return render_template(
        "admin/dashboard.html",
        tickets=tickets,
        total=total,
        open_tickets=open_tickets,
        resolved=resolved,
        sla_breach=sla_breach,
        total_tech=total_tech,
        available_tech=available_tech,
        category_count=category_count
    )
    

@admin_bp.route("/settings")
def settings():

    if "user_id" not in session:
        return redirect(url_for("auth.login"))

    users = get_all_users()
    sla_rules = get_sla_rules()   # 👈 ADD THIS

    return render_template(
        "admin/settings.html",
        users=users,
        user_name=session["name"],
        sla_rules = sla_rules
    )


# ➕ ADD USER
@admin_bp.route("/add-user", methods=["POST"])
def add_user():
    create_user(
        request.form["name"],
        request.form["email"],
        request.form["password"],
        request.form["role"]
    )
    return redirect(url_for("admin.settings"))


# ✏️ UPDATE USER
@admin_bp.route("/update-user/<int:user_id>", methods=["POST"])
def update_user_route(user_id):
    update_user(user_id, request.form["name"], request.form["email"])
    return redirect(url_for("admin.settings"))


# ❌ DELETE USER
@admin_bp.route("/delete-user/<int:user_id>")
def delete_user_route(user_id):
    delete_user(user_id)
    return redirect(url_for("admin.settings"))

@admin_bp.route("/ticket/<int:id>")
def ticket_details(id):
    ticket = get_ticket_by_id(id)
    comments = get_ticket_comments(id)

    users = get_all_users()
    technicians = [u for u in users if u["role"] == "technician"]

    return render_template(
        "admin/ticket_details.html",
        ticket=ticket,
        comments=comments,
        technicians=technicians   # ✅ VERY IMPORTANT
    )
    
    
# ✅ ADD COMMENT
@admin_bp.route("/ticket/<int:id>/comment", methods=["POST"])
def add_ticket_comment(id):
    message = request.form["message"]
    type = request.form["type"]

    add_comment(id, "Admin", message, type)

    return redirect(f"/admin/ticket/{id}")


@admin_bp.route("/ticket/<int:id>/update", methods=["POST"])
def update_ticket(id):

    status = request.form.get("status")
    technician = request.form.get("technician")

    print("RAW FORM:", request.form)  # DEBUG

    # ✅ SAFE CONVERSION
    try:
        technician = int(technician) if technician not in [None, "", "dinesh"] else None
    except Exception:
        technician = None

    update_ticket_status(id, status, technician)

    return redirect(f"/admin/ticket/{id}")




@admin_bp.route("/ticket-management")
def ticket_management():

    if "role" not in session or session["role"] != "admin":
        return redirect(url_for("auth.login"))

    tickets = get_all_tickets()

    return render_template(
        "admin/ticket_management.html",
        tickets=tickets
    )
    
    
    
@admin_bp.route("/reports")
def reports():

    if "role" not in session or session["role"] != "admin":
        return redirect(url_for("auth.login_page"))

    tickets = get_all_tickets()

    total = len(tickets)
    open_tickets = len([t for t in tickets if t["status"] == "Open"])
    resolved = len([t for t in tickets if t["status"] == "Resolved"])

    return render_template(
        "admin/reports.html",
        total=total,
        open_tickets=open_tickets,
        resolved=resolved
    )
    
    
@admin_bp.route("/knowledge-base")
def knowledge_base():

    if session.get("role") != "admin":
        return redirect(url_for("auth.login_page"))

    return render_template("admin/knowledge_base.html")

@admin_bp.route("/automation", methods=["GET", "POST"])
def automation():

    if session.get("role") != "admin":
        return redirect(url_for("auth.login"))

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

    from app.models.user_model import get_connection

    connection = get_connection()
    cursor = connection.cursor()

    cursor.execute("SELECT id FROM sla_rules")
    sla_ids = cursor.fetchall()

    for (sla_id,) in sla_ids:
        first = request.form.get(f"first_response_{sla_id}")
        resolution = request.form.get(f"resolution_{sla_id}")

        cursor.execute("""
            UPDATE sla_rules
            SET first_response_minutes=%s,
                resolution_hours=%s
            WHERE id=%s
        """, (first, resolution, sla_id))

    connection.commit()
    cursor.close()
    connection.close()

    flash("SLA updated successfully!", "success")

    return redirect(url_for("admin.settings"))
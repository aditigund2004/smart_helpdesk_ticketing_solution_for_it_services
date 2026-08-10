from datetime import datetime
from flask import Blueprint, jsonify, render_template, request, redirect, session, url_for, flash
import uuid
import os
from werkzeug.utils import secure_filename
from app.services.ticket_service import create_ticket_with_ai
from app.models.ticket_model import add_comment, escalate_ticket, get_ticket_comments
from app.models.ticket_model import (
    create_ticket as create_ticket_db,
    get_user_tickets,
    get_all_tickets,
    get_ticket_by_id
)

from app.ai.ai_classifier import detect_intent


# Upload configuration
UPLOAD_FOLDER = os.path.join("app", "static", "uploads")

if not os.path.exists(UPLOAD_FOLDER):
    os.makedirs(UPLOAD_FOLDER)

ALLOWED_EXTENSIONS = {"jpg", "jpeg", "png", "pdf", "doc", "docx", "xlsx"}
MAX_FILE_SIZE = 10 * 1024 * 1024
ticket_bp = Blueprint("ticket", __name__, url_prefix="/ticket")


@ticket_bp.route("/api/user-tickets")
def user_tickets_api():

    if "user_id" not in session:
        return jsonify([])

    tickets = get_user_tickets(session["user_id"])
    
    

    return jsonify(tickets)


@ticket_bp.route("/dashboard")
def user_dashboard():

    if "user_id" not in session:
        return redirect(url_for("auth.login"))

    tickets = get_user_tickets(session["user_id"])

    # ✅ STEP 5: AUTO ESCALATION LOGIC HERE
    for t in tickets:
        if t["status"] != "Resolved" and t["resolution_due"]:
            breached = datetime.now() > t["resolution_due"]
            t["sla_breached"] = breached

            if breached and not t.get("escalated"):
                escalate_ticket(t["id"])
                t["escalated"] = 1
        else:
            t["sla_breached"] = False

    # counts
    open_count = len([t for t in tickets if t["status"] == "Open"])
    in_progress = len([t for t in tickets if t["status"] == "In Progress"])
    resolved = len([t for t in tickets if t["status"] == "Resolved"])

    return render_template(
        "user/user_dashboard.html",
        user_name=session["name"],
        open_count=open_count,
        in_progress=in_progress,
        resolved=resolved,
        tickets=tickets
    )

# ---------------- CREATE TICKET ----------------
@ticket_bp.route("/create", methods=["GET", "POST"])
def create_ticket():

    if "user_id" not in session:
        return redirect(url_for("auth.login_page"))
    
    if request.method == "POST":
    
        files = request.files.getlist("attachments")

        saved_files = []

        UPLOAD_FOLDER = os.path.join("app", "static", "uploads")

        if not os.path.exists(UPLOAD_FOLDER):
            os.makedirs(UPLOAD_FOLDER)

        for file in files:

            if file.filename == "":
                continue

            filename = secure_filename(file.filename)

            filepath = os.path.join(UPLOAD_FOLDER, filename)

            file.save(filepath)

            saved_files.append(filename)

        data = {
            "user_id": session["user_id"],
            "title": request.form["title"],
            "category": request.form.get("category"),
            "subcategory": request.form.get("subcategory"),
            "description": request.form["description"],
            "priority": request.form["priority"],
            "attachments": ",".join(saved_files)
        }

        create_ticket_with_ai(data)

        # flash("Ticket created successfully!", "success")

        return redirect(url_for("ticket.user_dashboard"))

    return render_template(
        "user/create_ticket.html",
        title="Create Ticket",
        user_name=session["name"],
        role="user"
    )


# ---------------- TICKET DETAIL ----------------
@ticket_bp.route("/detail/<int:ticket_id>")
def ticket_detail_module(ticket_id):

    if "user_id" not in session:
        return redirect(url_for("auth.login_page"))

    ticket = get_ticket_by_id(ticket_id)
    comments = get_ticket_comments(ticket_id)

    if not ticket:
        return "Ticket not found", 404

    return render_template(
        "user/ticket_detail.html",
        title="Ticket Details",
        ticket=ticket,
        user_name=session["name"],
        role="user",
        comments=comments,
        layout="user/layout.html"
    )


# ---------------- FILE VALIDATION ----------------
def allowed_file(filename):
    return "." in filename and filename.rsplit(".", 1)[1].lower() in ALLOWED_EXTENSIONS



@ticket_bp.route("/delete/<int:ticket_id>", methods=["POST"])
def delete_ticket_route(ticket_id):

    if "user_id" not in session:
        return redirect(url_for("auth.login"))

    from app.models.ticket_model import delete_ticket

    delete_ticket(ticket_id)

    flash("Ticket deleted successfully!", "success")

    return redirect(url_for("ticket.user_dashboard"))
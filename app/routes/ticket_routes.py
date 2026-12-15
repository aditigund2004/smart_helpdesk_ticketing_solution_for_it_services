from datetime import datetime
from flask import Blueprint, jsonify, render_template, request, redirect, session, url_for, flash, current_app, abort, send_from_directory
import uuid
import os
from werkzeug.utils import secure_filename
from app.services.ticket_service import create_ticket_with_ai
from app.services.itsm_analytics_service import classify_ticket_text, evaluate_sla_status, detect_urgency_signal
from app.models.ticket_model import add_comment, escalate_ticket, get_ticket_comments
from app.models.ticket_model import (
    create_ticket as create_ticket_db,
    get_user_tickets,
    get_all_tickets,
    get_ticket_by_id
)

from app.ai.ai_classifier import detect_intent


# Upload configuration
ALLOWED_EXTENSIONS = {"jpg", "jpeg", "png", "pdf", "doc", "docx", "xlsx"}
MAX_FILE_SIZE = 10 * 1024 * 1024
ticket_bp = Blueprint("ticket", __name__, url_prefix="/ticket")
attachment_bp = Blueprint("attachments", __name__, url_prefix="/attachments")


@attachment_bp.route("/ticket/<int:ticket_id>/<path:filename>")
def ticket_attachment(ticket_id, filename):
    if not session.get("user_id") or session.get("role") not in ("user", "technician", "admin", "company_admin"):
        abort(404)
    from app.services.rbac_service import deny_permission, has_permission
    if not has_permission("tickets.attachments", "view"):
        return deny_permission("tickets.attachments", "view")
    ticket = get_ticket_by_id(ticket_id)
    if not ticket:
        abort(404)
    allowed_files = [part.strip() for part in (ticket.get("attachments") or "").split(",") if part.strip()]
    if filename not in allowed_files:
        abort(404)
    private_folder = os.path.join(current_app.instance_path, "uploads")
    if os.path.isfile(os.path.join(private_folder, filename)):
        return send_from_directory(private_folder, filename, as_attachment=False)
    # Preserve access to attachments created before the private tenant-aware store.
    legacy_folder = os.path.join(current_app.root_path, "static", "uploads")
    return send_from_directory(legacy_folder, filename, as_attachment=False)


@ticket_bp.before_request
def require_employee():
    if session.get("role") != "user" or not session.get("user_id"):
        if request.path.startswith("/ticket/api/"):
            return jsonify({"error": "User account required"}), 403
        return redirect(url_for("auth.login"))


@ticket_bp.route("/api/user-tickets")
def user_tickets_api():

    if "user_id" not in session:
        return jsonify([])
    from app.services.rbac_service import deny_permission, has_permission
    if not has_permission("tickets.core", "view"):
        return deny_permission("tickets.core", "view", is_api=True)

    tickets = get_user_tickets(session["user_id"])
    
    

    return jsonify(tickets)


@ticket_bp.route("/dashboard")
def user_dashboard():

    if "user_id" not in session:
        return redirect(url_for("auth.login"))
    from app.services.rbac_service import deny_permission, has_permission
    if not has_permission("tickets.core", "view"):
        return deny_permission("tickets.core", "view")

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
    from app.services.rbac_service import deny_permission, has_permission
    if not has_permission("tickets.core", "create"):
        return deny_permission("tickets.core", "create")

    if request.method == "POST":
        from app.services.feature_service import check_feature_access, get_feature_config, track_feature_usage
        cid = session.get("company_id")
        tkt_access = check_feature_access("ticket_management", cid, track=False)
        if not tkt_access["allowed"]:
            flash(tkt_access["reason"], "error")
            return redirect(url_for("ticket.user_dashboard"))

        tkt_cfg = get_feature_config("ticket_management")
        att_cfg = get_feature_config("file_attachments")
        description_text = (request.form.get("description") or "").strip()
        min_desc_len = int(tkt_cfg.get("require_min_description_len") or 0)
        if min_desc_len > 0 and len(description_text) < min_desc_len:
            flash(f"Description must be at least {min_desc_len} characters.", "error")
            return redirect(url_for("ticket.create_ticket"))

        try:
            from app.models.saas_model import ensure_within_plan
            ensure_within_plan(cid, "tickets")
        except ValueError as exc:
            flash(str(exc), "error")
            return redirect(url_for("ticket.create_ticket"))

        files = [f for f in request.files.getlist("attachments") if f and f.filename]
        saved_files = []
        if files:
            if not has_permission("tickets.attachments", "create"):
                return deny_permission("tickets.attachments", "create")
            att_access = check_feature_access("file_attachments", cid, track=False)
            if not att_access["allowed"] or not att_cfg.get("attachments_enabled", True):
                flash(att_access["reason"] if not att_access["allowed"] else "File attachments are disabled by platform configuration.", "error")
                return redirect(url_for("ticket.create_ticket"))
            max_files = int(att_cfg.get("max_files_per_ticket") or 5)
            max_bytes = int(att_cfg.get("max_file_size_mb") or 10) * 1024 * 1024
            allowed_exts = {e.strip().lower().lstrip(".") for e in (att_cfg.get("allowed_extensions") or "").split(",") if e.strip()}
            if len(files) > max_files:
                flash(f"Maximum {max_files} files allowed per ticket.", "error")
                return redirect(url_for("ticket.create_ticket"))
            UPLOAD_FOLDER = os.path.join(current_app.instance_path, "uploads")
            os.makedirs(UPLOAD_FOLDER, exist_ok=True)
            for file in files:
                ext = file.filename.rsplit(".", 1)[1].lower() if "." in file.filename else ""
                if allowed_exts and ext not in allowed_exts:
                    flash(f"File type '.{ext}' is not allowed. Allowed: {', '.join(sorted(allowed_exts))}.", "error")
                    return redirect(url_for("ticket.create_ticket"))
                file.seek(0, os.SEEK_END)
                size = file.tell()
                file.seek(0)
                if size > max_bytes:
                    flash(f"'{file.filename}' exceeds the {att_cfg.get('max_file_size_mb', 10)} MB size limit.", "error")
                    return redirect(url_for("ticket.create_ticket"))
                filename = f"{uuid.uuid4().hex[:12]}_{secure_filename(file.filename)}"
                file.save(os.path.join(UPLOAD_FOLDER, filename))
                saved_files.append(filename)
            track_feature_usage("file_attachments", cid)

        priority_val = request.form.get("priority") if tkt_cfg.get("allow_manual_priority", True) else tkt_cfg.get("default_priority", "Medium")
        data = {
            "user_id": session["user_id"],
            "title": request.form["title"],
            "category": request.form.get("category"),
            "subcategory": request.form.get("subcategory"),
            "description": description_text,
            "priority": priority_val,
            "attachments": ",".join(saved_files),
        }

        try:
            create_ticket_with_ai(data)
            track_feature_usage("ticket_management", cid)
        except ValueError as exc:
            flash(str(exc), "error")
            return redirect(url_for("ticket.create_ticket"))

        return redirect(url_for("ticket.user_dashboard"))

    from app.models.saas_model import list_categories
    return render_template(
        "user/create_ticket.html",
        title="Create Ticket",
        user_name=session["name"],
        role="user",
        categories=list_categories(session.get("company_id"))
    )


# ---------------- TICKET DETAIL ----------------
@ticket_bp.route("/detail/<int:ticket_id>", methods=["GET", "POST"])
def ticket_detail_module(ticket_id):

    if "user_id" not in session:
        return redirect(url_for("auth.login_page"))
    from app.services.rbac_service import deny_permission, has_permission
    if not has_permission("tickets.core", "view"):
        return deny_permission("tickets.core", "view")

    ticket = get_ticket_by_id(ticket_id)
    if not ticket:
        return "Ticket not found", 404
    if request.method == "POST":
        if not has_permission("tickets.comments", "create"):
            return deny_permission("tickets.comments", "create")
        message = request.form.get("message", "").strip()
        if not message:
            flash("Write a message before sending.", "error")
        else:
            add_comment(ticket_id, session.get("name", "Employee"), message, "user")
            flash("Your message was sent to the support team.", "success")
        return redirect(url_for("ticket.ticket_detail_module", ticket_id=ticket_id))
    comments = get_ticket_comments(ticket_id)

    sla_info = evaluate_sla_status(ticket)
    urgency = detect_urgency_signal(ticket)

    return render_template(
        "user/ticket_detail.html",
        title="Ticket Details",
        ticket=ticket,
        user_name=session["name"],
        role="user",
        comments=comments,
        sla_info=sla_info,
        urgency=urgency,
        layout="user/layout.html"
    )


@ticket_bp.route("/api/ai-classify", methods=["POST"])
def ai_classify_api():
    if "user_id" not in session:
        return jsonify({"error": "Unauthorized"}), 401

    from app.services.rbac_service import deny_permission, has_permission
    if not has_permission("tickets.ai", "view"):
        return deny_permission("tickets.ai", "view", is_api=True)

    from app.services.feature_service import check_feature_access
    access = check_feature_access("ai_triage", session.get("company_id"), track=True)
    if not access["allowed"]:
        return jsonify({"error": access["reason"]}), 403

    payload = request.get_json(silent=True) or {}
    text = f"{payload.get('title', '')} {payload.get('description', '')}".strip()
    try:
        from app.models.saas_model import platform_setting
        cur_val = int(platform_setting("metric_ai_classify_requests") or 0)
        platform_setting("metric_ai_classify_requests", str(cur_val + 1))
    except Exception:
        pass
    return jsonify(classify_ticket_text(text))


# ---------------- FILE VALIDATION ----------------
def allowed_file(filename):
    return "." in filename and filename.rsplit(".", 1)[1].lower() in ALLOWED_EXTENSIONS



@ticket_bp.route("/delete/<int:ticket_id>", methods=["POST"])
def delete_ticket_route(ticket_id):

    if "user_id" not in session or session.get("role") != "user":
        return redirect(url_for("auth.login"))
    from app.services.rbac_service import deny_permission, has_permission
    if not has_permission("tickets.core", "delete"):
        return deny_permission("tickets.core", "delete")
    ticket = get_ticket_by_id(ticket_id)
    if not ticket or ticket.get("user_id") != session.get("user_id"):
        return "Ticket not found", 404

    from app.services.feature_service import get_feature_config
    if not get_feature_config("ticket_management").get("allow_user_ticket_delete", True):
        flash("Ticket deletion by end users is disabled by platform configuration.", "error")
        return redirect(url_for("ticket.user_dashboard"))

    from app.models.ticket_model import delete_ticket

    delete_ticket(ticket_id)

    flash("Ticket deleted successfully!", "success")

    return redirect(url_for("ticket.user_dashboard"))

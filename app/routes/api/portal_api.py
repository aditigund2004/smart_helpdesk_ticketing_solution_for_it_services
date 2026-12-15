"""REST API endpoints for User/Employee portal, Tickets, Knowledge Base, Chatbot, and Technician Desk."""
import os
import uuid
from datetime import datetime
from flask import current_app, request, session
from werkzeug.utils import secure_filename

from app.ai.ai_classifier import detect_intent
from app.models.saas_model import ensure_within_plan, list_categories, list_departments
from app.models.ticket_model import (
    add_comment,
    bulk_update_tickets_status,
    delete_ticket,
    escalate_ticket,
    get_all_tickets,
    get_technician_tickets,
    get_ticket_by_id,
    get_ticket_comments,
    get_user_tickets,
    update_ticket_status,
)
from app.models.user_model import get_all_users
from app.services.chat_service import get_response as chatbot_get_response
from app.services.feature_service import check_feature_access, get_feature_config, track_feature_usage
from app.services.itsm_analytics_service import (
    classify_ticket_text,
    compute_dashboard_metrics,
    detect_urgency_signal,
    evaluate_sla_status,
)
from app.services.knowledge_base import get_article_by_id, get_articles_by_category
from app.services.rbac_service import has_permission
from app.services.ticket_service import create_ticket_with_ai

from .common import api_error, api_ok, api_bp, enforce_feature, enforce_perm, require_auth, require_role


# ---------------- ANNOUNCEMENTS INBOX & READ TRACKING ----------------

@api_bp.route("/announcements/inbox", methods=["GET"])
def api_user_announcements_inbox():
    err = require_auth()
    if err:
        return err
    from app.services.announcement_service import list_active_announcements_for_user
    anns = list_active_announcements_for_user(
        session.get("user_id"),
        session.get("company_id"),
        session.get("role"),
        session.get("custom_role_key"),
    )
    return api_ok({
        "announcements": anns,
        "unread_count": sum(1 for a in anns if not a.get("is_read")),
    })


@api_bp.route("/announcements/<int:ann_id>/read", methods=["POST"])
def api_mark_announcement_read(ann_id):
    err = require_auth()
    if err:
        return err
    from app.models.saas_model import get_announcement, mark_announcement_read
    from app.services.announcement_service import list_active_announcements_for_user
    if not get_announcement(ann_id):
        return api_error("Announcement not found.", 404)
    mark_announcement_read(ann_id, session.get("user_id"), session.get("company_id"))
    anns = list_active_announcements_for_user(
        session.get("user_id"),
        session.get("company_id"),
        session.get("role"),
        session.get("custom_role_key"),
    )
    return api_ok({
        "ok": True,
        "announcements": anns,
        "unread_count": sum(1 for a in anns if not a.get("is_read")),
    })


# ---------------- USER / EMPLOYEE TICKETS & PORTAL ----------------

@api_bp.route("/user/dashboard", methods=["GET"])
def api_user_dashboard():
    err = require_role("user")
    if err:
        return err
    perm_err = enforce_perm("tickets.core", "view")
    if perm_err:
        return perm_err

    tickets = get_user_tickets(session["user_id"])
    for t in tickets:
        if t["status"] != "Resolved" and t.get("resolution_due"):
            breached = datetime.now() > t["resolution_due"]
            t["sla_breached"] = breached
            if breached and not t.get("escalated"):
                escalate_ticket(t["id"])
                t["escalated"] = 1
        else:
            t["sla_breached"] = False
        t["sla_info"] = evaluate_sla_status(t)

    return api_ok({
        "tickets": tickets,
        "stats": {
            "total": len(tickets),
            "open": len([t for t in tickets if t["status"] == "Open"]),
            "in_progress": len([t for t in tickets if t["status"] == "In Progress"]),
            "resolved": len([t for t in tickets if t["status"] in ("Resolved", "Closed")]),
        },
    })


@api_bp.route("/tickets/meta", methods=["GET"])
def api_ticket_meta():
    err = require_role("user", "technician", "admin", "company_admin")
    if err:
        return err
    cid = session.get("company_id")
    tkt_cfg = get_feature_config("ticket_management")
    att_cfg = get_feature_config("file_attachments")
    return api_ok({
        "categories": list_categories(cid),
        "departments": list_departments(cid),
        "ticket_config": tkt_cfg,
        "attachment_config": att_cfg,
    })


@api_bp.route("/tickets/ai-classify", methods=["POST"])
def api_ticket_ai_classify():
    err = require_role("user", "technician", "admin", "company_admin")
    if err:
        return err
    perm_err = enforce_perm("tickets.ai", "view")
    if perm_err:
        return perm_err
    feat_err = enforce_feature("ai_triage", "AI Ticket Classification", track=True)
    if feat_err:
        return feat_err
    try:
        ensure_within_plan(session.get("company_id"), "ai")
    except ValueError as exc:
        return api_error(str(exc), 403)

    ai_cfg = get_feature_config("ai_chatbot")
    if not ai_cfg.get("ai_classification_enabled", True):
        return api_error("AI ticket classification is disabled in feature configuration.", 403)

    data = request.get_json(silent=True) or {}
    text = f"{data.get('title', '')} {data.get('description', '')}".strip()
    if not text:
        return api_ok({"category": "", "priority": "", "suggestions": []})

    result = classify_ticket_text(text)
    suggestions = detect_intent(text) if text else []
    min_conf = float(ai_cfg.get("min_ai_confidence_pct") or 0) / 100.0
    if result.get("category_confidence", 1.0) < min_conf:
        result["low_confidence_fallback"] = True
        result["fallback_category"] = ai_cfg.get("fallback_category", "Software")
    result["suggestions"] = suggestions
    return api_ok(result)


@api_bp.route("/tickets", methods=["POST"])
def api_create_ticket():
    err = require_role("user")
    if err:
        return err
    perm_err = enforce_perm("tickets.core", "create")
    if perm_err:
        return perm_err

    cid = session.get("company_id")
    tkt_access = check_feature_access("ticket_management", cid, track=False)
    if not tkt_access["allowed"]:
        return api_error(tkt_access["reason"], 403, code=tkt_access.get("code"))

    tkt_cfg = get_feature_config("ticket_management")
    att_cfg = get_feature_config("file_attachments")

    if request.content_type and "multipart/form-data" in request.content_type:
        form = request.form
        files = [f for f in request.files.getlist("attachments") if f and f.filename]
    else:
        form = request.get_json(silent=True) or {}
        files = []

    title = (form.get("title") or "").strip()
    description_text = (form.get("description") or "").strip()
    if not title or not description_text:
        return api_error("Title and description are required.", 400)

    min_desc_len = int(tkt_cfg.get("require_min_description_len") or 0)
    if min_desc_len > 0 and len(description_text) < min_desc_len:
        return api_error(f"Description must be at least {min_desc_len} characters.", 400)

    try:
        ensure_within_plan(cid, "tickets")
    except ValueError as exc:
        return api_error(str(exc), 400)

    saved_files = []
    if files:
        if not has_permission("tickets.attachments", "create"):
            return api_error("You do not have permission to attach files.", 403)
        att_access = check_feature_access("file_attachments", cid, track=False)
        if not att_access["allowed"] or not att_cfg.get("attachments_enabled", True):
            return api_error(att_access["reason"] if not att_access["allowed"] else "File attachments are disabled.", 403)
        max_files = int(att_cfg.get("max_files_per_ticket") or 5)
        max_bytes = int(att_cfg.get("max_file_size_mb") or 10) * 1024 * 1024
        allowed_exts = {e.strip().lower().lstrip(".") for e in (att_cfg.get("allowed_extensions") or "").split(",") if e.strip()}
        if len(files) > max_files:
            return api_error(f"Maximum {max_files} files allowed per ticket.", 400)
        upload_folder = os.path.join(current_app.instance_path, "uploads")
        os.makedirs(upload_folder, exist_ok=True)
        for file in files:
            ext = file.filename.rsplit(".", 1)[1].lower() if "." in file.filename else ""
            if allowed_exts and ext not in allowed_exts:
                return api_error(f"File type '.{ext}' is not allowed.", 400)
            file.seek(0, os.SEEK_END)
            size = file.tell()
            file.seek(0)
            if size > max_bytes:
                return api_error(f"'{file.filename}' exceeds the {att_cfg.get('max_file_size_mb', 10)} MB size limit.", 400)
            try:
                ensure_within_plan(cid, "attachments", extra=round(size / (1024 * 1024), 4))
            except ValueError as exc:
                return api_error(str(exc), 400)
            filename = f"{uuid.uuid4().hex[:12]}_{secure_filename(file.filename)}"
            file.save(os.path.join(upload_folder, filename))
            saved_files.append(filename)
        track_feature_usage("file_attachments", cid)

    priority_val = form.get("priority") if tkt_cfg.get("allow_manual_priority", True) else tkt_cfg.get("default_priority", "Medium")
    data = {
        "user_id": session["user_id"],
        "title": title,
        "category": form.get("category"),
        "subcategory": form.get("subcategory"),
        "department": (form.get("department") or "").strip() or None,
        "description": description_text,
        "priority": priority_val,
        "attachments": ",".join(saved_files),
    }

    try:
        result = create_ticket_with_ai(data)
        track_feature_usage("ticket_management", cid)
    except ValueError as exc:
        return api_error(str(exc), 400)

    return api_ok({"message": "Ticket submitted successfully.", "ticket": result}, 201)


@api_bp.route("/tickets/<int:ticket_id>", methods=["GET", "DELETE"])
def api_user_ticket_detail(ticket_id):
    err = require_role("user")
    if err:
        return err

    ticket = get_ticket_by_id(ticket_id)
    if not ticket:
        return api_error("Ticket not found", 404)

    if request.method == "DELETE":
        perm_err = enforce_perm("tickets.core", "delete")
        if perm_err:
            return perm_err
        delete_ticket(ticket_id)
        return api_ok({"message": "Ticket deleted."})

    perm_err = enforce_perm("tickets.core", "view")
    if perm_err:
        return perm_err

    comments = get_ticket_comments(ticket_id)
    public_comments = [c for c in comments if (c.get("type") or "").lower() != "internal"]
    return api_ok({
        "ticket": ticket,
        "comments": public_comments,
        "sla_info": evaluate_sla_status(ticket),
        "urgency": detect_urgency_signal(ticket),
        "ai_analysis": classify_ticket_text(f"{ticket.get('title', '')} {ticket.get('description', '')}"),
    })


@api_bp.route("/tickets/<int:ticket_id>/comments", methods=["POST"])
def api_user_ticket_comment(ticket_id):
    err = require_role("user")
    if err:
        return err
    perm_err = enforce_perm("tickets.comments", "create")
    if perm_err:
        return perm_err
    ticket = get_ticket_by_id(ticket_id)
    if not ticket:
        return api_error("Ticket not found", 404)
    body = request.get_json(silent=True) or {}
    message = (body.get("message") or "").strip()
    if not message:
        return api_error("Comment message is required.", 400)
    add_comment(ticket_id, session["name"], message, "user")
    return api_ok({"message": "Reply posted.", "comments": [c for c in get_ticket_comments(ticket_id) if (c.get("type") or "").lower() != "internal"]}, 201)


# ---------------- KNOWLEDGE BASE & CHATBOT ----------------

@api_bp.route("/kb", methods=["GET"])
def api_kb_categories():
    err = require_role("user", "technician", "admin", "company_admin")
    if err:
        return err
    perm_err = enforce_perm("kb.articles", "view")
    if perm_err:
        return perm_err
    feat_err = enforce_feature("knowledge_base", "Knowledge Base", track=True)
    if feat_err:
        return feat_err
    return api_ok({"categories": ["Hardware", "Software", "Network"]})


@api_bp.route("/kb/category/<category>", methods=["GET"])
def api_kb_category_articles(category):
    err = require_role("user", "technician", "admin", "company_admin")
    if err:
        return err
    perm_err = enforce_perm("kb.articles", "view")
    if perm_err:
        return perm_err
    feat_err = enforce_feature("knowledge_base", "Knowledge Base", track=True)
    if feat_err:
        return feat_err
    articles = get_articles_by_category(category)
    return api_ok({"category": category, "articles": articles})


@api_bp.route("/kb/article/<int:article_id>", methods=["GET"])
def api_kb_article_detail(article_id):
    err = require_role("user", "technician", "admin", "company_admin")
    if err:
        return err
    perm_err = enforce_perm("kb.articles", "view")
    if perm_err:
        return perm_err
    feat_err = enforce_feature("knowledge_base", "Knowledge Base", track=True)
    if feat_err:
        return feat_err
    article = get_article_by_id(article_id)
    if not article:
        return api_error("Article not found", 404)
    return api_ok({"article": article})


@api_bp.route("/chatbot/ask", methods=["POST"])
def api_chatbot_ask():
    err = require_role("user", "technician", "admin", "company_admin")
    if err:
        return err
    perm_err = enforce_perm("chatbot.assistant", "view")
    if perm_err:
        return perm_err
    feat_err = enforce_feature("chatbot", "AI IT Assistant", track=True)
    if feat_err:
        return feat_err
    try:
        ensure_within_plan(session.get("company_id"), "ai")
    except ValueError as exc:
        return api_error(str(exc), 403)
    ai_cfg = get_feature_config("ai_chatbot")
    if not ai_cfg.get("chatbot_enabled", True):
        return api_error("The AI IT Assistant chatbot is currently disabled by administrator settings.", 403)
    data = request.get_json(silent=True) or {}
    query = (data.get("message") or "").strip()
    if not query:
        return api_error("Please enter a question.", 400)
    response = chatbot_get_response(query)
    return api_ok({"query": query, "response": response})


# ---------------- TECHNICIAN PORTAL ----------------

@api_bp.route("/technician/dashboard", methods=["GET"])
def api_technician_dashboard():
    err = require_role("technician")
    if err:
        return err
    perm_err = enforce_perm("tickets.core", "view")
    if perm_err:
        return perm_err

    tickets = get_technician_tickets(session["user_id"])
    for t in tickets:
        t["sla_info"] = evaluate_sla_status(t)
    metrics = compute_dashboard_metrics(tickets, [])
    return api_ok({
        "tickets": tickets,
        "metrics": metrics,
        "total": metrics["total"],
        "open_tickets": metrics["open_tickets"],
        "in_progress": metrics["in_progress"],
        "resolved": metrics["resolved"],
    })


@api_bp.route("/technician/tickets", methods=["GET"])
def api_technician_tickets():
    err = require_role("technician")
    if err:
        return err
    perm_err = enforce_perm("tickets.core", "view")
    if perm_err:
        return perm_err

    tickets = get_all_tickets()
    for t in tickets:
        t["sla_info"] = evaluate_sla_status(t)
    categories = sorted({t["category"] for t in tickets if t.get("category")})
    return api_ok({
        "tickets": tickets,
        "categories": categories,
        "allow_delete": bool(get_feature_config("technician_team").get("allow_tech_ticket_delete", False)),
    })


@api_bp.route("/technician/tickets/bulk", methods=["POST"])
def api_technician_bulk_update():
    err = require_role("technician")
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


@api_bp.route("/technician/ticket/<int:ticket_id>", methods=["GET", "PUT", "DELETE"])
def api_technician_ticket_detail(ticket_id):
    err = require_role("technician")
    if err:
        return err

    ticket = get_ticket_by_id(ticket_id)
    if not ticket:
        return api_error("Ticket not found", 404)

    if request.method == "DELETE":
        perm_err = enforce_perm("tickets.core", "delete")
        if perm_err:
            return perm_err
        if not get_feature_config("technician_team").get("allow_tech_ticket_delete", False):
            return api_error("Technician ticket deletion is disabled by platform configuration.", 403)
        delete_ticket(ticket_id)
        return api_ok({"message": "Ticket deleted."})

    if request.method == "PUT":
        perm_err = enforce_perm("tickets.core", "edit")
        if perm_err:
            return perm_err
        body = request.get_json(silent=True) or {}
        status = body.get("status")
        priority = body.get("priority")
        if status not in ("Open", "In Progress", "Pending", "Resolved", "Closed"):
            return api_error("Choose a valid ticket status.", 400)
        if priority not in (None, "", "Low", "Medium", "High", "Critical"):
            return api_error("Choose a valid ticket priority.", 400)
        update_ticket_status(ticket_id, status, session["user_id"], priority=priority)
        return api_ok({"message": f"Ticket #{ticket_id} updated to {status}."})

    perm_err = enforce_perm("tickets.core", "view")
    if perm_err:
        return perm_err
    if ticket["assigned_to"] != session["user_id"]:
        return api_error("This ticket is not assigned to you.", 403)

    return api_ok({
        "ticket": ticket,
        "comments": get_ticket_comments(ticket_id),
        "sla_info": evaluate_sla_status(ticket),
        "urgency": detect_urgency_signal(ticket),
        "ai_analysis": classify_ticket_text(f"{ticket.get('title', '')} {ticket.get('description', '')}"),
    })


@api_bp.route("/technician/ticket/<int:ticket_id>/comments", methods=["POST"])
def api_technician_ticket_comment(ticket_id):
    err = require_role("technician")
    if err:
        return err
    perm_err = enforce_perm("tickets.comments", "create")
    if perm_err:
        return perm_err
    ticket = get_ticket_by_id(ticket_id)
    if not ticket:
        return api_error("Ticket not found", 404)
    if ticket["assigned_to"] != session["user_id"]:
        return api_error("Unauthorized Access", 403)
    body = request.get_json(silent=True) or {}
    message = (body.get("message") or "").strip()
    note_type = body.get("type") or "technician"
    if not message:
        return api_error("Message is required.", 400)
    add_comment(ticket_id, session["name"], message, note_type)
    return api_ok({"message": "Update posted.", "comments": get_ticket_comments(ticket_id)}, 201)


@api_bp.route("/technician/ticket/<int:ticket_id>/resolve", methods=["POST"])
def api_technician_resolve(ticket_id):
    err = require_role("technician")
    if err:
        return err
    perm_err = enforce_perm("tickets.core", "edit")
    if perm_err:
        return perm_err
    if not get_ticket_by_id(ticket_id):
        return api_error("Ticket not found", 404)
    update_ticket_status(ticket_id, "Resolved", session["user_id"])
    return api_ok({"message": "Ticket marked Resolved."})


@api_bp.route("/technician/reports", methods=["GET"])
def api_technician_reports():
    err = require_role("technician")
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
    return api_ok({"metrics": metrics})


@api_bp.route("/technician/ai-insights", methods=["GET"])
def api_technician_ai_insights():
    err = require_role("technician")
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

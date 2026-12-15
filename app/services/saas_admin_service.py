import csv
import json
import os
import platform
import shutil
import time
from collections import Counter, defaultdict
from datetime import datetime
from app.models.saas_model import (
    get_setting_json, list_audit_logs, list_billing_records,
    list_companies, list_platform_tickets, list_platform_users,
    list_plans, list_subscriptions, platform_setting,
)
from app.models.user_model import get_connection
from app.services import ml_service, priority_service
from app.services.itsm_analytics_service import evaluate_sla_status

BASE_DIR = os.path.abspath(os.path.join(os.path.dirname(__file__), "..", ".."))
BACKUP_DIR = os.path.join(BASE_DIR, "instance", "backups")

DEFAULT_ORG_FEATURES = {
    "ai_triage": True,
    "chatbot": True,
    "knowledge_base": True,
    "sla_escalation": True,
    "automation_rules": True,
    "reports_export": True,
}

DEFAULT_ROLE_PERMISSIONS = {
    "super_admin": {
        "label": "Super Admin",
        "description": "Full multi-tenant platform governance, billing, security, and system health.",
        "permissions": ["manage_organizations", "manage_plans_billing", "manage_platform_users", "view_audit_logs", "configure_security", "manage_backups"],
    },
    "company_admin": {
        "label": "Company Admin",
        "description": "Manages organization tickets, agents, SLA rules, categories, and automation.",
        "permissions": ["triage_org_tickets", "manage_org_users", "configure_sla", "configure_automation", "view_org_reports"],
    },
    "technician": {
        "label": "Technician",
        "description": "Resolves assigned team queues, posts internal notes, and tracks SLAs.",
        "permissions": ["view_assigned_queue", "update_ticket_status", "add_internal_notes", "view_team_analytics"],
    },
    "user": {
        "label": "End User",
        "description": "Submits support requests, views own tickets, uses Knowledge Base and AI Assistant.",
        "permissions": ["create_tickets", "view_own_tickets", "use_knowledge_base", "use_ai_chatbot"],
    },
}

DEFAULT_EMAIL_CONFIG = {
    "from_name": "SmartDesk AI Support",
    "from_address": os.getenv("MAIL_USERNAME") or "support@smartdesk.local",
    "registration_subject": "Welcome to SmartDesk AI",
    "registration_body": "Your workspace account has been created. Sign in to submit and track IT requests.",
    "subscription_subject": "Subscription Status Updated",
    "subscription_body": "Your organization's subscription plan or billing cycle has been updated.",
    "payment_subject": "Payment & Invoice Notification",
    "payment_body": "A new invoice or payment update is available in your billing portal.",
    "maintenance_subject": "Scheduled Platform Maintenance",
    "maintenance_body": "We will perform scheduled platform maintenance to improve service reliability.",
}

DEFAULT_SECURITY_POLICY = {
    "min_password_length": 8,
    "require_number": True,
    "require_special": False,
    "session_timeout_minutes": 120,
    "impersonation_timeout_minutes": 30,
    "max_login_attempts": 5,
    "enforce_domain_signup": True,
    "maintenance_mode": False,
}

DEFAULT_HELP_DOCS = {
    "support_phone": "+1 (800) 555-0199",
    "support_hours": "24/7 Enterprise Priority Desk",
    "docs_url": "/knowledge-base",
    "faqs": [
        {"q": "How do organizations onboard employees?", "a": "Configure the organization's email domain in Organizations or add users directly from Users & Teams."},
        {"q": "How does AI ticket classification work?", "a": "Trained scikit-learn TF-IDF classifiers predict ticket category and priority at creation time."},
        {"q": "How are SLA breaches handled?", "a": "Tickets exceeding resolution_due are flagged overdue and auto-escalated by the SLA monitor."},
    ],
}


def get_system_health():
    db_ok = False
    db_latency_ms = None
    db_error = None
    table_counts = {}

    start = time.perf_counter()
    try:
        conn = get_connection()
        cur = conn.cursor()
        cur.execute("SELECT 1")
        cur.fetchone()
        db_latency_ms = round((time.perf_counter() - start) * 1000, 2)
        db_ok = True
        for tbl in ("companies", "users", "tickets", "plans", "subscriptions", "billing_records", "saas_audit_logs"):
            try:
                cur.execute(f"SELECT COUNT(*) FROM `{tbl}`")
                table_counts[tbl] = cur.fetchone()[0]
            except Exception:
                table_counts[tbl] = None
        cur.close()
        conn.close()
    except Exception as exc:
        db_error = str(exc)

    upload_dir = os.path.join(BASE_DIR, "app", "static", "uploads")
    upload_writable = os.path.isdir(upload_dir) and os.access(upload_dir, os.W_OK)

    disk = shutil.disk_usage(BASE_DIR)
    disk_used_pct = round((disk.used / disk.total) * 100, 1) if disk.total else 0

    return {
        "status": "Healthy" if db_ok else "Degraded",
        "db_ok": db_ok,
        "db_latency_ms": db_latency_ms,
        "db_error": db_error,
        "table_counts": table_counts,
        "category_model_loaded": bool(ml_service.model and ml_service.vectorizer),
        "priority_model_loaded": bool(priority_service.model and priority_service.vectorizer),
        "upload_writable": upload_writable,
        "disk_free_gb": round(disk.free / (1024 ** 3), 2),
        "disk_total_gb": round(disk.total / (1024 ** 3), 2),
        "disk_used_pct": disk_used_pct,
        "python_version": platform.python_version(),
        "os_platform": platform.system(),
    }


def get_revenue_analytics():
    records = list_billing_records()
    subs = list_subscriptions()
    plans = list_plans()

    monthly_revenue = defaultdict(float)
    status_totals = Counter()
    status_amounts = defaultdict(float)

    for r in records:
        st = (r.get("status") or "pending").lower()
        amt = float(r.get("amount") or 0)
        status_totals[st] += 1
        status_amounts[st] += amt
        issued = r.get("issued_on")
        if issued and st == "paid":
            monthly_revenue[issued.strftime("%Y-%m")] += amt

    sorted_months = sorted(monthly_revenue.keys())[-6:]
    plan_counts = Counter(s.get("plan_name") or "Unknown" for s in subs)
    sub_status_counts = Counter(s.get("status") or "unknown" for s in subs)

    total_paid = round(status_amounts["paid"], 2)
    total_pending = round(status_amounts["pending"], 2)
    total_overdue = round(status_amounts["overdue"] + status_amounts["failed"], 2)

    return {
        "total_paid": total_paid,
        "total_pending": total_pending,
        "total_overdue": total_overdue,
        "record_count": len(records),
        "status_totals": dict(status_totals),
        "monthly_labels": sorted_months,
        "monthly_values": [round(monthly_revenue[m], 2) for m in sorted_months],
        "plan_labels": list(plan_counts.keys()),
        "plan_values": list(plan_counts.values()),
        "sub_status_counts": dict(sub_status_counts),
        "plans_count": len(plans),
    }


def get_cross_org_analytics():
    companies = list_companies()
    users = list_platform_users()
    tickets = list_platform_tickets()
    billing = list_billing_records()
    now = datetime.now()

    org_growth = defaultdict(int)
    for c in companies:
        dt = c.get("created_at")
        if dt:
            org_growth[dt.strftime("%Y-%m")] += 1

    ticket_trends = defaultdict(int)
    status_counts = Counter()
    priority_counts = Counter()
    category_counts = Counter()
    sla_breached_total = 0

    for t in tickets:
        status_counts[t.get("status") or "Open"] += 1
        priority_counts[t.get("priority") or "Medium"] += 1
        category_counts[t.get("category") or "General"] += 1
        dt = t.get("created_at")
        if dt:
            ticket_trends[dt.strftime("%Y-%m-%d")] += 1
        sla = evaluate_sla_status(t, now=now)
        t["sla_info"] = sla
        if sla["breached"]:
            sla_breached_total += 1

    role_counts = Counter(u.get("role") or "user" for u in users)
    active_users = sum(1 for u in users if (u.get("status") or "active") == "active")

    # Per-organization breakdown
    org_reports = []
    for c in companies:
        cid = c["id"]
        c_tickets = [t for t in tickets if t.get("company_id") == cid]
        c_resolved = sum(1 for t in c_tickets if t.get("status") in ("Resolved", "Closed"))
        c_breached = sum(1 for t in c_tickets if t.get("sla_info", {}).get("breached"))
        c_paid = sum(float(b.get("amount") or 0) for b in billing if b.get("company_id") == cid and b.get("status") == "paid")
        org_reports.append({
            "id": cid,
            "name": c["name"],
            "status": c["status"],
            "plan_name": c.get("plan_name") or "Unassigned",
            "subscription_status": c.get("subscription_status") or "none",
            "user_count": c.get("user_count") or 0,
            "total_tickets": len(c_tickets),
            "open_tickets": sum(1 for t in c_tickets if t.get("status") == "Open"),
            "resolved_tickets": c_resolved,
            "resolution_rate": round((c_resolved / len(c_tickets)) * 100, 1) if c_tickets else 0.0,
            "sla_breaches": c_breached,
            "paid_revenue": round(c_paid, 2),
        })

    sorted_org_months = sorted(org_growth.keys())[-6:]
    sorted_t_days = sorted(ticket_trends.keys())[-14:]

    return {
        "companies_total": len(companies),
        "users_total": len(users),
        "active_users": active_users,
        "tickets_total": len(tickets),
        "sla_breached_total": sla_breached_total,
        "resolution_rate_overall": round(
            (sum(1 for t in tickets if t.get("status") in ("Resolved", "Closed")) / len(tickets)) * 100, 1
        ) if tickets else 0.0,
        "role_counts": dict(role_counts),
        "status_counts": dict(status_counts),
        "priority_counts": dict(priority_counts),
        "category_counts": dict(category_counts),
        "org_growth_labels": sorted_org_months,
        "org_growth_values": [org_growth[m] for m in sorted_org_months],
        "ticket_trend_labels": sorted_t_days,
        "ticket_trend_values": [ticket_trends[d] for d in sorted_t_days],
        "org_reports": org_reports,
    }


def _eval_csv_model(csv_rel_path, model, vectorizer, text_col, label_col):
    full = os.path.join(BASE_DIR, csv_rel_path)
    if not (model and vectorizer and os.path.exists(full)):
        return None
    try:
        texts, labels = [], []
        with open(full, newline="", encoding="utf-8") as fh:
            reader = csv.DictReader(fh)
            for row in reader:
                t = (row.get(text_col) or "").strip()
                l = (row.get(label_col) or "").strip()
                if t and l:
                    texts.append(t)
                    labels.append(l)
        if not texts:
            return None
        preds = model.predict(vectorizer.transform(texts))
        correct = sum(1 for p, y in zip(preds, labels) if str(p).lower() == str(y).lower())
        return {"samples": len(texts), "accuracy_pct": round((correct / len(texts)) * 100, 1)}
    except Exception:
        return None


def get_ai_monitoring_report():
    tickets = list_platform_tickets()
    ai_logs = list_audit_logs(category="ai", limit=100)
    chatbot_count = int(platform_setting("metric_chatbot_requests") or 0)
    classify_count = int(platform_setting("metric_ai_classify_requests") or 0)

    cat_eval = _eval_csv_model("app/ml/training_data.csv", ml_service.model, ml_service.vectorizer, "text", "category")
    pri_eval = _eval_csv_model("app/ml/priority_data.csv", priority_service.model, priority_service.vectorizer, "text", "priority")

    # Compare model predictions against recent live tickets
    compared = 0
    cat_matches = 0
    pri_matches = 0
    recent_predictions = []

    for t in tickets[:25]:
        text = f"{t.get('title', '')} {t.get('description', '')}".strip()
        if not text:
            continue
        pred_cat = ml_service.predict_category(text) if ml_service.model else None
        pred_pri = priority_service.predict_priority(text) if priority_service.model else None
        if pred_cat or pred_pri:
            compared += 1
            if pred_cat and t.get("category") and pred_cat.lower() in t["category"].lower():
                cat_matches += 1
            if pred_pri and t.get("priority") and pred_pri.lower() == t["priority"].lower():
                pri_matches += 1
            if len(recent_predictions) < 10:
                recent_predictions.append({
                    "ticket_number": t.get("ticket_number"),
                    "title": t.get("title"),
                    "actual_category": t.get("category"),
                    "predicted_category": pred_cat,
                    "actual_priority": t.get("priority"),
                    "predicted_priority": pred_pri,
                })

    return {
        "category_model_loaded": bool(ml_service.model and ml_service.vectorizer),
        "priority_model_loaded": bool(priority_service.model and priority_service.vectorizer),
        "category_eval": cat_eval,
        "priority_eval": pri_eval,
        "live_compared": compared,
        "live_cat_agreement_pct": round((cat_matches / compared) * 100, 1) if compared else None,
        "live_pri_agreement_pct": round((pri_matches / compared) * 100, 1) if compared else None,
        "chatbot_requests": chatbot_count,
        "classify_requests": classify_count,
        "recent_predictions": recent_predictions,
        "ai_logs": ai_logs[:20],
    }


def export_dataset_rows(dataset):
    if dataset == "companies":
        rows = list_companies()
        headers = ["id", "name", "slug", "domain", "status", "plan_name", "subscription_status", "user_count", "created_at"]
    elif dataset == "users":
        rows = list_platform_users()
        headers = ["id", "name", "email", "role", "status", "company_id", "company_name"]
    elif dataset == "tickets":
        rows = list_platform_tickets()
        headers = ["id", "ticket_number", "title", "category", "priority", "status", "company_name", "requester_email", "technician_email", "created_at"]
    elif dataset == "billing":
        rows = list_billing_records()
        headers = ["id", "company_name", "amount", "currency", "status", "description", "issued_on", "due_on"]
    elif dataset == "audit_logs":
        rows = list_audit_logs(limit=1000)
        headers = ["id", "actor_name", "actor_email", "action", "category", "target_type", "target_id", "details", "ip_address", "created_at"]
    else:
        raise ValueError("Unsupported dataset.")
    return headers, rows


def create_backup_snapshot(created_by="super_admin"):
    os.makedirs(BACKUP_DIR, exist_ok=True)
    stamp = datetime.now().strftime("%Y%m%d_%H%M%S")
    filename = f"smartdesk_backup_{stamp}.json"
    filepath = os.path.join(BACKUP_DIR, filename)

    payload = {
        "generated_at": datetime.now().isoformat(),
        "created_by": created_by,
        "companies": list_companies(),
        "plans": list_plans(),
        "subscriptions": list_subscriptions(),
        "users": list_platform_users(),
        "tickets": list_platform_tickets(),
        "billing_records": list_billing_records(),
    }

    with open(filepath, "w", encoding="utf-8") as fh:
        json.dump(payload, fh, indent=2, default=str)

    return filename


def list_backups():
    if not os.path.isdir(BACKUP_DIR):
        return []
    files = []
    for name in sorted(os.listdir(BACKUP_DIR), reverse=True):
        if name.endswith(".json"):
            full = os.path.join(BACKUP_DIR, name)
            stat = os.stat(full)
            files.append({
                "filename": name,
                "size_kb": round(stat.st_size / 1024, 1),
                "created_at": datetime.fromtimestamp(stat.st_mtime).strftime("%Y-%m-%d %H:%M:%S"),
            })
    return files


def delete_backup(filename):
    safe_name = os.path.basename(filename)
    full = os.path.join(BACKUP_DIR, safe_name)
    if os.path.isfile(full) and safe_name.endswith(".json"):
        os.remove(full)
        return True
    return False

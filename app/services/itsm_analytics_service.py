from collections import Counter, defaultdict
from datetime import datetime
from app.services import ml_service, priority_service


URGENCY_KEYWORDS = {
    "urgent", "asap", "immediately", "critical", "down", "outage",
    "blocked", "broken", "cannot work", "frustrated", "unacceptable",
    "crash", "crashed", "stuck", "failed", "failing", "emergency"
}


def classify_ticket_text(text):
    """Run real ML models for category + priority + confidence + suggestions."""
    clean_text = (text or "").strip()
    result = {
        "category": None,
        "category_confidence": None,
        "priority": None,
        "priority_confidence": None,
        "suggestions": [],
        "diagnosis": None,
        "model_available": bool(ml_service.model and ml_service.vectorizer),
        "priority_model_available": bool(priority_service.model and priority_service.vectorizer),
    }

    if not clean_text:
        return result

    if ml_service.model and ml_service.vectorizer:
        try:
            vec = ml_service.vectorizer.transform([clean_text])
            pred_cat = ml_service.model.predict(vec)[0]
            result["category"] = str(pred_cat)
            if hasattr(ml_service.model, "predict_proba"):
                prob = float(ml_service.model.predict_proba(vec).max())
                result["category_confidence"] = round(prob * 100, 1)

            analysis = ml_service.analyze_ticket_ml(clean_text)
            result["diagnosis"] = analysis.get("answer")
            result["suggestions"] = analysis.get("suggestions", [])
        except Exception:
            pass

    if priority_service.model and priority_service.vectorizer:
        try:
            pvec = priority_service.vectorizer.transform([clean_text])
            pred_pri = priority_service.model.predict(pvec)[0]
            result["priority"] = str(pred_pri)
            if hasattr(priority_service.model, "predict_proba"):
                pprob = float(priority_service.model.predict_proba(pvec).max())
                result["priority_confidence"] = round(pprob * 100, 1)
        except Exception:
            pass

    return result


def evaluate_sla_status(ticket, now=None):
    """Evaluate real SLA status and remaining minutes from resolution_due."""
    now = now or datetime.now()
    status = (ticket.get("status") or "Open").strip()
    due = ticket.get("resolution_due")

    if status in ("Resolved", "Closed"):
        return {
            "label": "Completed",
            "level": "resolved",
            "minutes_remaining": None,
            "breached": False,
            "due_iso": due.isoformat() if due else None,
        }

    if not due:
        return {
            "label": "No SLA",
            "level": "neutral",
            "minutes_remaining": None,
            "breached": False,
            "due_iso": None,
        }

    diff_minutes = int((due - now).total_seconds() // 60)
    if diff_minutes < 0:
        return {
            "label": "Breached",
            "level": "breached",
            "minutes_remaining": diff_minutes,
            "breached": True,
            "due_iso": due.isoformat(),
        }
    if diff_minutes <= 60:
        return {
            "label": "At Risk",
            "level": "warning",
            "minutes_remaining": diff_minutes,
            "breached": False,
            "due_iso": due.isoformat(),
        }
    if diff_minutes <= 240:
        return {
            "label": "Watch",
            "level": "watch",
            "minutes_remaining": diff_minutes,
            "breached": False,
            "due_iso": due.isoformat(),
        }
    return {
        "label": "On Track",
        "level": "ok",
        "minutes_remaining": diff_minutes,
        "breached": False,
        "due_iso": due.isoformat(),
    }


def detect_urgency_signal(ticket):
    """Transparent keyword/escalation signal (not a trained sentiment model)."""
    text = f"{ticket.get('title', '')} {ticket.get('description', '')}".lower()
    matched = [kw for kw in URGENCY_KEYWORDS if kw in text]
    escalated = bool(ticket.get("escalated"))
    priority = (ticket.get("priority") or "").lower()

    if escalated or priority == "critical" or len(matched) >= 2:
        return {"signal": "High Urgency / Frustration Risk", "level": "danger", "matches": matched}
    if len(matched) == 1 or priority == "high":
        return {"signal": "Elevated Attention", "level": "warning", "matches": matched}
    return {"signal": "Neutral", "level": "neutral", "matches": matched}


def recommend_technicians(ticket, technicians, all_tickets):
    """Recommend best technicians using real team match + current open workload."""
    category = (ticket.get("category") or "").lower().strip()
    team_map = {
        "hardware": "Hardware",
        "software": "Software",
        "network": "Networking",
        "networking": "Networking",
        "vpn": "Networking",
        "email": "Software",
        "password": "Software",
        "access / login": "Software",
    }
    target_team = team_map.get(category, "")

    active_counts = Counter()
    resolved_counts = Counter()
    for t in all_tickets:
        tech_id = t.get("assigned_to")
        if tech_id:
            if (t.get("status") or "") in ("Resolved", "Closed"):
                resolved_counts[tech_id] += 1
            else:
                active_counts[tech_id] += 1

    ranked = []
    for tech in technicians:
        tid = tech.get("id")
        team = tech.get("team") or "General"
        active = active_counts[tid]
        resolved = resolved_counts[tid]
        team_match = bool(target_team and team.lower() == target_team.lower())
        score = (100 if team_match else 40) - (active * 12) + min(resolved * 3, 15)
        ranked.append({
            "id": tid,
            "name": tech.get("name"),
            "email": tech.get("email"),
            "team": team,
            "team_match": team_match,
            "active_tickets": active,
            "resolved_tickets": resolved,
            "score": score,
        })

    ranked.sort(key=lambda x: (-x["score"], x["active_tickets"], x["name"] or ""))
    return ranked


def compute_dashboard_metrics(tickets, users):
    """Compute real KPIs, trends, SLA risk list, and operational insights."""
    now = datetime.now()
    total = len(tickets)
    open_count = sum(1 for t in tickets if t.get("status") == "Open")
    in_progress_count = sum(1 for t in tickets if t.get("status") == "In Progress")
    resolved_count = sum(1 for t in tickets if t.get("status") in ("Resolved", "Closed"))

    overdue_tickets = []
    at_risk_tickets = []
    critical_incidents = []
    resolution_durations_hrs = []

    date_counts = defaultdict(int)
    category_counts = Counter()
    priority_counts = Counter()
    status_counts = Counter()

    for t in tickets:
        st = t.get("status") or "Open"
        pr = t.get("priority") or "Medium"
        cat = t.get("category") or "General"
        status_counts[st] += 1
        priority_counts[pr] += 1
        category_counts[cat] += 1

        created = t.get("created_at")
        if created:
            date_counts[created.strftime("%Y-%m-%d")] += 1

        updated = t.get("updated_at")
        if st in ("Resolved", "Closed") and created and updated and updated >= created:
            resolution_durations_hrs.append((updated - created).total_seconds() / 3600.0)

        sla_info = evaluate_sla_status(t, now=now)
        t["sla_info"] = sla_info
        t["sla_breached"] = sla_info["breached"]

        if sla_info["breached"]:
            overdue_tickets.append(t)
        elif sla_info["level"] in ("warning", "watch"):
            at_risk_tickets.append(t)

        if pr in ("Critical", "High") and st not in ("Resolved", "Closed"):
            critical_incidents.append(t)

    avg_resolution_hours = (
        round(sum(resolution_durations_hrs) / len(resolution_durations_hrs), 1)
        if resolution_durations_hrs else None
    )

    non_empty_sla = [t for t in tickets if t.get("resolution_due")]
    sla_compliant_count = sum(1 for t in non_empty_sla if not t["sla_info"]["breached"])
    sla_compliance_pct = (
        round((sla_compliant_count / len(non_empty_sla)) * 100, 1)
        if non_empty_sla else None
    )

    sorted_dates = sorted(date_counts.keys())[-10:]
    trend_labels = sorted_dates
    trend_values = [date_counts[d] for d in sorted_dates]

    # Sort upcoming SLA breaches by earliest due date
    upcoming_sla = sorted(
        overdue_tickets + at_risk_tickets,
        key=lambda x: x.get("resolution_due") or now
    )[:6]

    # Real operational AI/data insights
    insights = []
    if category_counts:
        top_cat, top_cat_count = category_counts.most_common(1)[0]
        pct = round((top_cat_count / total) * 100) if total else 0
        insights.append({
            "type": "pattern",
            "title": f"Top Incident Category: {top_cat}",
            "detail": f"{top_cat_count} of {total} tickets ({pct}%) belong to {top_cat}.",
        })
    if overdue_tickets:
        insights.append({
            "type": "sla",
            "title": f"{len(overdue_tickets)} Overdue Ticket(s) Require Attention",
            "detail": "Tickets past resolution due should be prioritized or reassigned.",
        })
    unassigned = sum(1 for t in tickets if not t.get("assigned_to") and t.get("status") not in ("Resolved", "Closed"))
    if unassigned:
        insights.append({
            "type": "routing",
            "title": f"{unassigned} Unassigned Active Ticket(s)",
            "detail": "Use Intelligent Assignment on ticket detail pages to balance technician queues.",
        })
    insights.append({
        "type": "model",
        "title": "ML Auto-Triage Status",
        "detail": (
            "Category & priority ML classifiers loaded and active."
            if (ml_service.model and priority_service.model)
            else "Fallback heuristic mode active (one or more .pkl models unavailable)."
        ),
    })

    # Agent performance table from real tickets
    techs = [u for u in users if u.get("role") == "technician"]
    agent_perf = []
    for tech in techs:
        tid = tech.get("id")
        assigned = [t for t in tickets if t.get("assigned_to") == tid]
        resolved = [t for t in assigned if t.get("status") in ("Resolved", "Closed")]
        breached = [t for t in assigned if t["sla_info"]["breached"]]
        agent_perf.append({
            "id": tid,
            "name": tech.get("name"),
            "email": tech.get("email"),
            "team": tech.get("team") or "General",
            "total_assigned": len(assigned),
            "active": len(assigned) - len(resolved),
            "resolved": len(resolved),
            "breached": len(breached),
        })

    return {
        "total": total,
        "open_tickets": open_count,
        "in_progress": in_progress_count,
        "resolved": resolved_count,
        "overdue_count": len(overdue_tickets),
        "at_risk_count": len(at_risk_tickets),
        "avg_resolution_hours": avg_resolution_hours,
        "sla_compliance_pct": sla_compliance_pct,
        "category_count": dict(category_counts),
        "priority_count": dict(priority_counts),
        "status_count": dict(status_counts),
        "trend_labels": trend_labels,
        "trend_values": trend_values,
        "critical_incidents": critical_incidents[:5],
        "upcoming_sla": upcoming_sla,
        "insights": insights,
        "agent_performance": agent_perf,
        "total_tech": len(techs),
        "available_tech": len([a for a in agent_perf if a["active"] < 3]),
        "unassigned_count": unassigned,
    }

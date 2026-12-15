"""Subscription plan pricing (INR), feature synchronization, discount validation, trial & analytics logic."""
from datetime import date, datetime, timedelta
from decimal import Decimal

from app.models.saas_model import (
    create_billing_record,
    create_notification,
    get_billing_record,
    get_company,
    get_plan,
    get_subscription_by_company,
    increment_discount_redemption,
    list_billing_records,
    list_companies,
    list_company_billing_records,
    list_discounts,
    list_features,
    list_plan_history,
    list_plans,
    list_subscription_history,
    list_subscriptions,
    record_plan_history,
    record_subscription_history,
    renew_subscription,
    save_feature,
    save_plan,
    update_subscription,
)
from app.models.user_model import get_connection


def _csv_list(raw):
    if isinstance(raw, (list, tuple)):
        return [str(x).strip().lower() for x in raw if str(x).strip()]
    return [p.strip().lower() for p in str(raw or "").split(",") if p.strip()]


def sync_plan_features_to_catalogue():
    """Reflect each active plan's included_features directly onto saas_features.allowed_plans."""
    plans = [p for p in list_plans(active_only=True) if (p.get("code") or "").lower() != "legacy"]
    if not plans:
        return
    features = list_features()
    plan_codes_all = [(p.get("code") or "").strip().lower() for p in plans if p.get("code")]

    for feat in features:
        fkey = feat["feature_key"]
        allowing = [
            (p.get("code") or "").strip().lower()
            for p in plans
            if fkey in _csv_list(p.get("included_features"))
        ]
        # Keep existing legacy compatibility so existing workspaces are never unexpectedly broken.
        if len(allowing) == len(plan_codes_all):
            allowed_str = ""
        elif allowing:
            allowed_str = ",".join(allowing + ["legacy"])
        else:
            allowed_str = "legacy"

        save_feature(
            fkey,
            feat["name"],
            feat["category"],
            feat.get("description") or "",
            is_enabled=bool(feat.get("is_enabled")),
            maintenance_mode=bool(feat.get("maintenance_mode")),
            maintenance_message=feat.get("maintenance_message") or "",
            allowed_plans=allowed_str,
            rollout_mode=feat.get("rollout_mode") or "all",
            rollout_orgs=feat.get("rollout_orgs") or "",
        )


def validate_and_apply_discount(code, plan_code, base_price_inr):
    clean_code = (code or "").strip().upper()
    if not clean_code:
        raise ValueError("Enter a promotional discount code.")

    discounts = list_discounts(active_only=True)
    match = next((d for d in discounts if (d.get("code") or "").upper() == clean_code), None)
    if not match:
        raise ValueError("Discount code is invalid or inactive.")

    today = date.today()
    if match.get("valid_from") and today < match["valid_from"]:
        raise ValueError(f"Discount code {clean_code} is not valid until {match['valid_from']}.")
    if match.get("valid_until") and today > match["valid_until"]:
        raise ValueError(f"Discount code {clean_code} expired on {match['valid_until']}.")

    max_red = match.get("max_redemptions")
    if max_red is not None and int(match.get("redemption_count") or 0) >= int(max_red):
        raise ValueError(f"Discount code {clean_code} has reached its maximum redemptions.")

    applicable = _csv_list(match.get("applicable_plan_codes"))
    if applicable and (plan_code or "").strip().lower() not in applicable:
        raise ValueError(f"Discount code {clean_code} does not apply to the {plan_code} plan.")

    base = Decimal(str(base_price_inr or 0))
    val = Decimal(str(match.get("discount_value") or 0))
    if (match.get("discount_type") or "percent") == "percent":
        discount_amt = (base * val / Decimal("100")).quantize(Decimal("0.01"))
    else:
        discount_amt = min(base, val).quantize(Decimal("0.01"))
    final_amt = max(Decimal("0.00"), (base - discount_amt).quantize(Decimal("0.01")))
    return {
        "discount": match,
        "original_inr": float(base),
        "discount_inr": float(discount_amt),
        "final_inr": float(final_amt),
    }


def _org_usage_snapshot(company_id):
    conn = get_connection(); cur = conn.cursor(dictionary=True)
    cur.execute("SELECT COUNT(*) AS cnt FROM users WHERE company_id=%s", (company_id,))
    seats = int(cur.fetchone()["cnt"])
    cur.execute("SELECT COUNT(*) AS cnt FROM users WHERE company_id=%s AND role='user'", (company_id,))
    employees = int(cur.fetchone()["cnt"])
    cur.execute("SELECT COUNT(*) AS cnt FROM users WHERE company_id=%s AND role='technician'", (company_id,))
    technicians = int(cur.fetchone()["cnt"])
    cur.execute("SELECT COUNT(*) AS cnt FROM tickets WHERE company_id=%s", (company_id,))
    tickets = int(cur.fetchone()["cnt"])
    ai_calls = 0
    try:
        cur.execute(
            "SELECT COALESCE(SUM(usage_count), 0) AS cnt FROM saas_org_features WHERE company_id=%s AND feature_key IN ('ai_triage','chatbot')",
            (company_id,),
        )
        ai_calls = int(cur.fetchone()["cnt"] or 0)
    except Exception:
        ai_calls = 0
    cur.close(); conn.close()
    return {
        "seats": seats,
        "employees": employees,
        "technicians": technicians,
        "tickets": tickets,
        "ai_calls": ai_calls,
    }


def _as_date(val):
    if not val:
        return None
    if isinstance(val, datetime):
        return val.date()
    if isinstance(val, date):
        return val
    return date.fromisoformat(str(val)[:10])


def _plan_effective_inr(plan, billing_cycle="monthly", custom_price_inr=None):
    cycle = (billing_cycle or plan.get("billing_interval") or "monthly").lower()
    if plan.get("is_custom_pricing"):
        if custom_price_inr is None or str(custom_price_inr).strip() == "":
            return Decimal("0.00")
        return Decimal(str(custom_price_inr)).quantize(Decimal("0.01"))
    if cycle == "yearly":
        yr = Decimal(str(plan.get("yearly_price") or 0))
        if yr == 0 and Decimal(str(plan.get("price") or 0)) > 0:
            yr = (Decimal(str(plan["price"])) * Decimal("10")).quantize(Decimal("0.01"))
        return yr.quantize(Decimal("0.01"))
    return Decimal(str(plan.get("price") or 0)).quantize(Decimal("0.01"))


def enrich_subscription_row(sub):
    row = dict(sub)
    status = (row.get("status") or "active").lower()
    target_end = _as_date(row.get("trial_ends_on")) if status == "trialing" and row.get("trial_ends_on") else _as_date(row.get("ends_on"))
    today = date.today()
    days_to_expiry = (target_end - today).days if target_end else None

    is_expired = status == "expired" or (
        status in ("active", "trialing") and days_to_expiry is not None and days_to_expiry < 0
    )
    effective_status = "expired" if is_expired else status
    is_expiring_soon = (
        effective_status in ("active", "trialing")
        and days_to_expiry is not None
        and 0 <= days_to_expiry <= 14
    )

    cycle = (row.get("billing_cycle") or row.get("billing_interval") or "monthly").lower()
    if row.get("is_custom_pricing"):
        renewal_inr = float(row.get("custom_price_inr") or 0)
    elif cycle == "yearly":
        yr = float(row.get("yearly_price") or 0)
        renewal_inr = yr if yr > 0 else float(row.get("plan_price") or 0) * 10
    else:
        renewal_inr = float(row.get("plan_price") or 0)

    row["effective_status"] = effective_status
    row["days_to_expiry"] = days_to_expiry
    row["is_expiring_soon"] = is_expiring_soon
    row["is_expired"] = is_expired
    row["renewal_amount_inr"] = round(renewal_inr, 2)
    row["paid_revenue_inr"] = round(float(row.get("paid_revenue_inr") or 0), 2)
    row["outstanding_inr"] = round(float(row.get("outstanding_inr") or 0), 2)
    row["latest_payment_status"] = (row.get("latest_payment_status") or "none").lower()
    row["latest_payment_amount"] = round(float(row.get("latest_payment_amount") or 0), 2) if row.get("latest_payment_amount") is not None else None
    return row


def change_organization_plan(
    company_id,
    plan_id,
    billing_cycle="monthly",
    status="active",
    discount_code=None,
    custom_price_inr=None,
    ends_on=None,
    record_invoice=False,
    force_downgrade=False,
    actor_name="Super Admin",
    reason=None,
):
    company = get_company(company_id)
    if not company:
        raise ValueError("Organization not found.")
    plan = get_plan(plan_id)
    if not plan:
        raise ValueError("Subscription plan not found.")
    if not plan.get("is_active") and plan.get("code") != "legacy":
        raise ValueError("Cannot assign an inactive or archived subscription plan.")

    cycle = (billing_cycle or plan.get("billing_interval") or "monthly").lower()
    if cycle not in ("monthly", "yearly"):
        raise ValueError("Billing cycle must be monthly or yearly.")

    usage = _org_usage_snapshot(company_id)
    if not force_downgrade:
        if plan.get("seat_limit") and usage["seats"] > int(plan["seat_limit"]):
            raise ValueError(
                f"Cannot switch to {plan['name']}: organization uses {usage['seats']} seats (limit {plan['seat_limit']})."
            )
        if plan.get("employee_limit") and usage["employees"] > int(plan["employee_limit"]):
            raise ValueError(
                f"Cannot switch to {plan['name']}: organization has {usage['employees']} employees (limit {plan['employee_limit']})."
            )
        if plan.get("technician_limit") and usage["technicians"] > int(plan["technician_limit"]):
            raise ValueError(
                f"Cannot switch to {plan['name']}: organization has {usage['technicians']} technicians (limit {plan['technician_limit']})."
            )
        if plan.get("ticket_limit") and usage["tickets"] > int(plan["ticket_limit"]):
            raise ValueError(
                f"Cannot switch to {plan['name']}: organization has {usage['tickets']} tickets (limit {plan['ticket_limit']})."
            )

    prev_sub = get_subscription_by_company(company_id)
    prev_plan = get_plan(prev_sub["plan_id"]) if prev_sub and prev_sub.get("plan_id") else None

    trial_ends_on = None
    if status == "trialing":
        if not plan.get("trial_eligible"):
            raise ValueError(f"The {plan['name']} plan does not allow free trials.")
        tdays = max(1, int(plan.get("trial_days") or 14))
        trial_ends_on = date.today() + timedelta(days=tdays)
        ends_on = ends_on or trial_ends_on
    elif status == "active" and ends_on is None:
        ends_on = date.today() + timedelta(days=365 if cycle == "yearly" else 30)

    base_inr = _plan_effective_inr(plan, cycle, custom_price_inr)

    applied_code = None
    final_inr = float(base_inr)
    if discount_code and str(discount_code).strip():
        disc_res = validate_and_apply_discount(discount_code, plan.get("code"), base_inr)
        applied_code = disc_res["discount"]["code"]
        final_inr = disc_res["final_inr"]

    update_subscription(
        company_id,
        plan_id,
        status,
        ends_on=ends_on,
        billing_cycle=cycle,
        discount_code=applied_code,
        trial_ends_on=trial_ends_on,
        custom_price_inr=custom_price_inr if plan.get("is_custom_pricing") else None,
        cancellation_reason=None,
        canceled_effective_on=None,
    )

    if applied_code:
        increment_discount_redemption(applied_code)

    if record_invoice and status != "trialing" and final_inr > 0:
        from app.services.invoice_service import create_organization_invoice
        desc = f"{plan['name']} Plan ({cycle.title()})"
        if applied_code:
            desc += f" · Promo {applied_code}"
        disc_inr = max(0.0, float(base_inr) - float(final_inr))
        create_organization_invoice(
            company_id,
            float(base_inr),
            desc,
            status="issued",
            discount_inr=disc_inr,
            apply_gst=True,
            due_on=date.today() + timedelta(days=14),
            plan_id=plan["id"],
            plan_name=plan["name"],
            billing_cycle=cycle,
            billing_period_start=date.today(),
            billing_period_end=ends_on or (date.today() + timedelta(days=365 if cycle == "yearly" else 30)),
            billing_event_key=f"plan:{company_id}:{plan['id']}:{cycle}:{date.today().isoformat()}",
            actor_name=actor_name,
        )

    event_type = "assigned"
    if prev_sub and prev_plan:
        if int(prev_plan["id"]) == int(plan["id"]):
            event_type = "plan_updated"
        elif int(plan.get("display_order") or 0) > int(prev_plan.get("display_order") or 0) or float(plan.get("price") or 0) > float(prev_plan.get("price") or 0):
            event_type = "upgraded"
        else:
            event_type = "downgraded"

    record_subscription_history(
        company_id,
        company["name"],
        event_type,
        actor_name,
        subscription_id=prev_sub.get("id") if prev_sub else None,
        plan_id=plan["id"],
        plan_name=plan["name"],
        previous_status=prev_sub.get("status") if prev_sub else None,
        new_status=status,
        previous_plan_name=prev_plan.get("name") if prev_plan else None,
        new_plan_name=plan["name"],
        billing_cycle=cycle,
        amount_inr=Decimal(str(final_inr)),
        reason=reason,
        effective_date=date.today(),
        details=f"{event_type.replace('_', ' ').title()} · {plan['name']} ({cycle}), Status: {status}" + (f", Promo: {applied_code}" if applied_code else ""),
    )

    notif_title = f"Subscription {event_type.replace('_', ' ').title()}: {plan['name']}"
    notif_msg = f"Your organization's subscription is now on the {plan['name']} plan ({cycle}, status: {status})."
    if ends_on:
        notif_msg += f" Current term valid through {ends_on}."
    create_notification(company_id, notif_title, notif_msg, "subscription", actor_name)

    return {
        "company": company["name"],
        "plan": plan["name"],
        "billing_cycle": cycle,
        "status": status,
        "trial_ends_on": trial_ends_on,
        "ends_on": ends_on,
        "final_inr": final_inr,
        "discount_code": applied_code,
        "event_type": event_type,
    }


def renew_organization_subscription(company_id, days=None, custom_ends_on=None, record_invoice=False, actor_name="Super Admin"):
    company = get_company(company_id)
    if not company:
        raise ValueError("Organization not found.")
    sub = get_subscription_by_company(company_id)
    if not sub:
        raise ValueError("No subscription found for this organization.")
    plan = get_plan(sub["plan_id"])
    cycle = (sub.get("billing_cycle") or "monthly").lower()

    if custom_ends_on:
        new_end = _as_date(custom_ends_on)
        if not new_end:
            raise ValueError("Invalid renewal end date.")
        update_subscription(
            company_id,
            sub["plan_id"],
            "active",
            ends_on=new_end,
            billing_cycle=cycle,
            discount_code=sub.get("discount_code"),
            trial_ends_on=None,
            custom_price_inr=sub.get("custom_price_inr"),
            cancellation_reason=None,
            canceled_effective_on=None,
            renewed_at=date.today(),
        )
        added_label = f"through {new_end}"
    else:
        step_days = int(days) if days else (365 if cycle == "yearly" else 30)
        if step_days < 1:
            raise ValueError("Renewal duration must be at least 1 day.")
        new_end = renew_subscription(company_id, step_days)
        added_label = f"+{step_days} days (ends {new_end})"

    renewal_inr = float(_plan_effective_inr(plan, cycle, sub.get("custom_price_inr"))) if plan else 0.0
    if record_invoice and renewal_inr > 0:
        from app.services.invoice_service import create_organization_invoice
        create_organization_invoice(
            company_id,
            renewal_inr,
            f"Subscription Renewal · {plan['name']} ({cycle.title()}) · Until {new_end}",
            status="issued",
            apply_gst=True,
            due_on=date.today() + timedelta(days=14),
            plan_id=sub.get("plan_id"),
            plan_name=plan.get("name") if plan else sub.get("plan_name"),
            billing_cycle=cycle,
            billing_period_start=date.today(),
            billing_period_end=new_end,
            billing_event_key=f"renewal:{company_id}:{sub.get('plan_id')}:{new_end}",
            actor_name=actor_name,
        )

    record_subscription_history(
        company_id,
        company["name"],
        "renewed",
        actor_name,
        subscription_id=sub.get("id"),
        plan_id=sub.get("plan_id"),
        plan_name=plan.get("name") if plan else sub.get("plan_name"),
        previous_status=sub.get("status"),
        new_status="active",
        previous_plan_name=plan.get("name") if plan else None,
        new_plan_name=plan.get("name") if plan else None,
        billing_cycle=cycle,
        amount_inr=Decimal(str(renewal_inr)),
        effective_date=date.today(),
        details=f"Subscription renewed {added_label}.",
    )
    create_notification(
        company_id,
        "Subscription Renewed",
        f"Your {plan.get('name') if plan else ''} subscription has been renewed until {new_end}.",
        "subscription",
        actor_name,
    )
    return {"company": company["name"], "ends_on": new_end, "amount_inr": renewal_inr}


def cancel_organization_subscription(company_id, reason, effective_date=None, immediate=True, actor_name="Super Admin"):
    clean_reason = (reason or "").strip()
    if not clean_reason:
        raise ValueError("Please provide a cancellation reason.")
    company = get_company(company_id)
    if not company:
        raise ValueError("Organization not found.")
    sub = get_subscription_by_company(company_id)
    if not sub:
        raise ValueError("No subscription found for this organization.")

    eff_date = date.today() if immediate else (_as_date(effective_date) or _as_date(sub.get("ends_on")) or date.today())
    target_status = "canceled" if (immediate or eff_date <= date.today()) else sub.get("status", "active")
    end_date = eff_date if (immediate or not sub.get("ends_on") or eff_date < _as_date(sub.get("ends_on"))) else _as_date(sub.get("ends_on"))

    update_subscription(
        company_id,
        sub["plan_id"],
        target_status,
        ends_on=end_date,
        billing_cycle=sub.get("billing_cycle"),
        discount_code=sub.get("discount_code"),
        trial_ends_on=sub.get("trial_ends_on"),
        custom_price_inr=sub.get("custom_price_inr"),
        cancellation_reason=clean_reason[:255],
        canceled_effective_on=eff_date,
    )

    event_type = "canceled" if target_status == "canceled" else "cancellation_scheduled"
    record_subscription_history(
        company_id,
        company["name"],
        event_type,
        actor_name,
        subscription_id=sub.get("id"),
        plan_id=sub.get("plan_id"),
        plan_name=sub.get("plan_name"),
        previous_status=sub.get("status"),
        new_status=target_status,
        previous_plan_name=sub.get("plan_name"),
        new_plan_name=sub.get("plan_name"),
        billing_cycle=sub.get("billing_cycle"),
        reason=clean_reason[:255],
        effective_date=eff_date,
        details=f"Subscription {event_type.replace('_', ' ')} effective {eff_date}. Reason: {clean_reason[:180]}",
    )
    create_notification(
        company_id,
        "Subscription Cancellation Notice",
        f"Your {sub.get('plan_name') or ''} subscription is marked {target_status} effective {eff_date}. Reason: {clean_reason}",
        "subscription",
        actor_name,
    )
    return {"company": company["name"], "status": target_status, "effective_date": eff_date, "reason": clean_reason}


def manage_organization_trial(
    company_id,
    action,
    days=14,
    plan_id=None,
    billing_cycle="monthly",
    discount_code=None,
    custom_price_inr=None,
    record_invoice=True,
    actor_name="Super Admin",
):
    company = get_company(company_id)
    if not company:
        raise ValueError("Organization not found.")
    sub = get_subscription_by_company(company_id)

    if action == "start_trial":
        target_plan_id = plan_id or (sub.get("plan_id") if sub else None)
        if not target_plan_id:
            eligible = [p for p in list_plans(active_only=True) if p.get("trial_eligible") and p.get("code") != "legacy"]
            if not eligible:
                raise ValueError("No trial-eligible subscription plan available.")
            target_plan_id = eligible[0]["id"]
        plan = get_plan(target_plan_id)
        if not plan:
            raise ValueError("Subscription plan not found.")
        if not plan.get("trial_eligible"):
            raise ValueError(f"The {plan['name']} plan is not eligible for trials.")
        trial_days = max(1, int(days or plan.get("trial_days") or 14))
        trial_end = date.today() + timedelta(days=trial_days)
        update_subscription(
            company_id,
            plan["id"],
            "trialing",
            ends_on=trial_end,
            billing_cycle=billing_cycle or "monthly",
            discount_code=None,
            trial_ends_on=trial_end,
            custom_price_inr=None,
            cancellation_reason=None,
            canceled_effective_on=None,
        )
        record_subscription_history(
            company_id,
            company["name"],
            "trial_started",
            actor_name,
            subscription_id=sub.get("id") if sub else None,
            plan_id=plan["id"],
            plan_name=plan["name"],
            previous_status=sub.get("status") if sub else None,
            new_status="trialing",
            new_plan_name=plan["name"],
            billing_cycle=billing_cycle or "monthly",
            effective_date=date.today(),
            details=f"Started {trial_days}-day trial through {trial_end}.",
        )
        create_notification(
            company_id,
            f"Trial Activated: {plan['name']}",
            f"Your {trial_days}-day trial of SmartDesk AI {plan['name']} is active until {trial_end}.",
            "subscription",
            actor_name,
        )
        return {"message": f"Started {trial_days}-day trial on {plan['name']} until {trial_end}.", "trial_ends_on": trial_end}

    if not sub:
        raise ValueError("Organization has no subscription to manage.")
    plan = get_plan(plan_id or sub["plan_id"])

    if action == "extend_trial":
        add_days = max(1, int(days or 7))
        cur_end = _as_date(sub.get("trial_ends_on")) or _as_date(sub.get("ends_on")) or date.today()
        base = cur_end if cur_end >= date.today() else date.today()
        new_end = base + timedelta(days=add_days)
        update_subscription(
            company_id,
            sub["plan_id"],
            "trialing",
            ends_on=new_end,
            billing_cycle=sub.get("billing_cycle"),
            discount_code=sub.get("discount_code"),
            trial_ends_on=new_end,
            custom_price_inr=sub.get("custom_price_inr"),
            cancellation_reason=None,
            canceled_effective_on=None,
        )
        record_subscription_history(
            company_id,
            company["name"],
            "trial_extended",
            actor_name,
            subscription_id=sub.get("id"),
            plan_id=sub.get("plan_id"),
            plan_name=sub.get("plan_name"),
            previous_status=sub.get("status"),
            new_status="trialing",
            new_plan_name=sub.get("plan_name"),
            billing_cycle=sub.get("billing_cycle"),
            effective_date=date.today(),
            details=f"Extended trial by {add_days} days until {new_end}.",
        )
        create_notification(
            company_id,
            "Trial Extended",
            f"Your trial period has been extended by {add_days} days and now ends on {new_end}.",
            "subscription",
            actor_name,
        )
        return {"message": f"Trial extended until {new_end}.", "trial_ends_on": new_end}

    if action == "expire_trial":
        today = date.today()
        update_subscription(
            company_id,
            sub["plan_id"],
            "expired",
            ends_on=today,
            billing_cycle=sub.get("billing_cycle"),
            discount_code=sub.get("discount_code"),
            trial_ends_on=today,
            custom_price_inr=sub.get("custom_price_inr"),
        )
        record_subscription_history(
            company_id,
            company["name"],
            "trial_expired",
            actor_name,
            subscription_id=sub.get("id"),
            plan_id=sub.get("plan_id"),
            plan_name=sub.get("plan_name"),
            previous_status=sub.get("status"),
            new_status="expired",
            new_plan_name=sub.get("plan_name"),
            billing_cycle=sub.get("billing_cycle"),
            effective_date=today,
            details="Trial marked expired by Super Admin.",
        )
        create_notification(
            company_id,
            "Trial Expired",
            f"Your {sub.get('plan_name') or ''} trial has expired. Please upgrade to a paid plan to restore full access.",
            "subscription",
            actor_name,
        )
        return {"message": f"Trial marked expired for {company['name']}."}

    if action == "convert_trial":
        target_pid = plan_id or sub["plan_id"]
        res = change_organization_plan(
            company_id,
            target_pid,
            billing_cycle=billing_cycle or sub.get("billing_cycle") or "monthly",
            status="active",
            discount_code=discount_code,
            custom_price_inr=custom_price_inr,
            record_invoice=record_invoice,
            force_downgrade=True,
            actor_name=actor_name,
            reason="Converted trial to paid subscription",
        )
        return {"message": f"Converted {company['name']} trial to active paid {res['plan']} subscription.", "assignment": res}

    raise ValueError("Unsupported trial action.")


def send_subscription_reminder(company_id, actor_name="Super Admin"):
    company = get_company(company_id)
    if not company:
        raise ValueError("Organization not found.")
    sub = get_subscription_by_company(company_id)
    if not sub:
        raise ValueError("No subscription found for this organization.")
    enriched = enrich_subscription_row(sub)
    days_left = enriched.get("days_to_expiry")
    target_date = enriched.get("trial_ends_on") if enriched.get("status") == "trialing" and enriched.get("trial_ends_on") else enriched.get("ends_on")
    if days_left is None:
        msg = f"Reminder: Please review your {enriched.get('plan_name')} subscription billing details."
    elif days_left < 0:
        msg = f"Urgent: Your {enriched.get('plan_name')} subscription expired {abs(days_left)} day(s) ago ({target_date}). Renew to avoid disruption."
    elif days_left == 0:
        msg = f"Urgent: Your {enriched.get('plan_name')} subscription expires today ({target_date}). Renew now."
    else:
        msg = f"Renewal Reminder: Your {enriched.get('plan_name')} subscription expires in {days_left} day(s) on {target_date}."

    create_notification(company_id, "Subscription Renewal & Expiry Reminder", msg, "subscription", actor_name)
    record_subscription_history(
        company_id,
        company["name"],
        "expiry_reminder_sent",
        actor_name,
        subscription_id=sub.get("id"),
        plan_id=sub.get("plan_id"),
        plan_name=sub.get("plan_name"),
        previous_status=sub.get("status"),
        new_status=sub.get("status"),
        billing_cycle=sub.get("billing_cycle"),
        effective_date=date.today(),
        details=msg,
    )
    return {"message": f"Sent renewal reminder to {company['name']}.", "notification_message": msg}


def get_organization_subscription_detail(company_id):
    company = get_company(company_id)
    if not company:
        raise ValueError("Organization not found.")
    raw_sub = get_subscription_by_company(company_id)
    enriched = enrich_subscription_row(raw_sub) if raw_sub else None
    plan = get_plan(enriched["plan_id"]) if enriched and enriched.get("plan_id") else None
    usage = _org_usage_snapshot(company_id)
    payments = list_company_billing_records(company_id)
    history = list_subscription_history(company_id=company_id, limit=100)

    metrics = []
    if plan:
        pairs = [
            ("Employees", usage["employees"], int(plan.get("employee_limit") or 0), "users"),
            ("Technicians", usage["technicians"], int(plan.get("technician_limit") or 0), "agents"),
            ("Total Seats", usage["seats"], int(plan.get("seat_limit") or 0), "seats"),
            ("Tickets Created", usage["tickets"], int(plan.get("ticket_limit") or 0), "tickets"),
            ("AI / Chatbot Calls", usage.get("ai_calls", 0), int(plan.get("ai_chatbot_limit") or 0), "calls"),
            ("Attachment Limit", None, int(plan.get("attachment_limit_mb") or 0), "MB / file"),
        ]
        for label, used, limit_val, unit in pairs:
            pct = min(100, round((used / limit_val) * 100, 1)) if (used is not None and limit_val > 0) else 0
            metrics.append({
                "label": label,
                "used": used,
                "limit": limit_val,
                "unit": unit,
                "percent": pct,
                "over_limit": (used is not None and limit_val > 0 and used >= limit_val),
            })

    return {
        "company": company,
        "subscription": enriched,
        "plan": plan,
        "usage": usage,
        "usage_metrics": metrics,
        "billing_records": payments,
        "history": history,
    }


def compute_subscription_reports():
    raw_subs = list_subscriptions()
    companies = list_companies()
    billing = list_billing_records()

    enriched_subs = [enrich_subscription_row(s) for s in raw_subs]
    subscribed_company_ids = {int(s["company_id"]) for s in enriched_subs}
    unassigned_companies = [c for c in companies if int(c["id"]) not in subscribed_company_ids]

    counts = {
        "total_subscriptions": len(enriched_subs),
        "active": 0,
        "trialing": 0,
        "expired": 0,
        "canceled": 0,
        "pending": 0,
        "suspended": 0,
        "expiring_soon": 0,
        "unassigned_organizations": len(unassigned_companies),
    }

    for s in enriched_subs:
        eff = s["effective_status"]
        if eff == "active":
            counts["active"] += 1
        elif eff == "trialing":
            counts["trialing"] += 1
        elif eff == "expired":
            counts["expired"] += 1
        elif eff == "canceled":
            counts["canceled"] += 1
        elif eff == "past_due":
            counts["pending"] += 1
        elif eff == "suspended":
            counts["suspended"] += 1

        if s["is_expiring_soon"]:
            counts["expiring_soon"] += 1
        if s["latest_payment_status"] in ("pending", "overdue", "failed") and eff != "past_due":
            counts["pending_payments"] = counts.get("pending_payments", 0) + 1

    total_collected = round(sum(float(b.get("amount") or 0) for b in billing if b.get("status") == "paid"), 2)
    total_outstanding = round(sum(float(b.get("amount") or 0) for b in billing if b.get("status") in ("pending", "overdue", "failed")), 2)
    est_mrr = 0.0
    for s in enriched_subs:
        if s["effective_status"] == "active":
            amt = float(s.get("renewal_amount_inr") or 0)
            est_mrr += (amt / 12.0) if (s.get("billing_cycle") == "yearly") else amt

    counts["total_collected_inr"] = total_collected
    counts["total_outstanding_inr"] = total_outstanding
    counts["estimated_mrr_inr"] = round(est_mrr, 2)

    expiring_list = [
        s for s in enriched_subs
        if s["is_expiring_soon"] or s["effective_status"] in ("expired", "trialing")
    ]
    expiring_list.sort(key=lambda x: (x["days_to_expiry"] if x["days_to_expiry"] is not None else 99999))

    org_reports = []
    for s in enriched_subs:
        org_reports.append({
            "company_id": s["company_id"],
            "company_name": s["company_name"],
            "plan_name": s["plan_name"],
            "billing_cycle": s.get("billing_cycle") or "monthly",
            "status": s["status"],
            "effective_status": s["effective_status"],
            "starts_on": s.get("starts_on"),
            "ends_on": s.get("ends_on"),
            "days_to_expiry": s.get("days_to_expiry"),
            "renewal_amount_inr": s["renewal_amount_inr"],
            "paid_revenue_inr": s["paid_revenue_inr"],
            "outstanding_inr": s["outstanding_inr"],
            "latest_payment_status": s["latest_payment_status"],
            "used_seats": s.get("used_seats") or 0,
            "seat_limit": s.get("seat_limit") or 0,
            "used_tickets": s.get("used_tickets") or 0,
            "ticket_limit": s.get("ticket_limit") or 0,
            "used_ai_calls": s.get("used_ai_calls") or 0,
            "ai_chatbot_limit": s.get("ai_chatbot_limit") or 0,
        })

    return {
        "overview": counts,
        "subscriptions": enriched_subs,
        "expiring_soon": expiring_list,
        "unassigned_companies": unassigned_companies,
        "organization_reports": org_reports,
        "history": list_subscription_history(limit=120),
    }


def compute_plan_analytics():
    plans = list_plans()
    subs = list_subscriptions()
    billing = list_billing_records()

    per_plan = {}
    for p in plans:
        pid = p["id"]
        plan_subs = [s for s in subs if s.get("plan_id") == pid]
        active_subs = [s for s in plan_subs if s.get("status") in ("active", "trialing")]
        trial_subs = [s for s in plan_subs if s.get("status") == "trialing"]

        est_mrr = 0.0
        for s in active_subs:
            if s.get("status") == "trialing":
                continue
            if p.get("is_custom_pricing"):
                est_mrr += float(s.get("custom_price_inr") or 0)
            elif (s.get("billing_cycle") or "monthly") == "yearly":
                yr = float(p.get("yearly_price") or (float(p.get("price") or 0) * 10))
                est_mrr += yr / 12.0
            else:
                est_mrr += float(p.get("price") or 0)

        company_ids = {s["company_id"] for s in plan_subs}
        paid_rev = sum(
            float(b.get("amount") or 0)
            for b in billing
            if b.get("company_id") in company_ids and b.get("status") == "paid"
        )
        per_plan[pid] = {
            "plan_id": pid,
            "plan_name": p["name"],
            "plan_code": p["code"],
            "active_count": len(active_subs),
            "trial_count": len(trial_subs),
            "total_count": len(plan_subs),
            "estimated_mrr_inr": round(est_mrr, 2),
            "collected_revenue_inr": round(paid_rev, 2),
        }

    total_active = sum(v["active_count"] for v in per_plan.values())
    total_mrr = round(sum(v["estimated_mrr_inr"] for v in per_plan.values()), 2)
    total_collected = round(sum(float(b.get("amount") or 0) for b in billing if b.get("status") == "paid"), 2)
    return {
        "per_plan": per_plan,
        "breakdown": list(per_plan.values()),
        "total_active_subscriptions": total_active,
        "estimated_mrr_inr": total_mrr,
        "collected_revenue_inr": total_collected,
    }


def seed_default_inr_plans(actor_name="Super Admin"):
    existing = {p["code"].lower(): p for p in list_plans()}
    defaults = [
        {
            "name": "Starter",
            "code": "starter",
            "price": Decimal("999.00"),
            "yearly_price": Decimal("9990.00"),
            "is_custom_pricing": 0,
            "custom_pricing_label": None,
            "billing_interval": "monthly",
            "seat_limit": 25,
            "employee_limit": 20,
            "technician_limit": 5,
            "ticket_limit": 1000,
            "attachment_limit_mb": 5,
            "ai_chatbot_limit": 250,
            "features": "Core ticketing, Knowledge Base, File Attachments",
            "included_features": "ticket_management,knowledge_base,file_attachments",
            "trial_days": 14,
            "trial_eligible": 1,
            "display_order": 1,
            "is_active": 1,
            "description": "Essential IT service desk for small support teams.",
        },
        {
            "name": "Professional",
            "code": "professional",
            "price": Decimal("2499.00"),
            "yearly_price": Decimal("24990.00"),
            "is_custom_pricing": 0,
            "custom_pricing_label": None,
            "billing_interval": "monthly",
            "seat_limit": 100,
            "employee_limit": 80,
            "technician_limit": 20,
            "ticket_limit": 10000,
            "attachment_limit_mb": 25,
            "ai_chatbot_limit": 2500,
            "features": "AI triage, Chatbot, SLA escalation, Workflow automation",
            "included_features": "ticket_management,knowledge_base,file_attachments,ai_triage,chatbot,sla_escalation,automation_rules",
            "trial_days": 14,
            "trial_eligible": 1,
            "display_order": 2,
            "is_active": 1,
            "description": "Automated ITSM workflows, AI classification, and SLA governance.",
        },
        {
            "name": "Enterprise",
            "code": "enterprise",
            "price": Decimal("0.00"),
            "yearly_price": Decimal("0.00"),
            "is_custom_pricing": 1,
            "custom_pricing_label": "Custom Pricing",
            "billing_interval": "yearly",
            "seat_limit": 1000,
            "employee_limit": 800,
            "technician_limit": 200,
            "ticket_limit": 100000,
            "attachment_limit_mb": 100,
            "ai_chatbot_limit": 50000,
            "features": "Full suite, Custom SLAs, Reports & Analytics export, Dedicated limits",
            "included_features": "ticket_management,knowledge_base,file_attachments,ai_triage,chatbot,sla_escalation,automation_rules,reports_export",
            "trial_days": 30,
            "trial_eligible": 1,
            "display_order": 3,
            "is_active": 1,
            "description": "Tailored enterprise capacity, full AI/ML suite, and compliance reporting.",
        },
    ]
    created = 0
    for d in defaults:
        if d["code"] not in existing:
            pid = save_plan(d)
            record_plan_history(pid, d["name"], d["code"], "created", actor_name, None, d, "Seeded default INR plan")
            created += 1
    sync_plan_features_to_catalogue()
    return created

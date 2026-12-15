"""Organization Invoices (INR), Indian GST split, Credit Notes, Pure-Python PDF & Email Delivery Service."""
import secrets
from collections import Counter, defaultdict
from datetime import date, datetime, timedelta
from decimal import Decimal, InvalidOperation

from app.config import Config
from app.models.saas_model import (
    create_billing_record,
    create_credit_note,
    create_notification,
    find_billing_record_by_event_key,
    get_billing_record,
    get_company,
    get_plan,
    get_subscription_by_company,
    list_billing_records,
    list_companies,
    list_credit_notes,
    list_invoice_activity,
    list_payment_transactions,
    platform_setting,
    record_invoice_activity,
    save_company_billing_profile,
    update_draft_billing_record,
    update_invoice_lifecycle,
)
from app.services.billing_service import get_tax_config


def _as_date(val):
    if not val:
        return None
    if isinstance(val, datetime):
        return val.date()
    if isinstance(val, date):
        return val
    return date.fromisoformat(str(val)[:10])


def normalize_invoice_status(record):
    raw = (record.get("status") or "issued").lower()
    if raw == "pending":
        raw = "issued"
    if raw in ("issued", "partially_paid"):
        due = _as_date(record.get("due_on"))
        total = float(record.get("amount") or 0)
        paid = float(record.get("verified_paid_inr") or record.get("amount_paid_inr") or 0)
        credit = float(record.get("credit_applied_inr") or 0)
        if due and due < date.today() and (total - paid - credit) > 0.01:
            return "overdue"
    return raw


def compute_location_gst(plan_price_inr, discount_inr=0, additional_charges_inr=0, gst_rate=None, customer_state=None, customer_gstin=None, tax_cfg=None):
    tax_cfg = tax_cfg or get_tax_config()
    plan_amt = Decimal(str(plan_price_inr or 0)).quantize(Decimal("0.01"))
    disc_amt = Decimal(str(discount_inr or 0)).quantize(Decimal("0.01"))
    extra_amt = Decimal(str(additional_charges_inr or 0)).quantize(Decimal("0.01"))
    if plan_amt < 0 or disc_amt < 0 or extra_amt < 0:
        raise ValueError("Amounts, discounts, and additional charges must be non-negative.")

    subtotal = max(Decimal("0.00"), (plan_amt - disc_amt + extra_amt).quantize(Decimal("0.01")))
    eff_rate = Decimal(str(tax_cfg["gst_rate"] if gst_rate is None else gst_rate)).quantize(Decimal("0.01"))
    if eff_rate < 0 or eff_rate > 28:
        raise ValueError("GST rate must be between 0% and 28%.")

    gst_total = (subtotal * eff_rate / Decimal("100")).quantize(Decimal("0.01"))

    platform_state = (tax_cfg.get("platform_state") or "Maharashtra").strip().lower()
    platform_gstin = (tax_cfg.get("gstin") or "").strip()
    cust_state = (customer_state or "").strip().lower()
    cust_gstin = (customer_gstin or "").strip()

    # Determine intra-state (CGST+SGST) vs inter-state (IGST)
    use_igst = False
    if cust_gstin and platform_gstin and len(cust_gstin) >= 2 and len(platform_gstin) >= 2:
        use_igst = cust_gstin[:2] != platform_gstin[:2]
    elif cust_state and platform_state:
        use_igst = cust_state != platform_state
    else:
        use_igst = (tax_cfg.get("tax_mode") == "igst")

    if use_igst:
        cgst = Decimal("0.00")
        sgst = Decimal("0.00")
        igst = gst_total
        gst_mode = "igst"
    else:
        cgst = (gst_total / Decimal("2")).quantize(Decimal("0.01"))
        sgst = (gst_total - cgst).quantize(Decimal("0.01"))
        igst = Decimal("0.00")
        gst_mode = "cgst_sgst"

    total = (subtotal + gst_total).quantize(Decimal("0.01"))
    return {
        "plan_price_inr": plan_amt,
        "discount_inr": disc_amt,
        "additional_charges_inr": extra_amt,
        "subtotal_inr": subtotal,
        "gst_rate": eff_rate,
        "cgst_inr": cgst,
        "sgst_inr": sgst,
        "igst_inr": igst,
        "gst_amount_inr": gst_total,
        "total_inr": total,
        "gst_mode": gst_mode,
    }


def enrich_invoice_row(row):
    item = dict(row)
    inv_no = item.get("invoice_number") or f"SD-INV-{str(item.get('issued_on') or date.today())[:4]}-{int(item['id']):04d}"
    total = float(item.get("amount") or 0)
    verified_paid = float(item.get("verified_paid_inr") or 0)
    stored_paid = float(item.get("amount_paid_inr") or 0)
    paid = max(verified_paid, stored_paid) if (item.get("status") == "paid" or verified_paid > 0) else stored_paid
    if item.get("status") == "paid" and paid == 0:
        paid = total
    credit = float(item.get("credit_applied_inr") or 0)
    balance = max(0.0, round(total - paid - credit, 2))
    eff_status = normalize_invoice_status(item)

    item["invoice_number"] = inv_no
    item["effective_status"] = eff_status
    item["paid_inr"] = round(paid, 2)
    item["credit_applied_inr"] = round(credit, 2)
    item["balance_due_inr"] = balance
    item["subtotal_inr"] = round(float(item.get("subtotal_inr") or (total - float(item.get("gst_amount_inr") or 0))), 2)
    item["gst_amount_inr"] = round(float(item.get("gst_amount_inr") or 0), 2)
    item["cgst_inr"] = round(float(item.get("cgst_inr") or 0), 2)
    item["sgst_inr"] = round(float(item.get("sgst_inr") or 0), 2)
    item["igst_inr"] = round(float(item.get("igst_inr") or 0), 2)
    item["plan_price_inr"] = round(float(item.get("plan_price_inr") or item["subtotal_inr"]), 2)
    item["discount_inr"] = round(float(item.get("discount_inr") or 0), 2)
    item["additional_charges_inr"] = round(float(item.get("additional_charges_inr") or 0), 2)
    return item


def create_organization_invoice(
    company_id,
    plan_price_inr,
    description,
    status="issued",
    discount_inr=0,
    additional_charges_inr=0,
    apply_gst=True,
    gst_rate=None,
    due_on=None,
    plan_id=None,
    plan_name=None,
    billing_cycle=None,
    billing_period_start=None,
    billing_period_end=None,
    billing_event_key=None,
    notes=None,
    actor_name="Super Admin",
):
    company = get_company(company_id)
    if not company:
        raise ValueError("Organization not found.")

    clean_status = (status or "issued").strip().lower()
    if clean_status == "pending":
        clean_status = "issued"
    if clean_status == "paid":
        raise ValueError("Invoices cannot be created directly as Paid without a verified payment transaction.")
    if clean_status not in ("draft", "issued"):
        raise ValueError("New invoices must start in Draft or Issued status.")

    if billing_event_key:
        existing = find_billing_record_by_event_key(billing_event_key)
        if existing:
            raise ValueError(f"Duplicate invoice prevented: billing event already invoiced as {existing.get('invoice_number') or 'INV-' + str(existing['id'])}.")

    sub = get_subscription_by_company(company_id)
    resolved_plan_id = plan_id or (sub.get("plan_id") if sub else None)
    plan_obj = get_plan(resolved_plan_id) if resolved_plan_id else None
    resolved_plan_name = plan_name or (plan_obj.get("name") if plan_obj else (sub.get("plan_name") if sub else None))
    resolved_cycle = billing_cycle or (sub.get("billing_cycle") if sub else "monthly")

    tax_cfg = get_tax_config()
    breakdown = compute_location_gst(
        plan_price_inr,
        discount_inr=discount_inr,
        additional_charges_inr=additional_charges_inr,
        gst_rate=(gst_rate if apply_gst else 0),
        customer_state=company.get("billing_state"),
        customer_gstin=company.get("billing_gstin"),
        tax_cfg=tax_cfg,
    )
    if breakdown["total_inr"] <= 0:
        raise ValueError("Total invoice amount must be greater than ₹0.")

    p_start = _as_date(billing_period_start) or date.today()
    p_end = _as_date(billing_period_end) or (p_start + timedelta(days=365 if resolved_cycle == "yearly" else 30))
    due_date = _as_date(due_on) or (date.today() + timedelta(days=14))
    billing_email = company.get("billing_email") or company.get("admin_email")

    rec_id = create_billing_record(
        company_id,
        breakdown["total_inr"],
        "INR",
        clean_status,
        (description or f"{resolved_plan_name or 'Platform'} Subscription ({resolved_cycle.title()})").strip(),
        due_date,
        subscription_id=sub.get("id") if sub else None,
        plan_id=resolved_plan_id,
        plan_name=resolved_plan_name,
        billing_cycle=resolved_cycle,
        subtotal_inr=breakdown["subtotal_inr"],
        gst_rate=breakdown["gst_rate"],
        gst_amount_inr=breakdown["gst_amount_inr"],
        billing_period_start=p_start,
        billing_period_end=p_end,
        plan_price_inr=breakdown["plan_price_inr"],
        discount_inr=breakdown["discount_inr"],
        additional_charges_inr=breakdown["additional_charges_inr"],
        cgst_inr=breakdown["cgst_inr"],
        sgst_inr=breakdown["sgst_inr"],
        igst_inr=breakdown["igst_inr"],
        billing_address_snapshot=company.get("billing_address"),
        company_gstin_snapshot=company.get("billing_gstin"),
        company_state_snapshot=company.get("billing_state"),
        billing_email_snapshot=billing_email,
        billing_event_key=billing_event_key,
        notes=(notes or "").strip()[:500] or None,
        created_by=actor_name,
    )
    inv_no = f"SD-INV-{date.today().year}-{rec_id:04d}"
    record_invoice_activity(
        rec_id,
        company_id,
        "created" if clean_status == "draft" else "issued",
        f"Invoice {inv_no} created ({clean_status}) for INR {float(breakdown['total_inr']):,.2f} (GST {float(breakdown['gst_rate'])}%).",
        actor_name=actor_name,
    )
    if clean_status == "issued":
        create_notification(
            company_id,
            f"New Invoice Issued: {inv_no}",
            f"Invoice {inv_no} for INR {float(breakdown['total_inr']):,.2f} has been issued (due {due_date}).",
            "billing",
            actor_name,
        )
    return {"id": rec_id, "invoice_number": inv_no, "status": clean_status, "breakdown": {k: float(v) if isinstance(v, Decimal) else v for k, v in breakdown.items()}}


def edit_draft_invoice(record_id, payload, actor_name="Super Admin"):
    rec = get_billing_record(record_id)
    if not rec:
        raise ValueError("Invoice not found.")
    if (rec.get("status") or "").lower() != "draft":
        raise ValueError("Issued, paid, or canceled invoices are locked and cannot be edited directly. Issue a credit note or adjustment instead.")

    company = get_company(rec["company_id"])
    apply_gst = bool(payload.get("apply_gst", True))
    breakdown = compute_location_gst(
        payload.get("plan_price_inr", rec.get("plan_price_inr") or rec.get("amount")),
        discount_inr=payload.get("discount_inr", rec.get("discount_inr") or 0),
        additional_charges_inr=payload.get("additional_charges_inr", rec.get("additional_charges_inr") or 0),
        gst_rate=(payload.get("gst_rate") if apply_gst else 0),
        customer_state=company.get("billing_state") if company else rec.get("company_state_snapshot"),
        customer_gstin=company.get("billing_gstin") if company else rec.get("company_gstin_snapshot"),
    )
    if breakdown["total_inr"] <= 0:
        raise ValueError("Invoice total must be greater than ₹0.")

    due_date = _as_date(payload.get("due_on")) if payload.get("due_on") else rec.get("due_on")
    p_start = _as_date(payload.get("billing_period_start")) if payload.get("billing_period_start") else rec.get("billing_period_start")
    p_end = _as_date(payload.get("billing_period_end")) if payload.get("billing_period_end") else rec.get("billing_period_end")

    update_draft_billing_record(record_id, {
        "description": (payload.get("description") or rec.get("description") or "").strip(),
        "due_on": due_date,
        "billing_period_start": p_start,
        "billing_period_end": p_end,
        "plan_price_inr": breakdown["plan_price_inr"],
        "discount_inr": breakdown["discount_inr"],
        "additional_charges_inr": breakdown["additional_charges_inr"],
        "subtotal_inr": breakdown["subtotal_inr"],
        "gst_rate": breakdown["gst_rate"],
        "cgst_inr": breakdown["cgst_inr"],
        "sgst_inr": breakdown["sgst_inr"],
        "igst_inr": breakdown["igst_inr"],
        "gst_amount_inr": breakdown["gst_amount_inr"],
        "amount": breakdown["total_inr"],
        "notes": (payload.get("notes") or "").strip()[:500] or None,
    })
    record_invoice_activity(
        record_id,
        rec["company_id"],
        "edited",
        f"Draft invoice updated; new payable total INR {float(breakdown['total_inr']):,.2f}.",
        actor_name=actor_name,
    )
    return {"id": record_id, "total_inr": float(breakdown["total_inr"])}


def transition_invoice_status(record_id, action, reason=None, actor_name="Super Admin"):
    rec = get_billing_record(record_id)
    if not rec:
        raise ValueError("Invoice not found.")
    enriched = enrich_invoice_row(rec)
    cur = enriched["effective_status"]

    if action == "issue":
        if (rec.get("status") or "").lower() != "draft":
            raise ValueError("Only Draft invoices can be issued.")
        update_invoice_lifecycle(record_id, status="issued")
        record_invoice_activity(record_id, rec["company_id"], "issued", f"Issued invoice {enriched['invoice_number']} (Total INR {float(rec['amount']):,.2f}).", actor_name)
        create_notification(rec["company_id"], f"Invoice Issued: {enriched['invoice_number']}", f"Invoice {enriched['invoice_number']} for INR {float(rec['amount']):,.2f} is now issued.", "billing", actor_name)
        return {"message": f"Invoice {enriched['invoice_number']} issued."}

    if action == "cancel":
        if cur in ("paid", "refunded", "canceled"):
            raise ValueError(f"Cannot cancel an invoice with status '{cur}'. Use a credit note for paid invoices.")
        clean_reason = (reason or "").strip()
        if not clean_reason:
            raise ValueError("Cancellation reason is required.")
        update_invoice_lifecycle(record_id, status="canceled", cancellation_reason=clean_reason[:255])
        record_invoice_activity(record_id, rec["company_id"], "canceled", f"Cancelled invoice: {clean_reason}", actor_name)
        create_notification(rec["company_id"], f"Invoice Cancelled: {enriched['invoice_number']}", f"Invoice {enriched['invoice_number']} was cancelled. Reason: {clean_reason}", "billing", actor_name)
        return {"message": f"Invoice {enriched['invoice_number']} cancelled."}

    if action == "sync_payment_status":
        # Strictly compute Paid / Partially Paid from verified payment transactions only!
        txns = [t for t in list_payment_transactions(limit=500) if t.get("billing_record_id") == record_id and t.get("status") == "successful"]
        verified_sum = round(sum(float(t.get("amount_inr") or 0) for t in txns), 2)
        if verified_sum <= 0:
            raise ValueError("No verified payment transactions found for this invoice. Invoices cannot be marked Paid without verified payment records.")
        total = float(rec.get("amount") or 0)
        credit = float(rec.get("credit_applied_inr") or 0)
        new_status = "paid" if (verified_sum + credit + 0.01 >= total) else "partially_paid"
        update_invoice_lifecycle(record_id, status=new_status, amount_paid_inr=Decimal(str(verified_sum)))
        record_invoice_activity(record_id, rec["company_id"], "payment_recorded", f"Synced verified payments INR {verified_sum:,.2f}; status -> {new_status}.", actor_name)
        return {"message": f"Invoice synced to {new_status} from verified payments (INR {verified_sum:,.2f})."}

    raise ValueError("Unsupported invoice action.")


def issue_credit_note(record_id, amount_inr, reason, note_type="credit_note", refund_request_id=None, actor_name="Super Admin"):
    rec = get_billing_record(record_id)
    if not rec:
        raise ValueError("Invoice not found.")
    enriched = enrich_invoice_row(rec)
    if enriched["effective_status"] in ("draft", "canceled"):
        raise ValueError("Credit notes can only be issued against issued, paid, partially paid, or overdue invoices.")

    clean_reason = (reason or "").strip()
    if not clean_reason:
        raise ValueError("Reason for credit note / adjustment is required.")
    try:
        req_amt = Decimal(str(amount_inr)).quantize(Decimal("0.01"))
    except (InvalidOperation, TypeError):
        raise ValueError("Enter a valid credit note INR amount.")
    if req_amt <= 0:
        raise ValueError("Credit note amount must be greater than ₹0.")

    existing_credits = Decimal(str(sum(float(c["amount_inr"] or 0) for c in list_credit_notes(billing_record_id=record_id) if c["status"] != "void")))
    max_credit = Decimal(str(rec.get("amount") or 0))
    if existing_credits + req_amt > max_credit:
        remaining = max(Decimal("0.00"), max_credit - existing_credits)
        raise ValueError(f"Credit note exceeds invoice limit. Remaining creditable amount is INR {float(remaining):,.2f}.")

    gst_rate = Decimal(str(rec.get("gst_rate") or 0))
    if gst_rate > 0:
        sub_part = (req_amt / (Decimal("1.00") + gst_rate / Decimal("100"))).quantize(Decimal("0.01"))
        gst_part = (req_amt - sub_part).quantize(Decimal("0.01"))
    else:
        sub_part = req_amt
        gst_part = Decimal("0.00")

    cn_no = f"SD-CN-{date.today().year}-{record_id:04d}-{secrets.token_hex(2).upper()}"
    cn_id = create_credit_note({
        "credit_note_number": cn_no,
        "billing_record_id": record_id,
        "company_id": rec["company_id"],
        "refund_request_id": refund_request_id,
        "note_type": "adjustment" if note_type == "adjustment" else "credit_note",
        "subtotal_inr": sub_part,
        "gst_amount_inr": gst_part,
        "amount_inr": req_amt,
        "reason": clean_reason[:255],
        "status": "issued",
        "created_by": actor_name,
    })

    new_credit_total = existing_credits + req_amt
    paid_amt = Decimal(str(enriched["paid_inr"]))
    new_status = rec.get("status")
    if new_credit_total >= max_credit and paid_amt > 0:
        new_status = "refunded"
    elif paid_amt > 0 and (paid_amt + new_credit_total) >= max_credit and new_status == "partially_paid":
        new_status = "paid"

    update_invoice_lifecycle(record_id, status=new_status, credit_applied_inr=new_credit_total)
    record_invoice_activity(
        record_id,
        rec["company_id"],
        "credit_note_issued",
        f"Issued {cn_no} for INR {float(req_amt):,.2f}. Reason: {clean_reason}",
        actor_name=actor_name,
    )
    create_notification(
        rec["company_id"],
        f"Credit Note Issued: {cn_no}",
        f"Credit note {cn_no} for INR {float(req_amt):,.2f} has been issued against {enriched['invoice_number']}.",
        "billing",
        actor_name,
    )
    return {"id": cn_id, "credit_note_number": cn_no, "amount_inr": float(req_amt)}


def _pdf_escape(text):
    return str(text or "").replace("\\", "\\\\").replace("(", "\\(").replace(")", "\\)")


def render_invoice_pdf(record_id):
    """Build a valid multi-line %PDF-1.4 document for the invoice using Python stdlib only."""
    rec = get_billing_record(record_id)
    if not rec:
        raise ValueError("Invoice not found.")
    inv = enrich_invoice_row(rec)
    tax_cfg = get_tax_config()
    txns = [t for t in list_payment_transactions(limit=100) if t.get("billing_record_id") == record_id]
    credits = list_credit_notes(billing_record_id=record_id)
    legal_name = tax_cfg.get("legal_name") or platform_setting("platform_name") or "SmartDesk AI"
    support_email = platform_setting("support_email") or ""

    lines = []

    def add_text(x, y, text, size=10, bold=False):
        font = "F2" if bold else "F1"
        lines.append(f"BT /{font} {size} Tf 1 0 0 1 {x} {y} Tm ({_pdf_escape(text)}) Tj ET")

    def add_line(x1, y1, x2, y2):
        lines.append(f"0.8 w {x1} {y1} m {x2} {y2} l S")

    add_text(48, 785, f"{legal_name} - TAX INVOICE", 16, bold=True)
    add_text(48, 767, f"Invoice Number: {inv['invoice_number']}    |    Status: {inv['effective_status'].upper()}", 10, bold=True)
    if tax_cfg.get("gstin") or tax_cfg.get("sac_code"):
        add_text(48, 752, f"Supplier GSTIN: {tax_cfg.get('gstin') or 'Unregistered'}  |  SAC: {tax_cfg.get('sac_code') or '998314'}  |  {support_email}", 9)
    add_line(48, 742, 560, 742)

    add_text(48, 722, "Billed To:", 10, bold=True)
    add_text(48, 707, f"{inv.get('company_name') or ''}", 10, bold=True)
    addr = (inv.get("billing_address_snapshot") or inv.get("billing_address") or "Billing address not specified").replace("\n", ", ")
    add_text(48, 693, f"Address: {addr[:75]}", 9)
    add_text(48, 680, f"State: {inv.get('company_state_snapshot') or inv.get('billing_state') or '-'}  |  GSTIN: {inv.get('company_gstin_snapshot') or inv.get('billing_gstin') or 'N/A'}", 9)

    add_text(360, 722, f"Issued Date: {inv.get('issued_on')}", 9)
    add_text(360, 707, f"Due Date: {inv.get('due_on') or 'Upon Receipt'}", 9)
    if inv.get("plan_name"):
        add_text(360, 692, f"Plan: {inv.get('plan_name')} ({inv.get('billing_cycle') or 'monthly'})", 9)
    if inv.get("billing_period_start") and inv.get("billing_period_end"):
        add_text(360, 677, f"Period: {inv['billing_period_start']} to {inv['billing_period_end']}", 9)

    add_line(48, 660, 560, 660)
    add_text(48, 643, "Description / Charge Item", 10, bold=True)
    add_text(460, 643, "Amount (INR)", 10, bold=True)
    add_line(48, 635, 560, 635)

    y = 615
    add_text(48, y, f"{inv.get('description') or 'Platform Subscription'}", 10)
    add_text(460, y, f"INR {inv['plan_price_inr']:,.2f}", 10)
    y -= 20
    if inv["discount_inr"] > 0:
        add_text(48, y, "Promotional / Plan Discount", 9)
        add_text(460, y, f"- INR {inv['discount_inr']:,.2f}", 9)
        y -= 18
    if inv["additional_charges_inr"] > 0:
        add_text(48, y, "Additional Usage / Setup Charges", 9)
        add_text(460, y, f"INR {inv['additional_charges_inr']:,.2f}", 9)
        y -= 18

    add_line(48, y + 6, 560, y + 6)
    y -= 10
    add_text(310, y, "Taxable Subtotal:", 10)
    add_text(460, y, f"INR {inv['subtotal_inr']:,.2f}", 10)
    y -= 18

    if inv["igst_inr"] > 0:
        add_text(310, y, f"IGST ({float(inv.get('gst_rate') or 0):.1f}%):", 9)
        add_text(460, y, f"INR {inv['igst_inr']:,.2f}", 9)
        y -= 18
    elif inv["gst_amount_inr"] > 0:
        half_r = float(inv.get("gst_rate") or 0) / 2.0
        cgst_val = inv["cgst_inr"] if inv["cgst_inr"] > 0 else inv["gst_amount_inr"] / 2.0
        sgst_val = inv["sgst_inr"] if inv["sgst_inr"] > 0 else inv["gst_amount_inr"] / 2.0
        add_text(310, y, f"CGST ({half_r:.1f}%):", 9)
        add_text(460, y, f"INR {cgst_val:,.2f}", 9)
        y -= 16
        add_text(310, y, f"SGST ({half_r:.1f}%):", 9)
        add_text(460, y, f"INR {sgst_val:,.2f}", 9)
        y -= 18

    add_line(300, y + 6, 560, y + 6)
    y -= 12
    add_text(310, y, "Total Payable:", 12, bold=True)
    add_text(460, y, f"INR {float(inv.get('amount') or 0):,.2f}", 12, bold=True)
    y -= 20
    add_text(310, y, "Payments Verified:", 9)
    add_text(460, y, f"INR {inv['paid_inr']:,.2f}", 9)
    y -= 16
    if inv["credit_applied_inr"] > 0:
        add_text(310, y, "Credit Notes Applied:", 9)
        add_text(460, y, f"INR {inv['credit_applied_inr']:,.2f}", 9)
        y -= 16
    add_text(310, y, "Balance Due:", 10, bold=True)
    add_text(460, y, f"INR {inv['balance_due_inr']:,.2f}", 10, bold=True)

    y -= 30
    if txns:
        add_text(48, y, "Linked Payment Transactions:", 10, bold=True)
        y -= 16
        for t in txns[:5]:
            add_text(48, y, f"- {t['transaction_ref']} | {(t.get('payment_method') or '').upper()} | INR {float(t.get('amount_inr') or 0):,.2f} | {t['status']}", 9)
            y -= 14

    if credits:
        y -= 10
        add_text(48, y, "Credit Notes / Adjustments:", 10, bold=True)
        y -= 16
        for cn in credits[:4]:
            add_text(48, y, f"- {cn['credit_note_number']} | INR {float(cn['amount_inr'] or 0):,.2f} | {cn['reason'][:50]}", 9)
            y -= 14

    add_text(48, 45, "Computer-generated GST Invoice · SmartDesk AI Enterprise ITSM", 8)

    stream = "\n".join(lines).encode("latin-1", "replace")
    objs = [
        b"1 0 obj << /Type /Catalog /Pages 2 0 R >> endobj\n",
        b"2 0 obj << /Type /Pages /Kids [3 0 R] /Count 1 >> endobj\n",
        b"3 0 obj << /Type /Page /Parent 2 0 R /MediaBox [0 0 612 842] /Contents 4 0 R /Resources << /Font << /F1 5 0 R /F2 6 0 R >> >> >> endobj\n",
        f"4 0 obj << /Length {len(stream)} >> stream\n".encode("ascii") + stream + b"\nendstream endobj\n",
        b"5 0 obj << /Type /Font /Subtype /Type1 /BaseFont /Helvetica >> endobj\n",
        b"6 0 obj << /Type /Font /Subtype /Type1 /BaseFont /Helvetica-Bold >> endobj\n",
    ]
    pdf = bytearray(b"%PDF-1.4\n")
    offsets = [0]
    for obj in objs:
        offsets.append(len(pdf))
        pdf.extend(obj)
    xref_pos = len(pdf)
    pdf.extend(f"xref\n0 {len(objs) + 1}\n0000000000 65535 f \n".encode("ascii"))
    for off in offsets[1:]:
        pdf.extend(f"{off:010d} 00000 n \n".encode("ascii"))
    pdf.extend(f"trailer << /Size {len(objs) + 1} /Root 1 0 R >>\nstartxref\n{xref_pos}\n%%EOF\n".encode("ascii"))
    return bytes(pdf), f"{inv['invoice_number']}.pdf"


def email_organization_invoice(record_id, recipient_email=None, actor_name="Super Admin"):
    rec = get_billing_record(record_id)
    if not rec:
        raise ValueError("Invoice not found.")
    inv = enrich_invoice_row(rec)
    to_email = (recipient_email or rec.get("billing_email_snapshot") or rec.get("billing_email") or rec.get("admin_email") or "").strip()
    if not to_email or "@" not in to_email:
        raise ValueError("No billing contact email available for this organization. Provide a valid recipient email.")
    if not Config.MAIL_SERVER:
        raise ValueError("SMTP server (MAIL_SERVER) is not configured in backend environment variables. Configure SMTP to send invoice emails, or download the PDF invoice directly.")

    from flask_mail import Message
    from app import mail

    pdf_bytes, filename = render_invoice_pdf(record_id)
    sender = Config.MAIL_DEFAULT_SENDER or Config.MAIL_USERNAME or "noreply@smartdesk.local"
    msg = Message(
        subject=f"Invoice {inv['invoice_number']} from SmartDesk AI (INR {float(rec['amount']):,.2f})",
        sender=sender,
        recipients=[to_email],
    )
    msg.body = (
        f"Hello {rec['company_name']} Team,\n\n"
        f"Please find attached invoice {inv['invoice_number']} for {rec.get('description') or 'Platform Subscription'}.\n"
        f"Total Amount: INR {float(rec['amount']):,.2f}\n"
        f"Status: {inv['effective_status'].upper()}\n"
        f"Due Date: {rec.get('due_on') or 'Upon Receipt'}\n\n"
        f"Thank you,\nSmartDesk AI Billing"
    )
    msg.attach(filename, "application/pdf", pdf_bytes)
    mail.send(msg)

    update_invoice_lifecycle(record_id, emailed_to=to_email)
    record_invoice_activity(record_id, rec["company_id"], "emailed", f"Emailed {filename} to {to_email}.", actor_name=actor_name)
    create_notification(
        rec["company_id"],
        f"Invoice Emailed: {inv['invoice_number']}",
        f"Invoice {inv['invoice_number']} was dispatched to billing contact {to_email}.",
        "billing",
        actor_name,
    )
    return {"message": f"Invoice {inv['invoice_number']} emailed to {to_email}.", "emailed_to": to_email}


def get_invoice_full_detail(record_id):
    rec = get_billing_record(record_id)
    if not rec:
        raise ValueError("Invoice not found.")
    inv = enrich_invoice_row(rec)
    txns = [t for t in list_payment_transactions(limit=200) if t.get("billing_record_id") == record_id]
    credits = list_credit_notes(billing_record_id=record_id)
    activity = list_invoice_activity(billing_record_id=record_id, limit=100)
    tax_cfg = get_tax_config()
    return {
        "record": inv,
        "transactions": txns,
        "credit_notes": credits,
        "activity": activity,
        "tax_config": tax_cfg,
    }


def compute_invoices_dashboard(period="monthly"):
    raw_records = list_billing_records()
    invoices = [enrich_invoice_row(r) for r in raw_records]
    credits = list_credit_notes(limit=200)
    companies = list_companies()
    tax_cfg = get_tax_config()

    counts = {
        "total_invoices": len(invoices),
        "paid": 0,
        "issued": 0,
        "partially_paid": 0,
        "overdue": 0,
        "canceled": 0,
        "draft": 0,
        "refunded": 0,
        "total_billed_inr": 0.0,
        "total_collected_inr": 0.0,
        "outstanding_balance_inr": 0.0,
        "credits_issued_inr": round(sum(float(c.get("amount_inr") or 0) for c in credits if c.get("status") != "void"), 2),
    }

    period_buckets = defaultdict(lambda: {"billed_inr": 0.0, "collected_inr": 0.0, "count": 0})
    org_totals = defaultdict(lambda: {"company_id": 0, "company_name": "", "invoice_count": 0, "billed_inr": 0.0, "collected_inr": 0.0, "outstanding_inr": 0.0, "overdue_count": 0})

    for inv in invoices:
        st = inv["effective_status"]
        if st in counts:
            counts[st] += 1
        elif st == "void":
            counts["canceled"] += 1

        amt = float(inv.get("amount") or 0)
        paid = float(inv.get("paid_inr") or 0)
        bal = float(inv.get("balance_due_inr") or 0)
        if st not in ("draft", "canceled", "void"):
            counts["total_billed_inr"] += amt
            counts["total_collected_inr"] += paid
            counts["outstanding_balance_inr"] += bal

        d = _as_date(inv.get("issued_on"))
        if d:
            pkey = d.strftime("%Y") if period == "yearly" else d.strftime("%Y-%m")
            period_buckets[pkey]["count"] += 1
            if st not in ("draft", "canceled", "void"):
                period_buckets[pkey]["billed_inr"] += amt
                period_buckets[pkey]["collected_inr"] += paid

        cid = int(inv["company_id"])
        ot = org_totals[cid]
        ot["company_id"] = cid
        ot["company_name"] = inv.get("company_name") or f"Org #{cid}"
        ot["invoice_count"] += 1
        if st not in ("draft", "canceled", "void"):
            ot["billed_inr"] += amt
            ot["collected_inr"] += paid
            ot["outstanding_inr"] += bal
        if st == "overdue":
            ot["overdue_count"] += 1

    counts["total_billed_inr"] = round(counts["total_billed_inr"], 2)
    counts["total_collected_inr"] = round(counts["total_collected_inr"], 2)
    counts["outstanding_balance_inr"] = round(counts["outstanding_balance_inr"], 2)

    sorted_keys = sorted(period_buckets.keys())[-12:]
    report_rows = [
        {
            "period": k,
            "invoice_count": period_buckets[k]["count"],
            "billed_inr": round(period_buckets[k]["billed_inr"], 2),
            "collected_inr": round(period_buckets[k]["collected_inr"], 2),
        }
        for k in sorted_keys
    ]
    org_report = [
        {
            **v,
            "billed_inr": round(v["billed_inr"], 2),
            "collected_inr": round(v["collected_inr"], 2),
            "outstanding_inr": round(v["outstanding_inr"], 2),
        }
        for v in sorted(org_totals.values(), key=lambda x: x["billed_inr"], reverse=True)
    ]

    return {
        "overview": counts,
        "records": invoices,
        "credit_notes": credits,
        "companies": companies,
        "tax_config": tax_cfg,
        "reports": {
            "period": period,
            "labels": [r["period"] for r in report_rows],
            "billed_values": [r["billed_inr"] for r in report_rows],
            "collected_values": [r["collected_inr"] for r in report_rows],
            "rows": report_rows,
            "organization_reports": org_report,
        },
    }

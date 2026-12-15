"""Enterprise INR Billing, Payment Verification, GST, Refund, Reconciliation & Reporting Service."""
import hashlib
import hmac
import os
import re
import secrets
from collections import Counter, defaultdict
from datetime import date, datetime, timedelta
from decimal import Decimal, InvalidOperation

from app.models.saas_model import (
    create_billing_record,
    create_notification,
    create_payment_transaction,
    create_refund_request,
    find_payment_transaction_by_gateway_or_idempotency,
    get_billing_record,
    get_company,
    get_payment_transaction,
    get_plan,
    get_refund_request,
    get_setting_json,
    get_subscription_by_company,
    get_transaction_refund_total,
    list_billing_records,
    list_companies,
    list_payment_transactions,
    list_refund_requests,
    list_subscriptions,
    mark_billing_reconciled,
    save_setting_json,
    update_billing_status,
    update_payment_transaction_lifecycle,
    update_refund_request,
)

DEFAULT_TAX_CONFIG = {
    "gst_enabled": True,
    "gst_rate": 18.0,
    "gstin": "",
    "legal_name": "SmartDesk AI Technologies Pvt. Ltd.",
    "platform_state": "Maharashtra",
    "sac_code": "998314",
    "tax_mode": "cgst_sgst",  # cgst_sgst or igst
}

DEFAULT_PAYMENT_METHODS = {
    "upi": {"key": "upi", "label": "UPI (GPay / PhonePe / BHIM)", "enabled": True, "requires_gateway": True},
    "card": {"key": "card", "label": "Credit / Debit Cards", "enabled": True, "requires_gateway": True},
    "net_banking": {"key": "net_banking", "label": "Net Banking", "enabled": True, "requires_gateway": True},
    "bank_transfer": {"key": "bank_transfer", "label": "Bank Transfer (NEFT / RTGS / IMPS)", "enabled": True, "requires_gateway": False},
}

SENSITIVE_PAYMENT_KEYS = {
    "card_number",
    "cardnumber",
    "pan",
    "cvv",
    "cvc",
    "cvv2",
    "upi_pin",
    "mpin",
    "pin",
    "bank_password",
    "netbanking_password",
    "password",
    "secret_key",
    "key_secret",
    "razorpay_key_secret",
    "webhook_secret",
}
_PAN_LIKE_RE = re.compile(r"\b(?:\d[ -]?){13,19}\b")


def reject_sensitive_payment_fields(payload):
    """Ensure card numbers, CVVs, UPI PINs, or banking passwords are never accepted or stored."""
    if not isinstance(payload, dict):
        return
    for key, value in payload.items():
        norm_key = str(key or "").strip().lower().replace("-", "_")
        if norm_key in SENSITIVE_PAYMENT_KEYS:
            raise ValueError(f"Forbidden sensitive payment field '{key}'. Never submit card numbers, CVV, UPI PINs, or banking passwords.")
        if isinstance(value, dict):
            reject_sensitive_payment_fields(value)
        elif isinstance(value, str) and norm_key not in ("idempotency_key", "gateway_payment_id", "gateway_order_id", "transaction_ref"):
            if _PAN_LIKE_RE.search(value):
                raise ValueError("Input appears to contain a raw card/account digit sequence. Submit masked references only.")


def get_gateway_status():
    """Inspect backend environment variables without exposing secret keys."""
    key_id = (os.getenv("RAZORPAY_KEY_ID") or "").strip()
    key_secret = (os.getenv("RAZORPAY_KEY_SECRET") or "").strip()
    webhook_secret = (os.getenv("RAZORPAY_WEBHOOK_SECRET") or "").strip()
    configured = bool(key_id and key_secret)
    masked_key = f"{key_id[:6]}...{key_id[-4:]}" if len(key_id) >= 10 else ("Configured" if key_id else None)
    return {
        "provider": "razorpay",
        "configured": configured,
        "webhook_configured": bool(webhook_secret),
        "key_id_masked": masked_key,
        "message": (
            "Razorpay backend signature & webhook verification enabled."
            if configured
            else "No live payment gateway keys (RAZORPAY_KEY_ID / RAZORPAY_KEY_SECRET) are configured in backend environment variables. Online gateway charges cannot be auto-verified; offline NEFT/RTGS/IMPS bank transfers remain available."
        ),
    }


def get_tax_config():
    saved = get_setting_json("billing_tax_config", {})
    cfg = dict(DEFAULT_TAX_CONFIG)
    if isinstance(saved, dict):
        cfg.update(saved)
    cfg["gst_enabled"] = bool(cfg.get("gst_enabled", True))
    cfg["gst_rate"] = float(cfg.get("gst_rate", 18.0) if cfg["gst_enabled"] else 0.0)
    return cfg


def save_tax_config(data):
    reject_sensitive_payment_fields(data)
    gst_enabled = bool(data.get("gst_enabled", True))
    try:
        rate = float(data.get("gst_rate", 18.0))
    except (TypeError, ValueError):
        raise ValueError("Enter a valid GST percentage rate.")
    if rate < 0 or rate > 28:
        raise ValueError("GST rate must be between 0% and 28%.")
    gstin = (data.get("gstin") or "").strip().upper()[:20]
    legal_name = (data.get("legal_name") or DEFAULT_TAX_CONFIG["legal_name"]).strip()[:140]
    platform_state = (data.get("platform_state") or DEFAULT_TAX_CONFIG["platform_state"]).strip()[:80]
    sac_code = (data.get("sac_code") or "998314").strip()[:16]
    tax_mode = (data.get("tax_mode") or "cgst_sgst").strip().lower()
    if tax_mode not in ("cgst_sgst", "igst"):
        tax_mode = "cgst_sgst"
    cfg = {
        "gst_enabled": gst_enabled,
        "gst_rate": round(rate, 2),
        "gstin": gstin,
        "legal_name": legal_name,
        "platform_state": platform_state,
        "sac_code": sac_code,
        "tax_mode": tax_mode,
    }
    save_setting_json("billing_tax_config", cfg)
    return get_tax_config()


def get_payment_methods_config():
    saved = get_setting_json("payment_methods_config", {})
    result = {}
    for k, default_item in DEFAULT_PAYMENT_METHODS.items():
        item = dict(default_item)
        if isinstance(saved, dict) and isinstance(saved.get(k), dict):
            item["enabled"] = bool(saved[k].get("enabled", default_item["enabled"]))
        result[k] = item
    return result


def save_payment_methods_config(updates):
    if not isinstance(updates, dict):
        raise ValueError("Invalid payment methods payload.")
    current = get_payment_methods_config()
    for k in DEFAULT_PAYMENT_METHODS:
        if k in updates:
            val = updates[k]
            enabled = bool(val.get("enabled")) if isinstance(val, dict) else bool(val)
            current[k]["enabled"] = enabled
    if not any(v["enabled"] for v in current.values()):
        raise ValueError("At least one payment method must remain enabled.")
    save_setting_json("payment_methods_config", {k: {"enabled": v["enabled"]} for k, v in current.items()})
    return get_payment_methods_config()


def compute_gst_breakdown(amount_inr, gst_rate=None, tax_inclusive=False):
    amt = Decimal(str(amount_inr or 0)).quantize(Decimal("0.01"))
    if amt < 0:
        raise ValueError("Amount cannot be negative.")
    if gst_rate is None:
        rate = Decimal(str(get_tax_config()["gst_rate"]))
    else:
        rate = Decimal(str(gst_rate))
    if rate < 0 or rate > 28:
        raise ValueError("GST rate must be between 0% and 28%.")

    if rate == 0:
        return {
            "subtotal_inr": amt,
            "gst_rate": Decimal("0.00"),
            "gst_amount_inr": Decimal("0.00"),
            "total_inr": amt,
        }

    if tax_inclusive:
        divisor = Decimal("1.00") + (rate / Decimal("100"))
        subtotal = (amt / divisor).quantize(Decimal("0.01"))
        gst_amt = (amt - subtotal).quantize(Decimal("0.01"))
        total = amt
    else:
        subtotal = amt
        gst_amt = (subtotal * rate / Decimal("100")).quantize(Decimal("0.01"))
        total = (subtotal + gst_amt).quantize(Decimal("0.01"))

    return {
        "subtotal_inr": subtotal,
        "gst_rate": rate.quantize(Decimal("0.01")),
        "gst_amount_inr": gst_amt,
        "total_inr": total,
    }


def create_gst_invoice(
    company_id,
    amount_inr,
    description,
    status="pending",
    due_on=None,
    payment_method=None,
    apply_gst=True,
    gst_rate=None,
    tax_inclusive=False,
):
    company = get_company(company_id)
    if not company:
        raise ValueError("Organization not found.")
    if status not in ("pending", "paid", "overdue", "void", "failed"):
        raise ValueError("Invalid invoice status.")

    sub = get_subscription_by_company(company_id)
    tax = compute_gst_breakdown(
        amount_inr,
        gst_rate=gst_rate if apply_gst else 0,
        tax_inclusive=tax_inclusive,
    )
    due_date = date.fromisoformat(due_on) if isinstance(due_on, str) and due_on.strip() else (due_on if isinstance(due_on, date) else None)
    rec_id = create_billing_record(
        company_id,
        tax["total_inr"],
        "INR",
        status,
        (description or "Platform Subscription Charge").strip(),
        due_date,
        subscription_id=sub.get("id") if sub else None,
        plan_id=sub.get("plan_id") if sub else None,
        plan_name=sub.get("plan_name") if sub else None,
        billing_cycle=sub.get("billing_cycle") if sub else None,
        subtotal_inr=tax["subtotal_inr"],
        gst_rate=tax["gst_rate"],
        gst_amount_inr=tax["gst_amount_inr"],
        payment_method=payment_method,
    )
    return {
        "record_id": rec_id,
        "company_name": company["name"],
        "subtotal_inr": float(tax["subtotal_inr"]),
        "gst_rate": float(tax["gst_rate"]),
        "gst_amount_inr": float(tax["gst_amount_inr"]),
        "total_inr": float(tax["total_inr"]),
    }


def _gen_ref(prefix):
    return f"{prefix}-{datetime.now().strftime('%Y%m%d%H%M%S')}-{secrets.token_hex(3).upper()}"


def record_payment_transaction(payload, actor_name="Super Admin"):
    """Record a bank transfer/UTR settlement, pending payment intent, or failed payment attempt cleanly.

    Never marks online gateway payments as successful without backend signature/webhook verification.
    """
    reject_sensitive_payment_fields(payload)

    try:
        company_id = int(payload["company_id"])
    except (KeyError, TypeError, ValueError):
        raise ValueError("Select a valid organization.")
    company = get_company(company_id)
    if not company:
        raise ValueError("Organization not found.")

    payment_method = (payload.get("payment_method") or "bank_transfer").strip().lower()
    methods = get_payment_methods_config()
    if payment_method not in methods or not methods[payment_method]["enabled"]:
        raise ValueError(f"Payment method '{payment_method}' is disabled or unsupported.")

    requested_status = (payload.get("status") or "pending").strip().lower()
    if requested_status not in ("successful", "pending", "failed", "overdue"):
        raise ValueError("Transaction status must be successful, pending, failed, or overdue.")

    settlement_type = (payload.get("settlement_type") or "offline_settlement").strip().lower()
    gateway_status = get_gateway_status()

    # Security Guardrail: Never allow frontend/unverified claims of online gateway success!
    if requested_status == "successful" and payment_method != "bank_transfer" and settlement_type != "offline_settlement":
        if not gateway_status["configured"]:
            raise ValueError(
                "No online payment gateway is configured on the backend. Configure RAZORPAY_KEY_ID and RAZORPAY_KEY_SECRET to verify online UPI/Card/NetBanking payments, or record a Bank Transfer / NEFT UTR settlement."
            )
        raise ValueError(
            "Online gateway payments cannot be marked successful directly. Use backend payment signature verification or webhook verification."
        )

    if requested_status == "successful" and settlement_type == "offline_settlement":
        hint = (payload.get("payment_method_hint") or "").strip()
        if not hint:
            raise ValueError("Enter a Bank UTR / Reference Number for verified offline settlement.")
        verification_source = "manual_settlement"
        gateway_provider = "offline_bank"
    elif requested_status == "failed":
        verification_source = "gateway_error" if settlement_type == "online_gateway" else "manual_entry"
        gateway_provider = "razorpay" if settlement_type == "online_gateway" else "offline_bank"
    else:
        verification_source = "pending_gateway" if settlement_type == "online_gateway" else "awaiting_settlement"
        gateway_provider = "razorpay" if settlement_type == "online_gateway" else "offline_bank"

    billing_record_id = int(payload["billing_record_id"]) if str(payload.get("billing_record_id") or "").isdigit() else None
    idempotency_key = (payload.get("idempotency_key") or "").strip() or None
    gateway_payment_id = (payload.get("gateway_payment_id") or "").strip() or None

    # Prevent duplicate payment processing
    dup = find_payment_transaction_by_gateway_or_idempotency(
        gateway_payment_id=gateway_payment_id,
        idempotency_key=idempotency_key,
        billing_record_id=billing_record_id if requested_status == "successful" else None,
    )
    if dup:
        raise ValueError(
            f"Duplicate payment prevented: matches existing transaction {dup['transaction_ref']} (status: {dup['status']})."
        )

    linked_invoice = get_billing_record(billing_record_id) if billing_record_id else None
    if billing_record_id and not linked_invoice:
        raise ValueError("Linked invoice not found.")
    if linked_invoice and int(linked_invoice["company_id"]) != company_id:
        raise ValueError("Linked invoice belongs to a different organization.")

    try:
        raw_amt = Decimal(str(payload.get("amount_inr") or (linked_invoice["amount"] if linked_invoice else "0")))
    except InvalidOperation:
        raise ValueError("Enter a valid INR amount.")
    if raw_amt <= 0:
        raise ValueError("Payment amount must be greater than ₹0.")

    apply_gst = bool(payload.get("apply_gst", False)) and not linked_invoice
    tax = compute_gst_breakdown(
        raw_amt,
        gst_rate=payload.get("gst_rate") if apply_gst else (linked_invoice.get("gst_rate", 0) if linked_invoice else 0),
        tax_inclusive=bool(payload.get("tax_inclusive", False)),
    )
    if linked_invoice:
        subtotal_inr = Decimal(str(linked_invoice.get("subtotal_inr") or linked_invoice["amount"]))
        gst_rate = Decimal(str(linked_invoice.get("gst_rate") or 0))
        gst_amount_inr = Decimal(str(linked_invoice.get("gst_amount_inr") or 0))
        total_inr = raw_amt.quantize(Decimal("0.01"))
    else:
        subtotal_inr = tax["subtotal_inr"]
        gst_rate = tax["gst_rate"]
        gst_amount_inr = tax["gst_amount_inr"]
        total_inr = tax["total_inr"]

    sub = get_subscription_by_company(company_id)
    txn_ref = _gen_ref("TXN")
    reconciled_state = "matched" if (linked_invoice and requested_status == "successful" and abs(float(total_inr) - float(linked_invoice["amount"])) < 0.01) else ("mismatch" if linked_invoice and requested_status == "successful" else "unmatched")

    txn_id = create_payment_transaction({
        "transaction_ref": txn_ref,
        "gateway_provider": gateway_provider,
        "gateway_order_id": (payload.get("gateway_order_id") or "").strip() or None,
        "gateway_payment_id": gateway_payment_id,
        "gateway_signature_verified": False,
        "verification_source": verification_source,
        "company_id": company_id,
        "subscription_id": sub.get("id") if sub else None,
        "billing_record_id": billing_record_id,
        "plan_id": sub.get("plan_id") if sub else None,
        "plan_name": sub.get("plan_name") if sub else None,
        "payment_method": payment_method,
        "payment_method_hint": (payload.get("payment_method_hint") or "").strip()[:80] or None,
        "subtotal_inr": subtotal_inr,
        "gst_rate": gst_rate,
        "gst_amount_inr": gst_amount_inr,
        "amount_inr": total_inr,
        "status": requested_status,
        "failure_reason": (payload.get("failure_reason") or "").strip()[:255] or None,
        "retry_count": 0,
        "reconciliation_status": reconciled_state,
        "reconciled_by": actor_name if reconciled_state == "matched" else None,
        "is_recurring": bool(payload.get("is_recurring", False)),
        "notes": (payload.get("notes") or "").strip()[:255] or None,
        "idempotency_key": idempotency_key,
        "created_by": actor_name,
    })

    if linked_invoice and requested_status == "successful":
        update_billing_status(linked_invoice["id"], "paid")
        if reconciled_state == "matched":
            mark_billing_reconciled(linked_invoice["id"], True)
        create_notification(
            company_id,
            f"Payment Received: {txn_ref}",
            f"Payment of INR {float(total_inr):,.2f} for INV-{linked_invoice['id']} has been settled via {payment_method.replace('_', ' ').upper()}.",
            "billing",
            actor_name,
        )
    elif requested_status == "failed":
        if linked_invoice:
            update_billing_status(linked_invoice["id"], "failed")
        create_notification(
            company_id,
            f"Payment Failed: {txn_ref}",
            f"Payment attempt of INR {float(total_inr):,.2f} failed ({payload.get('failure_reason') or 'Declined'}). Please retry or settle via Bank Transfer.",
            "billing",
            actor_name,
        )

    return {"id": txn_id, "transaction_ref": txn_ref, "status": requested_status, "amount_inr": float(total_inr)}


def verify_razorpay_signature(order_id, payment_id, signature):
    secret = (os.getenv("RAZORPAY_KEY_SECRET") or "").strip()
    if not secret:
        raise ValueError(
            "Payment gateway secret key (RAZORPAY_KEY_SECRET) is not configured in backend environment variables."
        )
    if not order_id or not payment_id or not signature:
        raise ValueError("order_id, payment_id, and signature are required for verification.")
    payload = f"{order_id}|{payment_id}".encode("utf-8")
    expected = hmac.new(secret.encode("utf-8"), payload, hashlib.sha256).hexdigest()
    return hmac.compare_digest(expected, str(signature).strip())


def verify_gateway_payment(payload, actor_name="Super Admin"):
    """Verify a Razorpay payment using backend HMAC-SHA256 secret before marking paid."""
    reject_sensitive_payment_fields(payload)
    order_id = (payload.get("razorpay_order_id") or payload.get("order_id") or "").strip()
    payment_id = (payload.get("razorpay_payment_id") or payload.get("payment_id") or "").strip()
    signature = (payload.get("razorpay_signature") or payload.get("signature") or "").strip()
    txn_id = int(payload["transaction_id"]) if str(payload.get("transaction_id") or "").isdigit() else None
    billing_record_id = int(payload["billing_record_id"]) if str(payload.get("billing_record_id") or "").isdigit() else None

    if not verify_razorpay_signature(order_id, payment_id, signature):
        if txn_id:
            update_payment_transaction_lifecycle(
                txn_id,
                status="failed",
                gateway_order_id=order_id,
                gateway_payment_id=payment_id,
                gateway_signature_verified=False,
                verification_source="gateway_signature_failed",
                failure_reason="HMAC signature mismatch during backend verification.",
            )
        raise ValueError("Gateway signature verification failed. Transaction marked as failed.")

    # Prevent duplicate processing by gateway_payment_id
    existing = find_payment_transaction_by_gateway_or_idempotency(gateway_payment_id=payment_id)
    if existing and existing.get("status") == "successful" and existing.get("id") != txn_id:
        raise ValueError(f"Duplicate gateway payment ID {payment_id} already verified in {existing['transaction_ref']}.")

    if txn_id:
        txn = get_payment_transaction(txn_id)
        if not txn:
            raise ValueError("Transaction not found.")
        update_payment_transaction_lifecycle(
            txn_id,
            status="successful",
            gateway_order_id=order_id,
            gateway_payment_id=payment_id,
            gateway_signature_verified=True,
            verification_source="razorpay_hmac",
            failure_reason="",
            reconciliation_status="matched" if txn.get("billing_record_id") else "unmatched",
            reconciled_by=actor_name if txn.get("billing_record_id") else None,
        )
        if txn.get("billing_record_id"):
            update_billing_status(txn["billing_record_id"], "paid")
            mark_billing_reconciled(txn["billing_record_id"], True)
        create_notification(
            txn["company_id"],
            f"Payment Verified: {txn['transaction_ref']}",
            f"Online payment of INR {float(txn['amount_inr']):,.2f} ({payment_id}) has been verified.",
            "billing",
            actor_name,
        )
        return {"transaction_id": txn_id, "transaction_ref": txn["transaction_ref"], "verified": True}

    company_id = int(payload["company_id"]) if str(payload.get("company_id") or "").isdigit() else None
    inv = get_billing_record(billing_record_id) if billing_record_id else None
    if inv:
        company_id = int(inv["company_id"])
    if not company_id:
        raise ValueError("company_id or billing_record_id is required when creating a verified transaction.")
    amt = Decimal(str(payload.get("amount_inr") or (inv["amount"] if inv else "0")))
    if amt <= 0:
        raise ValueError("Amount must be greater than ₹0.")
    sub = get_subscription_by_company(company_id)
    txn_ref = _gen_ref("TXN")
    new_id = create_payment_transaction({
        "transaction_ref": txn_ref,
        "gateway_provider": "razorpay",
        "gateway_order_id": order_id,
        "gateway_payment_id": payment_id,
        "gateway_signature_verified": True,
        "verification_source": "razorpay_hmac",
        "company_id": company_id,
        "subscription_id": sub.get("id") if sub else None,
        "billing_record_id": billing_record_id,
        "plan_id": sub.get("plan_id") if sub else None,
        "plan_name": sub.get("plan_name") if sub else None,
        "payment_method": (payload.get("payment_method") or "upi").lower(),
        "payment_method_hint": f"Razorpay {payment_id}",
        "subtotal_inr": inv.get("subtotal_inr") if inv else amt,
        "gst_rate": inv.get("gst_rate") if inv else 0,
        "gst_amount_inr": inv.get("gst_amount_inr") if inv else 0,
        "amount_inr": amt,
        "status": "successful",
        "reconciliation_status": "matched" if inv else "unmatched",
        "reconciled_by": actor_name if inv else None,
        "created_by": actor_name,
    })
    if inv:
        update_billing_status(inv["id"], "paid")
        mark_billing_reconciled(inv["id"], True)
    create_notification(
        company_id,
        f"Payment Verified: {txn_ref}",
        f"Online payment of INR {float(amt):,.2f} ({payment_id}) has been verified.",
        "billing",
        actor_name,
    )
    return {"transaction_id": new_id, "transaction_ref": txn_ref, "verified": True}


def process_razorpay_webhook(raw_body, signature_header):
    webhook_secret = (os.getenv("RAZORPAY_WEBHOOK_SECRET") or "").strip()
    if not webhook_secret:
        raise ValueError("RAZORPAY_WEBHOOK_SECRET is not configured.")
    if not signature_header:
        raise ValueError("Missing X-Razorpay-Signature header.")
    expected = hmac.new(webhook_secret.encode("utf-8"), raw_body, hashlib.sha256).hexdigest()
    if not hmac.compare_digest(expected, signature_header.strip()):
        raise ValueError("Invalid webhook signature.")

    import json
    event = json.loads(raw_body.decode("utf-8") or "{}")
    event_name = event.get("event") or ""
    pay_entity = ((event.get("payload") or {}).get("payment") or {}).get("entity") or {}
    payment_id = pay_entity.get("id")
    order_id = pay_entity.get("order_id")

    if not payment_id:
        return {"handled": False, "event": event_name}

    existing = find_payment_transaction_by_gateway_or_idempotency(gateway_payment_id=payment_id)
    if event_name == "payment.captured" and existing:
        if existing["status"] != "successful":
            update_payment_transaction_lifecycle(
                existing["id"],
                status="successful",
                gateway_order_id=order_id,
                gateway_signature_verified=True,
                verification_source="razorpay_webhook",
                reconciliation_status="matched" if existing.get("billing_record_id") else "unmatched",
                reconciled_by="Razorpay Webhook" if existing.get("billing_record_id") else None,
            )
            if existing.get("billing_record_id"):
                update_billing_status(existing["billing_record_id"], "paid")
                mark_billing_reconciled(existing["billing_record_id"], True)
            create_notification(
                existing["company_id"],
                f"Payment Captured: {existing['transaction_ref']}",
                f"Gateway confirmed payment {payment_id} (INR {float(existing['amount_inr']):,.2f}).",
                "billing",
                "Webhook",
            )
        return {"handled": True, "event": event_name, "transaction_ref": existing["transaction_ref"]}

    if event_name == "payment.failed" and existing:
        reason = pay_entity.get("error_description") or pay_entity.get("error_reason") or "Payment failed at gateway."
        update_payment_transaction_lifecycle(
            existing["id"],
            status="failed",
            gateway_order_id=order_id,
            verification_source="razorpay_webhook",
            failure_reason=str(reason)[:255],
        )
        if existing.get("billing_record_id"):
            update_billing_status(existing["billing_record_id"], "failed")
        create_notification(
            existing["company_id"],
            f"Payment Failed: {existing['transaction_ref']}",
            f"Gateway reported payment failure: {reason}",
            "billing",
            "Webhook",
        )
        return {"handled": True, "event": event_name, "transaction_ref": existing["transaction_ref"]}

    return {"handled": False, "event": event_name}


def handle_failed_transaction(txn_id, action, actor_name="Super Admin", note=None):
    txn = get_payment_transaction(txn_id)
    if not txn:
        raise ValueError("Transaction not found.")
    if txn["status"] not in ("failed", "overdue", "pending"):
        raise ValueError("Retry and follow-up actions apply only to failed, pending, or overdue transactions.")

    if action == "send_retry_notice":
        msg = (
            f"Action Required: Payment {txn['transaction_ref']} of INR {float(txn['amount_inr']):,.2f} "
            f"is {txn['status']} ({txn.get('failure_reason') or 'Pending settlement'}). "
            f"{note or 'Please retry payment or share bank UTR reference.'}"
        )
        create_notification(txn["company_id"], f"Payment Follow-Up: {txn['transaction_ref']}", msg, "billing", actor_name)
        return {"message": f"Sent payment follow-up alert to {txn['company_name']}."}

    if action == "queue_retry":
        new_count = int(txn.get("retry_count") or 0) + 1
        update_payment_transaction_lifecycle(
            txn_id,
            status="pending",
            retry_count=new_count,
            verification_source="retry_queued",
            failure_reason=(note or f"Retry #{new_count} initiated by {actor_name}")[:255],
        )
        if txn.get("billing_record_id"):
            update_billing_status(txn["billing_record_id"], "pending")
        create_notification(
            txn["company_id"],
            f"Payment Retry Queued: {txn['transaction_ref']}",
            f"Retry #{new_count} initiated for INR {float(txn['amount_inr']):,.2f}. Pending settlement or gateway verification.",
            "billing",
            actor_name,
        )
        return {"message": f"Queued retry #{new_count} for {txn['transaction_ref']} (awaiting verification/settlement)."}

    raise ValueError("Unsupported failed payment action.")


def initiate_refund_request(txn_id, amount_inr, reason, actor_name="Super Admin"):
    txn = get_payment_transaction(txn_id)
    if not txn:
        raise ValueError("Transaction not found.")
    if txn["status"] != "successful":
        raise ValueError("Only successful payments are eligible for refunds.")
    clean_reason = (reason or "").strip()
    if not clean_reason:
        raise ValueError("Refund reason is required.")
    try:
        req_amt = Decimal(str(amount_inr or txn["amount_inr"])).quantize(Decimal("0.01"))
    except InvalidOperation:
        raise ValueError("Enter a valid refund amount in INR.")
    if req_amt <= 0:
        raise ValueError("Refund amount must be greater than ₹0.")

    already = Decimal(str(get_transaction_refund_total(txn_id)))
    txn_amt = Decimal(str(txn["amount_inr"]))
    if already + req_amt > txn_amt:
        remaining = max(Decimal("0.00"), txn_amt - already)
        raise ValueError(
            f"Duplicate or excess refund blocked. Maximum refundable remaining on {txn['transaction_ref']} is INR {float(remaining):,.2f}."
        )

    ref = _gen_ref("RFD")
    rid = create_refund_request({
        "refund_ref": ref,
        "transaction_id": txn_id,
        "billing_record_id": txn.get("billing_record_id"),
        "company_id": txn["company_id"],
        "amount_inr": req_amt,
        "reason": clean_reason[:255],
        "status": "pending",
        "requested_by": actor_name,
    })
    return {"id": rid, "refund_ref": ref, "amount_inr": float(req_amt)}


def review_refund_request(refund_id, decision, actor_name="Super Admin", review_note=None, gateway_refund_id=None):
    ref = get_refund_request(refund_id)
    if not ref:
        raise ValueError("Refund request not found.")
    if ref["status"] in ("rejected", "processed"):
        raise ValueError(f"Refund {ref['refund_ref']} has already been finalized ({ref['status']}).")

    decision = (decision or "").strip().lower()
    if decision not in ("approve", "reject", "process"):
        raise ValueError("Decision must be approve, reject, or process.")

    if decision == "reject":
        update_refund_request(refund_id, "rejected", actor_name, review_note=(review_note or "Rejected by Super Admin")[:255])
        create_notification(
            ref["company_id"],
            f"Refund Request Declined: {ref['refund_ref']}",
            f"Refund request for INR {float(ref['amount_inr']):,.2f} on {ref['transaction_ref']} was declined. {review_note or ''}",
            "billing",
            actor_name,
        )
        return {"message": f"Refund {ref['refund_ref']} rejected."}

    if decision == "approve":
        update_refund_request(refund_id, "approved", actor_name, review_note=(review_note or "Approved pending settlement")[:255])
        create_notification(
            ref["company_id"],
            f"Refund Approved: {ref['refund_ref']}",
            f"Your refund of INR {float(ref['amount_inr']):,.2f} ({ref['transaction_ref']}) has been approved for payout.",
            "billing",
            actor_name,
        )
        return {"message": f"Refund {ref['refund_ref']} approved."}

    # decision == "process"
    if ref.get("gateway_provider") == "razorpay" and not get_gateway_status()["configured"] and not (gateway_refund_id or "").strip():
        raise ValueError(
            "Online gateway is not configured to auto-disburse refunds. Enter a bank/gateway refund reference ID or configure RAZORPAY_KEY_SECRET."
        )

    update_refund_request(
        refund_id,
        "processed",
        actor_name,
        review_note=(review_note or "Refund processed")[:255],
        gateway_refund_id=(gateway_refund_id or f"BANK-REF-{ref['refund_ref']}")[:100],
    )
    total_after = get_transaction_refund_total(ref["transaction_id"])
    if total_after + 0.01 >= float(ref["txn_amount_inr"]):
        update_payment_transaction_lifecycle(ref["transaction_id"], status="refunded")
        if ref.get("billing_record_id"):
            update_billing_status(ref["billing_record_id"], "refunded")
    create_notification(
        ref["company_id"],
        f"Refund Processed: {ref['refund_ref']}",
        f"Refund of INR {float(ref['amount_inr']):,.2f} for {ref['transaction_ref']} has been processed.",
        "billing",
        actor_name,
    )
    return {"message": f"Refund {ref['refund_ref']} marked processed."}


def reconcile_transactions(actor_name="Super Admin"):
    txns = list_payment_transactions(limit=500)
    records = {r["id"]: r for r in list_billing_records()}
    summary = {"matched": 0, "mismatch": 0, "unmatched": 0}
    mismatch_details = []

    matched_invoice_ids = set()
    for t in txns:
        bid = t.get("billing_record_id")
        if not bid or bid not in records:
            update_payment_transaction_lifecycle(t["id"], reconciliation_status="unmatched")
            summary["unmatched"] += 1
            continue
        inv = records[bid]
        amt_match = abs(float(t["amount_inr"] or 0) - float(inv["amount"] or 0)) < 0.01
        status_match = (
            (t["status"] == "successful" and inv["status"] == "paid")
            or (t["status"] == "refunded" and inv["status"] == "refunded")
            or (t["status"] == inv["status"])
        )
        if t["status"] in ("successful", "refunded") and amt_match and status_match:
            update_payment_transaction_lifecycle(t["id"], reconciliation_status="matched", reconciled_by=actor_name)
            mark_billing_reconciled(bid, True)
            matched_invoice_ids.add(bid)
            summary["matched"] += 1
        elif t["status"] == "successful" and (not amt_match or inv["status"] != "paid"):
            update_payment_transaction_lifecycle(t["id"], reconciliation_status="mismatch", reconciled_by=actor_name)
            mark_billing_reconciled(bid, False)
            summary["mismatch"] += 1
            mismatch_details.append({
                "transaction_ref": t["transaction_ref"],
                "billing_record_id": bid,
                "txn_amount": float(t["amount_inr"]),
                "invoice_amount": float(inv["amount"]),
                "txn_status": t["status"],
                "invoice_status": inv["status"],
            })
        else:
            update_payment_transaction_lifecycle(t["id"], reconciliation_status="unmatched")
            summary["unmatched"] += 1

    unreconciled_paid_invoices = [
        {
            "id": r["id"],
            "company_name": r["company_name"],
            "amount": float(r["amount"] or 0),
            "issued_on": r.get("issued_on"),
        }
        for r in records.values()
        if r["status"] == "paid" and r["id"] not in matched_invoice_ids and not r.get("reconciled")
    ]
    return {
        "summary": summary,
        "mismatches": mismatch_details,
        "unreconciled_paid_invoices": unreconciled_paid_invoices,
    }


def list_recurring_billing_queue():
    subs = list_subscriptions()
    records = list_billing_records()
    tax_cfg = get_tax_config()
    today = date.today()
    queue = []

    for s in subs:
        if (s.get("status") or "") not in ("active", "past_due", "trialing"):
            continue
        cycle = (s.get("billing_cycle") or "monthly").lower()
        if s.get("is_custom_pricing"):
            base = float(s.get("custom_price_inr") or 0)
        elif cycle == "yearly":
            yr = float(s.get("yearly_price") or 0)
            base = yr if yr > 0 else float(s.get("plan_price") or 0) * 10
        else:
            base = float(s.get("plan_price") or 0)

        if base <= 0:
            continue

        ends_on = s.get("ends_on")
        days_left = (ends_on - today).days if isinstance(ends_on, date) else None
        due_soon = days_left is None or days_left <= 14

        recent_open = [
            r for r in records
            if int(r["company_id"]) == int(s["company_id"])
            and r["status"] in ("pending", "overdue")
        ]
        tax = compute_gst_breakdown(base, gst_rate=tax_cfg["gst_rate"])
        queue.append({
            "company_id": s["company_id"],
            "company_name": s["company_name"],
            "subscription_id": s["id"],
            "plan_name": s["plan_name"],
            "billing_cycle": cycle,
            "status": s["status"],
            "ends_on": ends_on,
            "days_to_expiry": days_left,
            "due_soon": due_soon,
            "base_inr": float(tax["subtotal_inr"]),
            "gst_amount_inr": float(tax["gst_amount_inr"]),
            "total_with_gst_inr": float(tax["total_inr"]),
            "has_open_invoice": len(recent_open) > 0,
        })
    return queue


def generate_recurring_invoice_for_company(company_id, actor_name="Super Admin"):
    sub = get_subscription_by_company(company_id)
    if not sub:
        raise ValueError("No subscription found for this organization.")
    plan = get_plan(sub["plan_id"])
    cycle = (sub.get("billing_cycle") or "monthly").lower()
    if plan and plan.get("is_custom_pricing"):
        base = float(sub.get("custom_price_inr") or 0)
    elif cycle == "yearly":
        yr = float(sub.get("yearly_price") or 0)
        base = yr if yr > 0 else float(sub.get("plan_price") or 0) * 10
    else:
        base = float(sub.get("plan_price") or 0)
    if base <= 0:
        raise ValueError("Custom quote amount must be set before generating a recurring INR invoice.")

    # Duplicate check: prevent generating multiple pending recurring invoices for the same cycle
    existing_open = [
        r for r in list_billing_records()
        if int(r["company_id"]) == int(company_id)
        and r["status"] == "pending"
        and r.get("issued_on") == date.today()
    ]
    if existing_open:
        raise ValueError(f"A pending invoice (INV-{existing_open[0]['id']}) was already issued today for {sub['company_name']}.")

    due = (sub["ends_on"] if isinstance(sub.get("ends_on"), date) and sub["ends_on"] >= date.today() else date.today() + timedelta(days=7))
    from app.services.invoice_service import create_organization_invoice
    period_key = date.today().strftime("%Y") if cycle == "yearly" else date.today().strftime("%Y-%m")
    res = create_organization_invoice(
        company_id,
        base,
        f"Recurring {sub['plan_name']} Renewal ({cycle.title()})",
        status="issued",
        apply_gst=True,
        due_on=due,
        plan_id=sub.get("plan_id"),
        plan_name=sub.get("plan_name"),
        billing_cycle=cycle,
        billing_period_start=date.today(),
        billing_period_end=date.today() + timedelta(days=365 if cycle == "yearly" else 30),
        billing_event_key=f"recurring:{company_id}:{cycle}:{period_key}",
        actor_name=actor_name,
    )
    return {
        "record_id": res["id"],
        "invoice_number": res["invoice_number"],
        "total_inr": res["breakdown"]["total_inr"],
    }


def compute_billing_dashboard_and_reports(period="monthly"):
    records = list_billing_records()
    txns = list_payment_transactions(limit=500)
    refunds = list_refund_requests(limit=200)
    tax_cfg = get_tax_config()
    methods_cfg = get_payment_methods_config()

    collected_inr = 0.0
    pending_inr = 0.0
    failed_inr = 0.0
    overdue_inr = 0.0
    refunded_inr = 0.0
    gst_collected_inr = 0.0

    for r in records:
        st = (r.get("status") or "pending").lower()
        amt = float(r.get("amount") or 0)
        gst_amt = float(r.get("gst_amount_inr") or 0)
        if st == "paid":
            collected_inr += amt
            gst_collected_inr += gst_amt
        elif st == "pending":
            pending_inr += amt
        elif st == "overdue":
            overdue_inr += amt
        elif st == "failed":
            failed_inr += amt
        elif st == "refunded":
            refunded_inr += amt

    for t in txns:
        if t["status"] == "failed" and not t.get("billing_record_id"):
            failed_inr += float(t.get("amount_inr") or 0)

    # Also factor partial processed refunds
    processed_refund_sum = sum(float(rf.get("amount_inr") or 0) for rf in refunds if rf.get("status") == "processed")
    net_collected = max(0.0, round(collected_inr - max(0.0, processed_refund_sum - refunded_inr), 2))
    outstanding_inr = round(pending_inr + overdue_inr, 2)

    overview = {
        "total_revenue_inr": round(collected_inr, 2),
        "net_revenue_inr": net_collected,
        "collected_payments_inr": round(collected_inr, 2),
        "pending_payments_inr": round(pending_inr, 2),
        "overdue_payments_inr": round(overdue_inr, 2),
        "failed_payments_inr": round(failed_inr, 2),
        "refunded_amount_inr": round(max(refunded_inr, processed_refund_sum), 2),
        "outstanding_amount_inr": outstanding_inr,
        "gst_collected_inr": round(gst_collected_inr, 2),
        "invoice_count": len(records),
        "transaction_count": len(txns),
        "pending_refund_count": sum(1 for rf in refunds if rf.get("status") == "pending"),
    }

    # Build period series from paid invoices + successful transactions without linked invoices
    bucket_paid = defaultdict(float)
    bucket_failed = defaultdict(float)
    bucket_count = Counter()

    def _bucket_key(dt_val):
        if not dt_val:
            return None
        d = dt_val.date() if isinstance(dt_val, datetime) else (dt_val if isinstance(dt_val, date) else date.fromisoformat(str(dt_val)[:10]))
        if period == "daily":
            return d.strftime("%Y-%m-%d")
        if period == "yearly":
            return d.strftime("%Y")
        return d.strftime("%Y-%m")

    for r in records:
        key = _bucket_key(r.get("issued_on"))
        if not key:
            continue
        st = (r.get("status") or "").lower()
        amt = float(r.get("amount") or 0)
        if st == "paid":
            bucket_paid[key] += amt
            bucket_count[key] += 1
        elif st in ("failed", "overdue"):
            bucket_failed[key] += amt

    for t in txns:
        if t.get("billing_record_id"):
            continue
        key = _bucket_key(t.get("created_at"))
        if not key:
            continue
        if t["status"] == "successful":
            bucket_paid[key] += float(t.get("amount_inr") or 0)
            bucket_count[key] += 1
        elif t["status"] == "failed":
            bucket_failed[key] += float(t.get("amount_inr") or 0)

    all_keys = sorted(set(bucket_paid.keys()) | set(bucket_failed.keys()))
    if period == "daily":
        all_keys = all_keys[-30:]
    elif period == "monthly":
        all_keys = all_keys[-12:]
    else:
        all_keys = all_keys[-5:]

    series_rows = [
        {
            "period": k,
            "collected_inr": round(bucket_paid[k], 2),
            "failed_or_overdue_inr": round(bucket_failed[k], 2),
            "paid_count": bucket_count[k],
        }
        for k in all_keys
    ]

    method_counts = Counter()
    method_totals = defaultdict(float)
    for t in txns:
        pm = (t.get("payment_method") or "bank_transfer").lower()
        method_counts[pm] += 1
        if t.get("status") == "successful":
            method_totals[pm] += float(t.get("amount_inr") or 0)

    return {
        "overview": overview,
        "records": records,
        "transactions": txns,
        "refunds": refunds,
        "companies": list_companies(),
        "tax_config": tax_cfg,
        "payment_methods": methods_cfg,
        "gateway_status": get_gateway_status(),
        "recurring_queue": list_recurring_billing_queue(),
        "reports": {
            "period": period,
            "labels": [row["period"] for row in series_rows],
            "collected_values": [row["collected_inr"] for row in series_rows],
            "failed_values": [row["failed_or_overdue_inr"] for row in series_rows],
            "rows": series_rows,
            "method_breakdown": [
                {
                    "method": k,
                    "label": methods_cfg.get(k, {}).get("label", k),
                    "count": method_counts[k],
                    "collected_inr": round(method_totals[k], 2),
                }
                for k in methods_cfg
            ],
        },
    }

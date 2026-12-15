"""Enterprise INR Revenue Analytics, Growth, GST Tax, Refund & PDF/Excel/CSV Export Service."""
import csv
import io
import zipfile
from collections import Counter, defaultdict
from datetime import date, datetime
from xml.sax.saxutils import escape as xml_escape

from app.models.saas_model import (
    list_billing_records,
    list_companies,
    list_payment_transactions,
    list_plans,
    list_refund_requests,
    list_subscription_history,
    list_subscriptions,
)
from app.services.invoice_service import enrich_invoice_row


def _as_date(val):
    if not val:
        return None
    if isinstance(val, datetime):
        return val.date()
    if isinstance(val, date):
        return val
    return date.fromisoformat(str(val)[:10])


def _indian_fy_label(d):
    start_year = d.year if d.month >= 4 else (d.year - 1)
    return f"FY {start_year}-{str((start_year + 1) % 100).zfill(2)}"


def _period_key(d, granularity):
    if not d:
        return None
    if granularity == "daily":
        return d.strftime("%Y-%m-%d")
    if granularity == "weekly":
        iso = d.isocalendar()
        return f"{iso.year}-W{iso.week:02d}"
    if granularity == "quarterly":
        q = ((d.month - 1) // 3) + 1
        return f"{d.year}-Q{q}"
    if granularity == "yearly":
        return _indian_fy_label(d)
    return d.strftime("%Y-%m")


def compute_revenue_reports(
    granularity="monthly",
    date_from=None,
    date_to=None,
    plan_id=None,
    company_id=None,
):
    if granularity not in ("daily", "weekly", "monthly", "quarterly", "yearly"):
        granularity = "monthly"

    d_from = _as_date(date_from)
    d_to = _as_date(date_to)
    target_plan_id = int(plan_id) if str(plan_id or "").isdigit() else None
    target_company_id = int(company_id) if str(company_id or "").isdigit() else None

    companies = list_companies()
    plans = list_plans()
    subs = list_subscriptions()
    raw_invoices = list_billing_records()
    raw_txns = list_payment_transactions(limit=1000)
    raw_refunds = list_refund_requests(limit=500)
    sub_history = list_subscription_history(limit=500)

    sub_by_company = {int(s["company_id"]): s for s in subs}
    company_map = {int(c["id"]): c for c in companies}
    plan_map = {int(p["id"]): p for p in plans}
    inv_by_id = {int(r["id"]): enrich_invoice_row(r) for r in raw_invoices}

    def _matches_scope(cid, pid, dt_val):
        if target_company_id and int(cid or 0) != target_company_id:
            return False
        if target_plan_id:
            eff_pid = pid or (sub_by_company.get(int(cid or 0), {}).get("plan_id") if cid else None)
            if int(eff_pid or 0) != target_plan_id:
                return False
        d = _as_date(dt_val)
        if d_from and (not d or d < d_from):
            return False
        if d_to and (not d or d > d_to):
            return False
        return True

    # Deduplicate collected revenue:
    # 1) Verified successful/refunded payment transactions from saas_payment_transactions.
    # 2) Legacy paid invoices that have NO linked successful/refunded transaction record.
    txns_by_invoice = defaultdict(list)
    for t in raw_txns:
        bid = t.get("billing_record_id")
        if bid and t.get("status") in ("successful", "refunded"):
            txns_by_invoice[int(bid)].append(t)

    collected_entries = []
    seen_txn_ids = set()

    for t in raw_txns:
        if t.get("status") not in ("successful", "refunded"):
            continue
        tid = int(t["id"])
        if tid in seen_txn_ids:
            continue
        seen_txn_ids.add(tid)
        dt = t.get("paid_at") or t.get("created_at")
        bid = t.get("billing_record_id")
        inv = inv_by_id.get(int(bid)) if bid else None
        pid = t.get("plan_id") or (inv.get("plan_id") if inv else None)
        pname = t.get("plan_name") or (inv.get("plan_name") if inv else None)
        if not _matches_scope(t["company_id"], pid, dt):
            continue
        amt = float(t.get("amount_inr") or 0)
        gst_amt = float(t.get("gst_amount_inr") or (inv.get("gst_amount_inr") if inv else 0) or 0)
        cgst = float(inv.get("cgst_inr") or 0) if inv else round(gst_amt / 2.0, 2)
        sgst = float(inv.get("sgst_inr") or 0) if inv else round(gst_amt - cgst, 2)
        igst = float(inv.get("igst_inr") or 0) if inv else 0.0
        sub_amt = float(t.get("subtotal_inr") or max(0.0, amt - gst_amt))
        disc_amt = float(inv.get("discount_inr") or 0) if inv else 0.0
        collected_entries.append({
            "source": "transaction",
            "company_id": int(t["company_id"]),
            "company_name": t.get("company_name") or company_map.get(int(t["company_id"]), {}).get("name", ""),
            "plan_id": pid,
            "plan_name": pname or (sub_by_company.get(int(t["company_id"]), {}).get("plan_name") or "Unassigned"),
            "date": _as_date(dt) or date.today(),
            "gross_inr": amt,
            "taxable_inr": sub_amt,
            "gst_inr": gst_amt,
            "cgst_inr": cgst,
            "sgst_inr": sgst,
            "igst_inr": igst,
            "discount_inr": disc_amt,
        })

    for inv in inv_by_id.values():
        if inv.get("status") != "paid":
            continue
        if txns_by_invoice.get(int(inv["id"])):
            # Already accounted via verified linked payment transaction
            continue
        dt = inv.get("paid_at") or inv.get("issued_on")
        if not _matches_scope(inv["company_id"], inv.get("plan_id"), dt):
            continue
        collected_entries.append({
            "source": "invoice_legacy",
            "company_id": int(inv["company_id"]),
            "company_name": inv.get("company_name") or company_map.get(int(inv["company_id"]), {}).get("name", ""),
            "plan_id": inv.get("plan_id"),
            "plan_name": inv.get("plan_name") or (sub_by_company.get(int(inv["company_id"]), {}).get("plan_name") or "Unassigned"),
            "date": _as_date(dt) or date.today(),
            "gross_inr": float(inv.get("amount") or 0),
            "taxable_inr": float(inv.get("subtotal_inr") or 0),
            "gst_inr": float(inv.get("gst_amount_inr") or 0),
            "cgst_inr": float(inv.get("cgst_inr") or 0),
            "sgst_inr": float(inv.get("sgst_inr") or 0),
            "igst_inr": float(inv.get("igst_inr") or 0),
            "discount_inr": float(inv.get("discount_inr") or 0),
        })

    # Refunds (processed only for net deduction; track all statuses in refund table)
    filtered_refunds = []
    processed_refund_by_org = defaultdict(float)
    processed_refund_by_plan = defaultdict(float)
    processed_refund_by_period = defaultdict(float)
    total_refunded_inr = 0.0
    for rf in raw_refunds:
        dt = rf.get("reviewed_at") or rf.get("created_at")
        cid = int(rf["company_id"])
        s_info = sub_by_company.get(cid, {})
        if not _matches_scope(cid, s_info.get("plan_id"), dt):
            continue
        filtered_refunds.append(rf)
        if rf.get("status") == "processed":
            amt = float(rf.get("amount_inr") or 0)
            total_refunded_inr += amt
            processed_refund_by_org[cid] += amt
            pid = s_info.get("plan_id")
            if pid:
                processed_refund_by_plan[int(pid)] += amt
            d_rf = _as_date(dt)
            if d_rf:
                pk = _period_key(d_rf, granularity)
                processed_refund_by_period[pk] += amt

    # Overview totals
    today = date.today()
    cur_month_key = today.strftime("%Y-%m")
    cur_fy_key = _indian_fy_label(today)

    gross_collected = sum(e["gross_inr"] for e in collected_entries)
    taxable_total = sum(e["taxable_inr"] for e in collected_entries)
    gst_collected = sum(e["gst_inr"] for e in collected_entries)
    cgst_total = sum(e["cgst_inr"] for e in collected_entries)
    sgst_total = sum(e["sgst_inr"] for e in collected_entries)
    igst_total = sum(e["igst_inr"] for e in collected_entries)
    discounts_total = sum(e["discount_inr"] for e in collected_entries)
    net_revenue = max(0.0, gross_collected - total_refunded_inr)

    monthly_revenue = sum(e["gross_inr"] for e in collected_entries if e["date"].strftime("%Y-%m") == cur_month_key)
    yearly_revenue = sum(e["gross_inr"] for e in collected_entries if _indian_fy_label(e["date"]) == cur_fy_key)

    # Outstanding & Overdue invoices (never counted as collected revenue)
    outstanding_invoices = []
    outstanding_inr = 0.0
    overdue_inr = 0.0
    outstanding_by_org = defaultdict(float)

    for inv in inv_by_id.values():
        eff = inv["effective_status"]
        if eff not in ("issued", "partially_paid", "overdue"):
            continue
        if not _matches_scope(inv["company_id"], inv.get("plan_id"), inv.get("issued_on")):
            continue
        bal = float(inv.get("balance_due_inr") or 0)
        outstanding_inr += bal
        outstanding_by_org[int(inv["company_id"])] += bal
        if eff == "overdue":
            overdue_inr += bal
        due = _as_date(inv.get("due_on"))
        days_overdue = (today - due).days if (due and due < today) else 0
        outstanding_invoices.append({
            "id": inv["id"],
            "invoice_number": inv["invoice_number"],
            "company_id": inv["company_id"],
            "company_name": inv["company_name"],
            "plan_name": inv.get("plan_name") or "-",
            "status": eff,
            "issued_on": inv.get("issued_on"),
            "due_on": inv.get("due_on"),
            "days_overdue": days_overdue,
            "total_inr": round(float(inv.get("amount") or 0), 2),
            "paid_inr": round(float(inv.get("paid_inr") or 0), 2),
            "balance_due_inr": round(bal, 2),
        })

    # Payment Status Breakdown
    payment_summary = {
        "successful": {"count": 0, "amount_inr": 0.0},
        "pending": {"count": 0, "amount_inr": 0.0},
        "failed": {"count": 0, "amount_inr": 0.0},
        "refunded": {"count": 0, "amount_inr": 0.0},
        "overdue": {"count": 0, "amount_inr": 0.0},
    }
    for t in raw_txns:
        dt = t.get("paid_at") or t.get("created_at")
        if not _matches_scope(t["company_id"], t.get("plan_id"), dt):
            continue
        st = (t.get("status") or "pending").lower()
        if st in payment_summary:
            payment_summary[st]["count"] += 1
            payment_summary[st]["amount_inr"] += float(t.get("amount_inr") or 0)
    for k in payment_summary:
        payment_summary[k]["amount_inr"] = round(payment_summary[k]["amount_inr"], 2)

    # Period Time Series + MoM & YoY growth
    period_buckets = defaultdict(lambda: {"gross_inr": 0.0, "gst_inr": 0.0, "taxable_inr": 0.0, "refunded_inr": 0.0, "txns": 0})
    month_series = defaultdict(float)
    fy_series = defaultdict(float)

    for e in collected_entries:
        pk = _period_key(e["date"], granularity)
        period_buckets[pk]["gross_inr"] += e["gross_inr"]
        period_buckets[pk]["gst_inr"] += e["gst_inr"]
        period_buckets[pk]["taxable_inr"] += e["taxable_inr"]
        period_buckets[pk]["txns"] += 1
        month_series[e["date"].strftime("%Y-%m")] += e["gross_inr"]
        fy_series[_indian_fy_label(e["date"])] += e["gross_inr"]

    for pk, ref_amt in processed_refund_by_period.items():
        period_buckets[pk]["refunded_inr"] += ref_amt

    sorted_pkeys = sorted(period_buckets.keys())
    period_rows = []
    for pk in sorted_pkeys:
        b = period_buckets[pk]
        gross = round(b["gross_inr"], 2)
        ref = round(b["refunded_inr"], 2)
        period_rows.append({
            "period": pk,
            "txn_count": b["txns"],
            "taxable_inr": round(b["taxable_inr"], 2),
            "gst_collected_inr": round(b["gst_inr"], 2),
            "gross_revenue_inr": gross,
            "refunded_inr": ref,
            "net_revenue_inr": round(max(0.0, gross - ref), 2),
        })

    # Monthly & Yearly comparative tables + growth rates
    sorted_months = sorted(month_series.keys())
    monthly_rows = [{"month": m, "revenue_inr": round(month_series[m], 2)} for m in sorted_months[-12:]]
    mom_growth_pct = None
    if len(sorted_months) >= 2:
        prev_m = month_series[sorted_months[-2]]
        curr_m = month_series[sorted_months[-1]]
        if prev_m > 0:
            mom_growth_pct = round(((curr_m - prev_m) / prev_m) * 100.0, 2)

    sorted_fys = sorted(fy_series.keys())
    yearly_rows = [{"financial_year": fy, "revenue_inr": round(fy_series[fy], 2)} for fy in sorted_fys]
    yoy_growth_pct = None
    if len(sorted_fys) >= 2:
        prev_y = fy_series[sorted_fys[-2]]
        curr_y = fy_series[sorted_fys[-1]]
        if prev_y > 0:
            yoy_growth_pct = round(((curr_y - prev_y) / prev_y) * 100.0, 2)

    # Organization-wise & Top Organizations Revenue
    org_agg = {}
    for c in companies:
        cid = int(c["id"])
        if target_company_id and cid != target_company_id:
            continue
        s = sub_by_company.get(cid, {})
        if target_plan_id and int(s.get("plan_id") or 0) != target_plan_id:
            continue
        org_agg[cid] = {
            "company_id": cid,
            "company_name": c["name"],
            "plan_name": s.get("plan_name") or "Unassigned",
            "subscription_status": s.get("status") or "none",
            "txn_count": 0,
            "gross_revenue_inr": 0.0,
            "taxable_inr": 0.0,
            "gst_inr": 0.0,
            "refunded_inr": round(processed_refund_by_org.get(cid, 0.0), 2),
            "net_revenue_inr": 0.0,
            "outstanding_inr": round(outstanding_by_org.get(cid, 0.0), 2),
        }

    for e in collected_entries:
        cid = e["company_id"]
        if cid not in org_agg:
            org_agg[cid] = {
                "company_id": cid,
                "company_name": e["company_name"],
                "plan_name": e["plan_name"],
                "subscription_status": sub_by_company.get(cid, {}).get("status", "none"),
                "txn_count": 0,
                "gross_revenue_inr": 0.0,
                "taxable_inr": 0.0,
                "gst_inr": 0.0,
                "refunded_inr": round(processed_refund_by_org.get(cid, 0.0), 2),
                "net_revenue_inr": 0.0,
                "outstanding_inr": round(outstanding_by_org.get(cid, 0.0), 2),
            }
        org_agg[cid]["txn_count"] += 1
        org_agg[cid]["gross_revenue_inr"] += e["gross_inr"]
        org_agg[cid]["taxable_inr"] += e["taxable_inr"]
        org_agg[cid]["gst_inr"] += e["gst_inr"]

    org_revenue_rows = []
    for row in org_agg.values():
        row["gross_revenue_inr"] = round(row["gross_revenue_inr"], 2)
        row["taxable_inr"] = round(row["taxable_inr"], 2)
        row["gst_inr"] = round(row["gst_inr"], 2)
        row["net_revenue_inr"] = round(max(0.0, row["gross_revenue_inr"] - row["refunded_inr"]), 2)
        org_revenue_rows.append(row)

    org_revenue_rows.sort(key=lambda x: (x["net_revenue_inr"], x["gross_revenue_inr"]), reverse=True)
    top_organizations = [r for r in org_revenue_rows if r["net_revenue_inr"] > 0][:5]

    # Plan-wise Revenue (Starter, Professional, Enterprise, custom)
    plan_agg = {}
    for p in plans:
        pid = int(p["id"])
        if target_plan_id and pid != target_plan_id:
            continue
        plan_subs = [s for s in subs if int(s.get("plan_id") or 0) == pid]
        active_paid = [s for s in plan_subs if s.get("status") == "active"]
        est_mrr = 0.0
        for s in active_paid:
            if p.get("is_custom_pricing"):
                est_mrr += float(s.get("custom_price_inr") or 0)
            elif (s.get("billing_cycle") or "monthly") == "yearly":
                yr = float(p.get("yearly_price") or (float(p.get("price") or 0) * 10))
                est_mrr += yr / 12.0
            else:
                est_mrr += float(p.get("price") or 0)
        plan_agg[pid] = {
            "plan_id": pid,
            "plan_name": p["name"],
            "plan_code": p["code"],
            "active_subscriptions": len(active_paid),
            "total_subscriptions": len(plan_subs),
            "estimated_mrr_inr": round(est_mrr, 2),
            "gross_revenue_inr": 0.0,
            "gst_inr": 0.0,
            "refunded_inr": round(processed_refund_by_plan.get(pid, 0.0), 2),
            "net_revenue_inr": 0.0,
        }

    for e in collected_entries:
        pid = int(e["plan_id"]) if e.get("plan_id") else None
        if pid and pid in plan_agg:
            plan_agg[pid]["gross_revenue_inr"] += e["gross_inr"]
            plan_agg[pid]["gst_inr"] += e["gst_inr"]

    plan_revenue_rows = []
    for pr in plan_agg.values():
        pr["gross_revenue_inr"] = round(pr["gross_revenue_inr"], 2)
        pr["gst_inr"] = round(pr["gst_inr"], 2)
        pr["net_revenue_inr"] = round(max(0.0, pr["gross_revenue_inr"] - pr["refunded_inr"]), 2)
        plan_revenue_rows.append(pr)
    plan_revenue_rows.sort(key=lambda x: x["net_revenue_inr"], reverse=True)

    # Subscription Movement Revenue (new, renewals, upgrades, downgrades, conversions)
    movement_counts = Counter()
    movement_amounts = defaultdict(float)
    for h in sub_history:
        dt = h.get("effective_date") or h.get("created_at")
        if not _matches_scope(h.get("company_id"), h.get("plan_id"), dt):
            continue
        ev = (h.get("event_type") or "").lower()
        amt = float(h.get("amount_inr") or 0)
        if ev in ("assigned", "renewed", "upgraded", "downgraded", "trial_converted", "canceled"):
            movement_counts[ev] += 1
            movement_amounts[ev] += amt

    subscription_movements = [
        {
            "event_type": ev,
            "label": {
                "assigned": "New Subscriptions",
                "renewed": "Renewals",
                "upgraded": "Upgrades",
                "downgraded": "Downgrades",
                "trial_converted": "Trial Conversions",
                "canceled": "Cancellations",
            }[ev],
            "count": movement_counts[ev],
            "amount_inr": round(movement_amounts[ev], 2),
        }
        for ev in ("assigned", "renewed", "upgraded", "downgraded", "trial_converted", "canceled")
    ]

    return {
        "filters": {
            "granularity": granularity,
            "date_from": d_from.isoformat() if d_from else "",
            "date_to": d_to.isoformat() if d_to else "",
            "plan_id": target_plan_id,
            "company_id": target_company_id,
        },
        "overview": {
            "gross_revenue_inr": round(gross_collected, 2),
            "net_revenue_inr": round(net_revenue, 2),
            "collected_payments_inr": round(gross_collected, 2),
            "monthly_revenue_inr": round(monthly_revenue, 2),
            "yearly_revenue_inr": round(yearly_revenue, 2),
            "current_month": cur_month_key,
            "current_fy": cur_fy_key,
            "outstanding_inr": round(outstanding_inr, 2),
            "overdue_inr": round(overdue_inr, 2),
            "failed_inr": payment_summary["failed"]["amount_inr"],
            "pending_inr": payment_summary["pending"]["amount_inr"],
            "refunded_inr": round(total_refunded_inr, 2),
            "discounts_given_inr": round(discounts_total, 2),
            "taxable_amount_inr": round(taxable_total, 2),
            "gst_collected_inr": round(gst_collected, 2),
            "cgst_inr": round(cgst_total, 2),
            "sgst_inr": round(sgst_total, 2),
            "igst_inr": round(igst_total, 2),
            "mom_growth_pct": mom_growth_pct,
            "yoy_growth_pct": yoy_growth_pct,
            "collected_txn_count": len(collected_entries),
        },
        "trends": {
            "labels": [r["period"] for r in period_rows],
            "gross_values": [r["gross_revenue_inr"] for r in period_rows],
            "net_values": [r["net_revenue_inr"] for r in period_rows],
            "gst_values": [r["gst_collected_inr"] for r in period_rows],
            "rows": period_rows,
            "monthly_rows": monthly_rows,
            "yearly_rows": yearly_rows,
        },
        "organization_revenue": org_revenue_rows,
        "top_organizations": top_organizations,
        "plan_revenue": plan_revenue_rows,
        "subscription_movements": subscription_movements,
        "payment_summary": payment_summary,
        "outstanding_invoices": outstanding_invoices,
        "refunds": filtered_refunds,
        "plans": plans,
        "companies": companies,
    }


def export_revenue_csv(report):
    out = io.StringIO()
    w = csv.writer(out)
    ov = report["overview"]
    w.writerow(["SmartDesk AI - Revenue Report (INR)"])
    w.writerow(["Granularity", report["filters"]["granularity"], "Generated On", date.today().isoformat()])
    w.writerow([])
    w.writerow(["Metric", "Amount / Value (INR)"])
    w.writerow(["Gross Collected Revenue", ov["gross_revenue_inr"]])
    w.writerow(["Processed Refunds", ov["refunded_inr"]])
    w.writerow(["Net Revenue", ov["net_revenue_inr"]])
    w.writerow(["Current Month Revenue", ov["monthly_revenue_inr"]])
    w.writerow(["Current Financial Year Revenue", ov["yearly_revenue_inr"]])
    w.writerow(["Taxable Amount", ov["taxable_amount_inr"]])
    w.writerow(["GST Collected (Total / CGST / SGST / IGST)", f"{ov['gst_collected_inr']} / {ov['cgst_inr']} / {ov['sgst_inr']} / {ov['igst_inr']}"])
    w.writerow(["Outstanding Unpaid Dues", ov["outstanding_inr"]])
    w.writerow(["Overdue Dues", ov["overdue_inr"]])
    w.writerow(["Failed Payment Attempts", ov["failed_inr"]])
    w.writerow(["MoM Growth (%)", ov["mom_growth_pct"] if ov["mom_growth_pct"] is not None else "N/A"])
    w.writerow(["YoY Growth (%)", ov["yoy_growth_pct"] if ov["yoy_growth_pct"] is not None else "N/A"])
    w.writerow([])
    w.writerow(["Period Revenue Breakdown"])
    w.writerow(["Period", "Collected Txns", "Taxable INR", "GST INR", "Gross INR", "Refunded INR", "Net INR"])
    for r in report["trends"]["rows"]:
        w.writerow([r["period"], r["txn_count"], r["taxable_inr"], r["gst_collected_inr"], r["gross_revenue_inr"], r["refunded_inr"], r["net_revenue_inr"]])
    w.writerow([])
    w.writerow(["Organization-Wise Revenue"])
    w.writerow(["Organization", "Plan", "Txns", "Gross INR", "GST INR", "Refunded INR", "Net INR", "Outstanding INR"])
    for o in report["organization_revenue"]:
        w.writerow([o["company_name"], o["plan_name"], o["txn_count"], o["gross_revenue_inr"], o["gst_inr"], o["refunded_inr"], o["net_revenue_inr"], o["outstanding_inr"]])
    return out.getvalue()


def _xlsx_col_letter(idx):
    s = ""
    while idx > 0:
        idx, rem = divmod(idx - 1, 26)
        s = chr(65 + rem) + s
    return s


def _xlsx_sheet_xml(rows):
    body = []
    for r_idx, row in enumerate(rows, start=1):
        cells = []
        for c_idx, val in enumerate(row, start=1):
            ref = f"{_xlsx_col_letter(c_idx)}{r_idx}"
            if isinstance(val, (int, float)) and not isinstance(val, bool):
                cells.append(f'<c r="{ref}"><v>{val}</v></c>')
            else:
                txt = xml_escape(str(val if val is not None else ""))
                cells.append(f'<c r="{ref}" t="inlineStr"><is><t>{txt}</t></is></c>')
        body.append(f'<row r="{r_idx}">{"".join(cells)}</row>')
    return (
        '<?xml version="1.0" encoding="UTF-8" standalone="yes"?>'
        '<worksheet xmlns="http://schemas.openxmlformats.org/spreadsheetml/2006/main">'
        f'<sheetData>{"".join(body)}</sheetData>'
        '</worksheet>'
    )


def export_revenue_excel(report):
    """Build a valid multi-sheet .xlsx workbook using Python stdlib zipfile only."""
    ov = report["overview"]
    sheets = [
        ("Overview", [
            ["SmartDesk AI - Revenue Report (INR)", "", "Generated", date.today().isoformat()],
            ["Granularity", report["filters"]["granularity"]],
            [],
            ["Metric", "Value (INR)"],
            ["Gross Collected Revenue", ov["gross_revenue_inr"]],
            ["Processed Refunds", ov["refunded_inr"]],
            ["Net Revenue", ov["net_revenue_inr"]],
            ["Monthly Revenue", ov["monthly_revenue_inr"]],
            ["Yearly / FY Revenue", ov["yearly_revenue_inr"]],
            ["Taxable Amount", ov["taxable_amount_inr"]],
            ["GST Collected", ov["gst_collected_inr"]],
            ["CGST Collected", ov["cgst_inr"]],
            ["SGST Collected", ov["sgst_inr"]],
            ["IGST Collected", ov["igst_inr"]],
            ["Outstanding Balance", ov["outstanding_inr"]],
            ["Overdue Balance", ov["overdue_inr"]],
            ["Failed Payments", ov["failed_inr"]],
            ["MoM Growth (%)", ov["mom_growth_pct"] if ov["mom_growth_pct"] is not None else "N/A"],
            ["YoY Growth (%)", ov["yoy_growth_pct"] if ov["yoy_growth_pct"] is not None else "N/A"],
        ]),
        ("Organizations", [
            ["Organization", "Plan", "Status", "Transactions", "Taxable INR", "GST INR", "Gross INR", "Refunded INR", "Net INR", "Outstanding INR"],
            *[
                [o["company_name"], o["plan_name"], o["subscription_status"], o["txn_count"], o["taxable_inr"], o["gst_inr"], o["gross_revenue_inr"], o["refunded_inr"], o["net_revenue_inr"], o["outstanding_inr"]]
                for o in report["organization_revenue"]
            ],
        ]),
        ("Plans_and_Trends", [
            ["Plan", "Active Subs", "Est MRR INR", "Gross INR", "GST INR", "Refunded INR", "Net INR"],
            *[
                [p["plan_name"], p["active_subscriptions"], p["estimated_mrr_inr"], p["gross_revenue_inr"], p["gst_inr"], p["refunded_inr"], p["net_revenue_inr"]]
                for p in report["plan_revenue"]
            ],
            [],
            ["Period", "Txns", "Taxable INR", "GST INR", "Gross INR", "Refunded INR", "Net INR"],
            *[
                [t["period"], t["txn_count"], t["taxable_inr"], t["gst_collected_inr"], t["gross_revenue_inr"], t["refunded_inr"], t["net_revenue_inr"]]
                for t in report["trends"]["rows"]
            ],
        ]),
    ]

    buf = io.BytesIO()
    with zipfile.ZipFile(buf, "w", zipfile.ZIP_DEFLATED) as zf:
        content_overrides = "".join(
            f'<Override PartName="/xl/worksheets/sheet{i}.xml" ContentType="application/vnd.openxmlformats-officedocument.spreadsheetml.worksheet+xml"/>'
            for i in range(1, len(sheets) + 1)
        )
        zf.writestr(
            "[Content_Types].xml",
            '<?xml version="1.0" encoding="UTF-8" standalone="yes"?>'
            '<Types xmlns="http://schemas.openxmlformats.org/package/2006/content-types">'
            '<Default Extension="rels" ContentType="application/vnd.openxmlformats-package.relationships+xml"/>'
            '<Default Extension="xml" ContentType="application/xml"/>'
            '<Override PartName="/xl/workbook.xml" ContentType="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet.main+xml"/>'
            f'{content_overrides}</Types>',
        )
        zf.writestr(
            "_rels/.rels",
            '<?xml version="1.0" encoding="UTF-8" standalone="yes"?>'
            '<Relationships xmlns="http://schemas.openxmlformats.org/package/2006/relationships">'
            '<Relationship Id="rId1" Type="http://schemas.openxmlformats.org/officeDocument/2006/relationships/officeDocument" Target="xl/workbook.xml"/>'
            '</Relationships>',
        )
        sheet_tags = "".join(
            f'<sheet name="{xml_escape(name)}" sheetId="{i}" r:id="rId{i}"/>'
            for i, (name, _) in enumerate(sheets, start=1)
        )
        zf.writestr(
            "xl/workbook.xml",
            '<?xml version="1.0" encoding="UTF-8" standalone="yes"?>'
            '<workbook xmlns="http://schemas.openxmlformats.org/spreadsheetml/2006/main" '
            'xmlns:r="http://schemas.openxmlformats.org/officeDocument/2006/relationships">'
            f'<sheets>{sheet_tags}</sheets></workbook>',
        )
        rel_tags = "".join(
            f'<Relationship Id="rId{i}" Type="http://schemas.openxmlformats.org/officeDocument/2006/relationships/worksheet" Target="worksheets/sheet{i}.xml"/>'
            for i in range(1, len(sheets) + 1)
        )
        zf.writestr(
            "xl/_rels/workbook.xml.rels",
            '<?xml version="1.0" encoding="UTF-8" standalone="yes"?>'
            '<Relationships xmlns="http://schemas.openxmlformats.org/package/2006/relationships">'
            f'{rel_tags}</Relationships>',
        )
        for i, (_, rows) in enumerate(sheets, start=1):
            zf.writestr(f"xl/worksheets/sheet{i}.xml", _xlsx_sheet_xml(rows))
    return buf.getvalue()


def _pdf_esc(s):
    return str(s or "").replace("\\", "\\\\").replace("(", "\\(").replace(")", "\\)")


def export_revenue_pdf(report):
    ov = report["overview"]
    cmds = []

    def txt(x, y, s, size=10, bold=False):
        cmds.append(f"BT /{'F2' if bold else 'F1'} {size} Tf 1 0 0 1 {x} {y} Tm ({_pdf_esc(s)}) Tj ET")

    def hr(y):
        cmds.append(f"0.8 w 48 {y} m 560 {y} l S")

    txt(48, 785, "SmartDesk AI - Revenue Reports (INR)", 16, bold=True)
    txt(48, 767, f"Granularity: {report['filters']['granularity'].title()}  |  Period: {ov['current_fy']}  |  Generated: {date.today().isoformat()}", 9)
    hr(755)

    txt(48, 735, "Executive Revenue Summary (Verified INR)", 11, bold=True)
    txt(48, 717, f"Gross Collected Revenue: INR {ov['gross_revenue_inr']:,.2f}", 10)
    txt(310, 717, f"Net Revenue (Post Refunds): INR {ov['net_revenue_inr']:,.2f}", 10, bold=True)
    txt(48, 701, f"Monthly Revenue ({ov['current_month']}): INR {ov['monthly_revenue_inr']:,.2f}", 9)
    txt(310, 701, f"Yearly / FY Revenue ({ov['current_fy']}): INR {ov['yearly_revenue_inr']:,.2f}", 9)
    txt(48, 685, f"GST Collected: INR {ov['gst_collected_inr']:,.2f} (CGST {ov['cgst_inr']:,.2f} + SGST {ov['sgst_inr']:,.2f} + IGST {ov['igst_inr']:,.2f})", 9)
    txt(48, 669, f"Outstanding Unpaid: INR {ov['outstanding_inr']:,.2f}  |  Overdue: INR {ov['overdue_inr']:,.2f}  |  Refunded: INR {ov['refunded_inr']:,.2f}", 9)
    hr(655)

    txt(48, 637, "Plan-Wise Revenue Breakdown", 11, bold=True)
    y = 620
    for p in report["plan_revenue"][:6]:
        txt(48, y, f"- {p['plan_name']}: Active {p['active_subscriptions']} | Gross INR {p['gross_revenue_inr']:,.2f} | Net INR {p['net_revenue_inr']:,.2f}", 9)
        y -= 15

    hr(y - 4)
    y -= 22
    txt(48, y, "Top Revenue-Contributing Organizations", 11, bold=True)
    y -= 17
    for o in report["organization_revenue"][:8]:
        txt(48, y, f"- {o['company_name'][:32]} ({o['plan_name']}): Net INR {o['net_revenue_inr']:,.2f} | Due INR {o['outstanding_inr']:,.2f}", 9)
        y -= 15

    hr(y - 4)
    y -= 22
    txt(48, y, "Period Trend Summary", 11, bold=True)
    y -= 17
    for row in report["trends"]["rows"][-8:]:
        if y < 65:
            break
        txt(48, y, f"{row['period']}: Gross INR {row['gross_revenue_inr']:,.2f} | GST INR {row['gst_collected_inr']:,.2f} | Net INR {row['net_revenue_inr']:,.2f} ({row['txn_count']} txns)", 9)
        y -= 14

    txt(48, 42, "Generated from SmartDesk AI Verified Billing & Payment Ledger", 8)

    stream = "\n".join(cmds).encode("latin-1", "replace")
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
    xref = len(pdf)
    pdf.extend(f"xref\n0 {len(objs) + 1}\n0000000000 65535 f \n".encode("ascii"))
    for off in offsets[1:]:
        pdf.extend(f"{off:010d} 00000 n \n".encode("ascii"))
    pdf.extend(f"trailer << /Size {len(objs) + 1} /Root 1 0 R >>\nstartxref\n{xref}\n%%EOF\n".encode("ascii"))
    return bytes(pdf)

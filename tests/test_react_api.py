import os
import re
from unittest.mock import patch

import pytest

os.environ.setdefault("HF_HUB_OFFLINE", "1")
os.environ.setdefault("TRANSFORMERS_OFFLINE", "1")

from app import create_app


@pytest.fixture()
def client():
    with patch("app.services.knowledge_loader.load_knowledge", return_value=None):
        app = create_app()
    app.config["TESTING"] = True
    return app.test_client()


def test_spa_routes_and_assets_served(client):
    for route in ("/", "/login", "/register", "/user/dashboard", "/technician/dashboard", "/admin/dashboard", "/saas/dashboard", "/saas/companies"):
        resp = client.get(route)
        assert resp.status_code == 200, f"SPA route {route} returned {resp.status_code}"
        html = resp.get_data(as_text=True)
        assert '<div id="root"></div>' in html

    home_html = client.get("/").get_data(as_text=True)
    asset_urls = re.findall(r'(?:src|href)="(/static/dist/assets/[^"]+)"', home_html)
    assert len(asset_urls) >= 2
    for url in asset_urls:
        asset_resp = client.get(url)
        assert asset_resp.status_code == 200, f"Asset {url} returned {asset_resp.status_code}"


def test_auth_me_unauthenticated(client):
    with patch("app.routes.api.auth_api.ensure_saas_schema"), \
         patch("app.routes.api.auth_api.platform_setting", return_value="SmartDesk AI"), \
         patch("app.routes.api.auth_api.list_announcements", return_value=[]):
        resp = client.get("/api/auth/me")
        assert resp.status_code == 200
        data = resp.get_json()
        assert data["authenticated"] is False
        assert data["platform_name"] == "SmartDesk AI"


def test_login_role_redirects_and_rbac_blocks(client):
    from werkzeug.security import generate_password_hash
    fake_user = {
        "id": 10,
        "name": "Alex Tech",
        "email": "alex@acme.in",
        "password": generate_password_hash("secret123"),
        "role": "technician",
        "team": "Software",
        "status": "active",
        "company_id": 2,
        "custom_role_key": None,
    }
    fake_company = {"id": 2, "name": "Acme India", "status": "active", "subscription_status": "active"}

    with patch("app.routes.api.auth_api.ensure_saas_schema"), \
         patch("app.routes.api.auth_api.get_user_by_email", return_value=fake_user), \
         patch("app.routes.api.auth_api.get_user_by_id", return_value=fake_user), \
         patch("app.routes.api.auth_api.get_company", return_value=fake_company), \
         patch("app.routes.api.auth_api.record_login_activity", return_value=99), \
         patch("app.routes.api.auth_api.get_org_feature_matrix", return_value={"ticket_management": True}), \
         patch("app.routes.api.auth_api.get_effective_permissions", return_value={"tickets.core": {"view": True}}), \
         patch("app.routes.api.auth_api.get_all_tickets", return_value=[]), \
         patch("app.routes.api.auth_api.platform_setting", return_value="SmartDesk AI"), \
         patch("app.routes.api.auth_api.list_announcements", return_value=[]):
        resp = client.post("/api/auth/login", json={"email": "alex@acme.in", "password": "secret123"})
        assert resp.status_code == 200
        data = resp.get_json()
        assert data["authenticated"] is True
        assert data["redirect_to"] == "/technician/dashboard"

    # Technician must be denied Super Admin and Company Admin API endpoints
    assert client.get("/api/saas/dashboard").status_code == 403
    assert client.get("/api/admin/dashboard").status_code == 403


def test_impersonation_lifecycle_and_safeguards(client):
    with client.session_transaction() as sess:
        sess["user_id"] = 1
        sess["name"] = "Super Admin"
        sess["role"] = "super_admin"
        sess["saas_csrf_token"] = "tok123"

    target = {
        "id": 25,
        "name": "Priya Admin",
        "email": "priya@acme.in",
        "role": "company_admin",
        "status": "active",
        "company_id": 2,
        "company_name": "Acme India",
        "company_status": "active",
        "subscription_status": "active",
        "custom_role_key": None,
    }

    with patch("app.routes.api.saas_api.get_impersonation_target", return_value=target), \
         patch("app.routes.api.saas_api.get_setting_json", return_value={}), \
         patch("app.routes.api.saas_api.get_user_by_id", return_value={"id": 1, "name": "Super Admin", "email": "sa@smartdesk.ai"}), \
         patch("app.routes.api.saas_api.create_impersonation_session", return_value=(77, "2099-01-01T00:00:00")), \
         patch("app.routes.api.saas_api.log_saas_event"), \
         patch("app.routes.api.auth_api.ensure_saas_schema"), \
         patch("app.routes.api.auth_api.get_user_by_id", return_value=target), \
         patch("app.routes.api.auth_api.platform_setting", return_value="SmartDesk AI"), \
         patch("app.routes.api.auth_api.list_announcements", return_value=[]), \
         patch("app.routes.api.auth_api.get_org_feature_matrix", return_value={}), \
         patch("app.routes.api.auth_api.get_effective_permissions", return_value={}), \
         patch("app.routes.api.auth_api.get_all_tickets", return_value=[]):
        start_resp = client.post(
            "/api/saas/impersonation/start",
            json={"csrf_token": "tok123", "company_id": 2, "user_id": 25, "reason": "Investigating SLA escalation bug in Acme queue."},
        )
        assert start_resp.status_code == 200
        start_data = start_resp.get_json()
        assert start_data["impersonation"]["target_name"] == "Priya Admin"
        exit_csrf = start_data["impersonation_csrf_token"]

    active_session = {
        "super_admin_id": 1,
        "target_user_id": 25,
        "company_id": 2,
        "target_role": "company_admin",
        "target_status": "active",
        "company_status": "active",
        "subscription_status": "active",
        "custom_role_key": None,
        "ended_at": None,
        "is_expired": False,
    }
    with patch("app.models.saas_model.get_impersonation_session_status", return_value=active_session), \
         patch("app.models.saas_model.audit_impersonation_action"):
        # During impersonation, profile edits and SaaS endpoints must return 403
        assert client.put("/api/auth/profile", json={"name": "Hack", "email": "h@x.com"}).status_code == 403
        assert client.get("/api/saas/users").status_code == 403

        # Exit impersonation restores Super Admin cleanly
        with patch("app.routes.saas_routes.finish_impersonation_session"), \
             patch("app.models.saas_model.log_saas_event"), \
             patch("app.routes.api.auth_api.ensure_saas_schema"), \
             patch("app.routes.api.auth_api.get_user_by_id", return_value={"id": 1, "name": "Super Admin", "email": "sa@smartdesk.ai"}), \
             patch("app.routes.api.auth_api.platform_setting", return_value="SmartDesk AI"), \
             patch("app.routes.api.auth_api.list_announcements", return_value=[]):
            exit_resp = client.post("/api/saas/impersonation/exit", json={"csrf_token": exit_csrf})
            assert exit_resp.status_code == 200
            exit_data = exit_resp.get_json()
            assert exit_data["user"]["role"] == "super_admin"
            assert exit_data["impersonation"] is None


def test_invoice_download_without_jinja_templates(client):
    with client.session_transaction() as sess:
        sess["user_id"] = 1
        sess["name"] = "Super Admin"
        sess["role"] = "super_admin"

    record = {
        "id": 42,
        "company_name": "Acme Tech",
        "description": "Enterprise Plan",
        "status": "paid",
        "issued_on": "2026-12-01",
        "due_on": "2026-12-15",
        "amount": 4999.00,
    }
    with patch("app.routes.saas_routes.ensure_saas_schema"), \
         patch("app.routes.saas_routes.get_billing_record", return_value=record), \
         patch("app.routes.saas_routes.platform_setting", return_value="SmartDesk AI"), \
         patch("app.services.billing_service.get_tax_config", return_value={"legal_name": "SmartDesk AI", "gstin": "", "sac_code": "998314", "tax_mode": "cgst_sgst"}):
        resp = client.get("/saas/invoices/42/download")
        assert resp.status_code == 200
        body = resp.get_data(as_text=True)
        assert "INV-42" in body
        assert "INR 4,999.00" in body


def test_announcement_service_targeting_schedule_and_sanitization():
    from datetime import datetime, timedelta
    from app.services.announcement_service import (
        announcement_matches_user,
        compute_announcement_status,
        sanitize_announcement_html,
    )

    cleaned = sanitize_announcement_html('<p>Update <strong>live</strong></p><script>alert(1)</script><a href="javascript:xss()">bad</a>')
    assert "<script>" not in cleaned
    assert "javascript:" not in cleaned
    assert "<strong>live</strong>" in cleaned

    now = datetime(2026, 12, 10, 12, 0, 0)
    assert compute_announcement_status({"is_published": 0}, now=now) == "draft"
    assert compute_announcement_status({"is_published": 1, "publish_at": now + timedelta(hours=2)}, now=now) == "scheduled"
    assert compute_announcement_status({"is_published": 1, "expires_at": now - timedelta(minutes=1)}, now=now) == "expired"
    assert compute_announcement_status({"is_published": 1, "publish_at": now - timedelta(hours=1), "expires_at": now + timedelta(hours=4)}, now=now) == "published"

    org_ann = {"audience_type": "organizations", "target_org_ids": "2,5"}
    assert announcement_matches_user(org_ann, 10, 2, "user") is True
    assert announcement_matches_user(org_ann, 10, 3, "user") is False

    role_ann = {"audience_type": "roles", "target_roles": "technician"}
    assert announcement_matches_user(role_ann, 10, 2, "technician") is True
    assert announcement_matches_user(role_ann, 10, 2, "user") is False

    user_ann = {"audience_type": "users", "target_user_ids": "10,14"}
    assert announcement_matches_user(user_ann, 10, 2, "user") is True
    assert announcement_matches_user(user_ann, 11, 2, "user") is False


def test_saas_announcements_crud_rbac_and_read_tracking(client):
    # Non-super-admin cannot access SaaS announcement management
    with client.session_transaction() as sess:
        sess["user_id"] = 20
        sess["name"] = "Emp"
        sess["role"] = "user"
        sess["company_id"] = 2
    assert client.get("/api/saas/announcements").status_code == 403

    # Mark announcement read works for authenticated user
    with patch("app.models.saas_model.get_announcement", return_value={"id": 5, "title": "Notice"}), \
         patch("app.models.saas_model.mark_announcement_read") as mock_mark, \
         patch("app.services.announcement_service.list_active_announcements_for_user", return_value=[{"id": 5, "is_read": True}]):
        r = client.post("/api/announcements/5/read")
        assert r.status_code == 200
        assert r.get_json()["unread_count"] == 0
        mock_mark.assert_called_once()

    # Super Admin announcement validation & creation
    with client.session_transaction() as sess:
        sess.clear()
        sess["user_id"] = 1
        sess["name"] = "Super Admin"
        sess["role"] = "super_admin"

    with patch("app.routes.api.saas_api.ensure_saas_schema"), \
         patch("app.routes.api.saas_api.save_announcement", return_value=12) as mock_save, \
         patch("app.routes.api.saas_api.log_saas_event"), \
         patch("app.services.announcement_service.list_announcements_with_metrics", return_value=([], {"total": 1})):
        bad = client.post("/api/saas/announcements", json={
            "title": "Maintenance",
            "message": "<p>Downtime</p>",
            "category": "Maintenance",
            "priority": "High",
            "audience_type": "organizations",
            "target_org_ids": [],
        })
        assert bad.status_code == 400

        ok = client.post("/api/saas/announcements", json={
            "title": "Scheduled Upgrade",
            "message": "<p>Database <strong>maintenance</strong> window.</p>",
            "category": "Maintenance",
            "priority": "Critical",
            "audience_type": "organizations",
            "target_org_ids": [2],
            "publish_at": "2026-12-11T02:00",
            "expires_at": "2026-12-11T04:00",
            "is_published": True,
        })
        assert ok.status_code == 201
        assert ok.get_json()["id"] == 12
        mock_save.assert_called_once()


def test_plan_service_discounts_upgrade_downgrade_and_sync():
    from datetime import date, timedelta
    from app.services.plan_service import change_organization_plan, sync_plan_features_to_catalogue, validate_and_apply_discount

    discounts = [
        {
            "code": "LAUNCH20",
            "discount_type": "percent",
            "discount_value": 20,
            "applicable_plan_codes": "starter,professional",
            "valid_from": date.today() - timedelta(days=1),
            "valid_until": date.today() + timedelta(days=30),
            "max_redemptions": 100,
            "redemption_count": 5,
            "is_active": 1,
        },
        {
            "code": "OLD50",
            "discount_type": "fixed",
            "discount_value": 500,
            "applicable_plan_codes": "",
            "valid_until": date.today() - timedelta(days=1),
            "is_active": 1,
        },
    ]

    with patch("app.services.plan_service.list_discounts", return_value=discounts):
        res = validate_and_apply_discount("launch20", "professional", 2499)
        assert res["original_inr"] == 2499.0
        assert res["discount_inr"] == 499.8
        assert res["final_inr"] == 1999.2

        with pytest.raises(ValueError, match="expired"):
            validate_and_apply_discount("OLD50", "starter", 999)

        with pytest.raises(ValueError, match="does not apply"):
            validate_and_apply_discount("LAUNCH20", "enterprise", 5000)

    # Downgrade safety block when org usage exceeds target plan limits
    starter_plan = {"id": 1, "name": "Starter", "code": "starter", "price": 999, "yearly_price": 9990, "is_active": 1, "seat_limit": 10, "employee_limit": 8, "technician_limit": 2, "ticket_limit": 100, "trial_eligible": 1, "trial_days": 14}
    with patch("app.services.plan_service.get_company", return_value={"id": 2, "name": "Acme"}), \
         patch("app.services.plan_service.get_plan", return_value=starter_plan), \
         patch("app.services.plan_service._org_usage_snapshot", return_value={"seats": 25, "employees": 20, "technicians": 5, "tickets": 50}):
        with pytest.raises(ValueError, match="Cannot switch to Starter"):
            change_organization_plan(2, 1)

    # Feature sync across active plans updates allowed_plans cleanly
    plans_data = [
        {"code": "starter", "included_features": "ticket_management,knowledge_base", "is_active": 1},
        {"code": "professional", "included_features": "ticket_management,knowledge_base,ai_triage", "is_active": 1},
    ]
    feats_data = [
        {"feature_key": "ticket_management", "name": "Ticketing", "category": "Ticketing", "is_enabled": 1},
        {"feature_key": "ai_triage", "name": "AI Triage", "category": "AI", "is_enabled": 1},
    ]
    saved_calls = []
    with patch("app.services.plan_service.list_plans", return_value=plans_data), \
         patch("app.services.plan_service.list_features", return_value=feats_data), \
         patch("app.services.plan_service.save_feature", side_effect=lambda *args, **kwargs: saved_calls.append((args[0], kwargs.get("allowed_plans")))):
        sync_plan_features_to_catalogue()
        assert ("ticket_management", "") in saved_calls
        assert ("ai_triage", "professional,legacy") in saved_calls


def test_saas_plans_api_rbac_and_delete_protection(client):
    with client.session_transaction() as sess:
        sess["user_id"] = 20
        sess["name"] = "Emp"
        sess["role"] = "user"
        sess["company_id"] = 2
    assert client.get("/api/saas/plans").status_code == 403

    with client.session_transaction() as sess:
        sess.clear()
        sess["user_id"] = 1
        sess["name"] = "Super Admin"
        sess["role"] = "super_admin"

    # Active subscription blocks deletion
    with patch("app.routes.api.saas_api.get_plan", return_value={"id": 1, "name": "Starter", "code": "starter"}), \
         patch("app.routes.api.saas_api.delete_plan", side_effect=ValueError("Cannot delete a plan currently assigned to subscriptions.")):
        resp = client.delete("/api/saas/plans/1")
        assert resp.status_code == 400
        assert "assigned to subscriptions" in resp.get_json()["error"]


def test_organization_subscription_lifecycle_trials_and_reports():
    from datetime import date, timedelta
    from app.services.plan_service import (
        cancel_organization_subscription,
        compute_subscription_reports,
        manage_organization_trial,
    )

    today = date.today()
    company = {"id": 2, "name": "Acme Corp", "status": "active"}
    starter = {
        "id": 1,
        "name": "Starter",
        "code": "starter",
        "price": 999,
        "yearly_price": 9990,
        "is_active": 1,
        "trial_eligible": 1,
        "trial_days": 14,
        "display_order": 1,
        "seat_limit": 25,
        "employee_limit": 20,
        "technician_limit": 5,
        "ticket_limit": 1000,
    }
    sub_row = {
        "id": 10,
        "company_id": 2,
        "company_name": "Acme Corp",
        "plan_id": 1,
        "plan_name": "Starter",
        "status": "trialing",
        "billing_cycle": "monthly",
        "starts_on": today - timedelta(days=5),
        "ends_on": today + timedelta(days=9),
        "trial_ends_on": today + timedelta(days=9),
        "plan_price": 999,
        "yearly_price": 9990,
        "is_custom_pricing": 0,
        "latest_payment_status": "pending",
        "paid_revenue_inr": 999,
        "outstanding_inr": 999,
        "used_seats": 4,
        "seat_limit": 25,
        "used_tickets": 12,
        "ticket_limit": 1000,
        "used_ai_calls": 10,
        "ai_chatbot_limit": 250,
    }

    # Extend & expire trial
    with patch("app.services.plan_service.get_company", return_value=company), \
         patch("app.services.plan_service.get_subscription_by_company", return_value=sub_row), \
         patch("app.services.plan_service.get_plan", return_value=starter), \
         patch("app.services.plan_service.update_subscription") as mock_upd, \
         patch("app.services.plan_service.record_subscription_history") as mock_hist, \
         patch("app.services.plan_service.create_notification") as mock_notif:
        res_ext = manage_organization_trial(2, "extend_trial", days=5, actor_name="Super Admin")
        assert res_ext["trial_ends_on"] == today + timedelta(days=14)
        mock_upd.assert_called_once()
        mock_hist.assert_called_once()
        mock_notif.assert_called_once()

        res_exp = manage_organization_trial(2, "expire_trial", actor_name="Super Admin")
        assert "expired" in res_exp["message"].lower()

    # Cancel requires reason and sets effective date
    with patch("app.services.plan_service.get_company", return_value=company), \
         patch("app.services.plan_service.get_subscription_by_company", return_value=sub_row), \
         patch("app.services.plan_service.update_subscription") as mock_upd, \
         patch("app.services.plan_service.record_subscription_history") as mock_hist, \
         patch("app.services.plan_service.create_notification"):
        with pytest.raises(ValueError, match="cancellation reason"):
            cancel_organization_subscription(2, "")

        res_cancel = cancel_organization_subscription(2, "Budget consolidated", immediate=True, actor_name="Super Admin")
        assert res_cancel["status"] == "canceled"
        assert res_cancel["effective_date"] == today
        assert mock_upd.call_args.kwargs["cancellation_reason"] == "Budget consolidated"
        assert mock_hist.call_args.args[2] == "canceled"

    # Reports aggregate counts + INR metrics accurately
    expired_trial_sub = dict(sub_row, id=11, company_id=3, company_name="Old Co", ends_on=today - timedelta(days=2), trial_ends_on=today - timedelta(days=2))
    with patch("app.services.plan_service.list_subscriptions", return_value=[sub_row, expired_trial_sub]), \
         patch("app.services.plan_service.list_companies", return_value=[{"id": 2, "name": "Acme Corp"}, {"id": 3, "name": "Old Co"}, {"id": 4, "name": "Unassigned Inc"}]), \
         patch("app.services.plan_service.list_billing_records", return_value=[{"amount": 999, "status": "paid"}, {"amount": 2499, "status": "pending"}]), \
         patch("app.services.plan_service.list_subscription_history", return_value=[]):
        rep = compute_subscription_reports()
        assert rep["overview"]["total_subscriptions"] == 2
        assert rep["overview"]["trialing"] == 1
        assert rep["overview"]["expired"] == 1
        assert rep["overview"]["expiring_soon"] == 1
        assert rep["overview"]["unassigned_organizations"] == 1
        assert rep["overview"]["total_collected_inr"] == 999.0
        assert rep["overview"]["total_outstanding_inr"] == 2499.0


def test_saas_subscriptions_endpoints_rbac_and_actions(client):
    with client.session_transaction() as sess:
        sess["user_id"] = 20
        sess["name"] = "Emp"
        sess["role"] = "user"
        sess["company_id"] = 2
    assert client.get("/api/saas/subscriptions").status_code == 403
    assert client.get("/api/saas/subscriptions/2").status_code == 403

    with client.session_transaction() as sess:
        sess.clear()
        sess["user_id"] = 1
        sess["name"] = "Super Admin"
        sess["role"] = "super_admin"

    with patch("app.routes.api.saas_api.ensure_saas_schema"), \
         patch("app.services.plan_service.compute_subscription_reports", return_value={
             "overview": {"total_subscriptions": 1, "active": 1},
             "subscriptions": [{"company_id": 2, "company_name": "Acme"}],
             "expiring_soon": [],
             "unassigned_companies": [],
             "organization_reports": [],
             "history": [],
         }), \
         patch("app.routes.api.saas_api.list_plans", return_value=[]), \
         patch("app.routes.api.saas_api.list_companies", return_value=[]), \
         patch("app.routes.api.saas_api.list_discounts", return_value=[]), \
         patch("app.services.plan_service.compute_plan_analytics", return_value={"breakdown": []}):
        r_list = client.get("/api/saas/subscriptions")
        assert r_list.status_code == 200
        assert r_list.get_json()["overview"]["active"] == 1

    with patch("app.routes.api.saas_api.ensure_saas_schema"), \
         patch("app.services.plan_service.get_organization_subscription_detail", return_value={"company": {"id": 2, "name": "Acme"}, "subscription": {"plan_name": "Starter"}}), \
         patch("app.routes.api.saas_api.list_plans", return_value=[]), \
         patch("app.routes.api.saas_api.list_discounts", return_value=[]):
        r_det = client.get("/api/saas/subscriptions/2")
        assert r_det.status_code == 200
        assert r_det.get_json()["company"]["name"] == "Acme"

    with patch("app.routes.api.saas_api.ensure_saas_schema"), \
         patch("app.services.plan_service.send_subscription_reminder", return_value={"message": "Sent renewal reminder to Acme.", "notification_message": "Expires soon"}), \
         patch("app.routes.api.saas_api.audit_saas") as mock_audit:
        r_rem = client.post("/api/saas/subscriptions/2/action", json={"action": "send_reminder"})
        assert r_rem.status_code == 200
        assert "reminder" in r_rem.get_json()["message"].lower()
        mock_audit.assert_called_once()


def test_billing_security_gst_gateway_verification_and_refund_guards(monkeypatch):
    import hashlib
    import hmac
    from decimal import Decimal
    from app.services.billing_service import (
        compute_gst_breakdown,
        initiate_refund_request,
        record_payment_transaction,
        reject_sensitive_payment_fields,
        verify_gateway_payment,
    )

    # Rejects sensitive card numbers, CVV, UPI PINs, or PAN sequences
    with pytest.raises(ValueError, match="Forbidden sensitive payment field"):
        reject_sensitive_payment_fields({"card_number": "4111222233334444"})
    with pytest.raises(ValueError, match="Forbidden sensitive payment field"):
        reject_sensitive_payment_fields({"upi_pin": "123456"})
    with pytest.raises(ValueError, match="card/account digit sequence"):
        reject_sensitive_payment_fields({"payment_method_hint": "Card 4111 2222 3333 4444"})

    # GST breakdown accuracy
    gst = compute_gst_breakdown(1000, gst_rate=18, tax_inclusive=False)
    assert gst["subtotal_inr"] == Decimal("1000.00")
    assert gst["gst_amount_inr"] == Decimal("180.00")
    assert gst["total_inr"] == Decimal("1180.00")

    # Rejects unverified online gateway payment marked successful without configured backend secret
    monkeypatch.delenv("RAZORPAY_KEY_ID", raising=False)
    monkeypatch.delenv("RAZORPAY_KEY_SECRET", raising=False)
    with patch("app.services.billing_service.get_company", return_value={"id": 2, "name": "Acme"}), \
         patch("app.services.billing_service.get_payment_methods_config", return_value={
             "upi": {"key": "upi", "label": "UPI", "enabled": True},
             "bank_transfer": {"key": "bank_transfer", "label": "Bank", "enabled": True},
         }):
        with pytest.raises(ValueError, match="No online payment gateway is configured"):
            record_payment_transaction({
                "company_id": 2,
                "payment_method": "upi",
                "settlement_type": "online_gateway",
                "status": "successful",
                "amount_inr": 1180,
            })

    # Backend HMAC-SHA256 gateway signature verification
    monkeypatch.setenv("RAZORPAY_KEY_ID", "rzp_test_1234567890")
    monkeypatch.setenv("RAZORPAY_KEY_SECRET", "super_secret_key")
    good_sig = hmac.new(b"super_secret_key", b"order_101|pay_202", hashlib.sha256).hexdigest()

    with patch("app.services.billing_service.update_payment_transaction_lifecycle") as mock_upd:
        with pytest.raises(ValueError, match="signature verification failed"):
            verify_gateway_payment({
                "transaction_id": 5,
                "razorpay_order_id": "order_101",
                "razorpay_payment_id": "pay_202",
                "razorpay_signature": "bad_sig",
            })
        mock_upd.assert_called_once()

    with patch("app.services.billing_service.find_payment_transaction_by_gateway_or_idempotency", return_value=None), \
         patch("app.services.billing_service.get_payment_transaction", return_value={"id": 5, "transaction_ref": "TXN-5", "company_id": 2, "billing_record_id": 9, "amount_inr": 1180}), \
         patch("app.services.billing_service.update_payment_transaction_lifecycle") as mock_upd, \
         patch("app.services.billing_service.update_billing_status") as mock_bill, \
         patch("app.services.billing_service.mark_billing_reconciled") as mock_rec, \
         patch("app.services.billing_service.create_notification") as mock_notif:
        res = verify_gateway_payment({
            "transaction_id": 5,
            "razorpay_order_id": "order_101",
            "razorpay_payment_id": "pay_202",
            "razorpay_signature": good_sig,
        })
        assert res["verified"] is True
        mock_bill.assert_called_once_with(9, "paid")
        mock_rec.assert_called_once_with(9, True)
        mock_notif.assert_called_once()

    # Duplicate/excess refund blocked
    with patch("app.services.billing_service.get_payment_transaction", return_value={"id": 5, "transaction_ref": "TXN-5", "company_id": 2, "amount_inr": 1000, "status": "successful"}), \
         patch("app.services.billing_service.get_transaction_refund_total", return_value=800.0):
        with pytest.raises(ValueError, match="Duplicate or excess refund blocked"):
            initiate_refund_request(5, 300, "Partial refund", actor_name="Super Admin")


def test_billing_api_endpoints_and_webhook_signature(client, monkeypatch):
    import hashlib
    import hmac
    import json

    with client.session_transaction() as sess:
        sess["user_id"] = 20
        sess["name"] = "Emp"
        sess["role"] = "user"
        sess["company_id"] = 2
    assert client.get("/api/saas/billing").status_code == 403
    assert client.post("/api/saas/billing/reconcile").status_code == 403

    # Webhook verifies X-Razorpay-Signature without user session
    monkeypatch.setenv("RAZORPAY_WEBHOOK_SECRET", "whsec_test_999")
    payload = json.dumps({"event": "payment.captured", "payload": {"payment": {"entity": {"id": "pay_wh_1", "order_id": "ord_1"}}}}).encode("utf-8")
    good_wh_sig = hmac.new(b"whsec_test_999", payload, hashlib.sha256).hexdigest()

    with patch("app.routes.api.saas_api.ensure_saas_schema"), \
         patch("app.services.billing_service.find_payment_transaction_by_gateway_or_idempotency", return_value={"id": 8, "transaction_ref": "TXN-8", "company_id": 2, "billing_record_id": 12, "amount_inr": 2499, "status": "pending"}), \
         patch("app.services.billing_service.update_payment_transaction_lifecycle") as mock_upd, \
         patch("app.services.billing_service.update_billing_status") as mock_inv, \
         patch("app.services.billing_service.mark_billing_reconciled"), \
         patch("app.services.billing_service.create_notification"):
        assert client.post("/api/webhooks/razorpay", data=payload, headers={"X-Razorpay-Signature": "wrong"}).status_code == 400
        r_wh = client.post("/api/webhooks/razorpay", data=payload, headers={"X-Razorpay-Signature": good_wh_sig})
        assert r_wh.status_code == 200
        assert r_wh.get_json()["handled"] is True
        mock_upd.assert_called_once()
        mock_inv.assert_called_once_with(12, "paid")


def test_organization_invoices_gst_split_guards_credit_notes_and_pdf(client):
    from datetime import date
    from decimal import Decimal
    from app.services.invoice_service import (
        compute_location_gst,
        create_organization_invoice,
        edit_draft_invoice,
        issue_credit_note,
        render_invoice_pdf,
        transition_invoice_status,
    )

    # Intra-state -> CGST + SGST; Inter-state -> IGST
    tax_cfg = {"gst_rate": 18.0, "platform_state": "Maharashtra", "gstin": "27ABCDE1234F1Z5", "tax_mode": "cgst_sgst"}
    intra = compute_location_gst(1000, discount_inr=100, additional_charges_inr=100, customer_state="Maharashtra", tax_cfg=tax_cfg)
    assert intra["subtotal_inr"] == Decimal("1000.00")
    assert intra["cgst_inr"] == Decimal("90.00")
    assert intra["sgst_inr"] == Decimal("90.00")
    assert intra["igst_inr"] == Decimal("0.00")
    assert intra["total_inr"] == Decimal("1180.00")

    inter = compute_location_gst(1000, customer_state="Karnataka", tax_cfg=tax_cfg)
    assert inter["igst_inr"] == Decimal("180.00")
    assert inter["cgst_inr"] == Decimal("0.00")

    # Duplicate event key prevented & cannot create invoice directly as Paid
    with patch("app.services.invoice_service.get_company", return_value={"id": 2, "name": "Acme"}):
        with pytest.raises(ValueError, match="without a verified payment"):
            create_organization_invoice(2, 999, "Test", status="paid")

        with patch("app.services.invoice_service.find_billing_record_by_event_key", return_value={"id": 99, "invoice_number": "SD-INV-2026-0099"}):
            with pytest.raises(ValueError, match="Duplicate invoice prevented"):
                create_organization_invoice(2, 999, "Renewal", billing_event_key="recurring:2:monthly:2026-12")

    # Editing issued invoices is blocked
    with patch("app.services.invoice_service.get_billing_record", return_value={"id": 5, "company_id": 2, "status": "issued"}):
        with pytest.raises(ValueError, match="cannot be edited"):
            edit_draft_invoice(5, {"plan_price_inr": 500})

    # Syncing to Paid without verified payment transactions fails
    with patch("app.services.invoice_service.get_billing_record", return_value={"id": 5, "company_id": 2, "status": "issued", "amount": 1180}), \
         patch("app.services.invoice_service.list_payment_transactions", return_value=[]):
        with pytest.raises(ValueError, match="No verified payment transactions"):
            transition_invoice_status(5, "sync_payment_status")

    # Credit note prevents exceeding invoice total
    with patch("app.services.invoice_service.get_billing_record", return_value={"id": 5, "company_id": 2, "status": "paid", "amount": 1180, "gst_rate": 18}), \
         patch("app.services.invoice_service.list_credit_notes", return_value=[{"amount_inr": 1000, "status": "issued"}]):
        with pytest.raises(ValueError, match="exceeds invoice limit"):
            issue_credit_note(5, 300, "Adjustment")

    # Valid %PDF-1.4 bytes rendered and served from /saas/invoices/<id>/pdf
    inv_rec = {
        "id": 77,
        "company_id": 2,
        "company_name": "Acme Tech",
        "invoice_number": "SD-INV-2026-0077",
        "status": "issued",
        "issued_on": date(2026, 12, 11),
        "due_on": date(2026, 12, 25),
        "plan_name": "Professional",
        "billing_cycle": "monthly",
        "plan_price_inr": 2499.0,
        "discount_inr": 0.0,
        "additional_charges_inr": 0.0,
        "subtotal_inr": 2499.0,
        "gst_rate": 18.0,
        "cgst_inr": 224.91,
        "sgst_inr": 224.91,
        "igst_inr": 0.0,
        "gst_amount_inr": 449.82,
        "amount": 2948.82,
        "amount_paid_inr": 0.0,
        "credit_applied_inr": 0.0,
        "description": "Professional Plan",
    }
    with patch("app.services.invoice_service.get_billing_record", return_value=inv_rec), \
         patch("app.services.invoice_service.get_tax_config", return_value=tax_cfg), \
         patch("app.services.invoice_service.list_payment_transactions", return_value=[]), \
         patch("app.services.invoice_service.list_credit_notes", return_value=[]), \
         patch("app.services.invoice_service.platform_setting", return_value="SmartDesk AI"):
        pdf_bytes, fname = render_invoice_pdf(77)
        assert pdf_bytes.startswith(b"%PDF-1.4")
        assert b"SD-INV-2026-0077" in pdf_bytes
        assert fname == "SD-INV-2026-0077.pdf"

        with client.session_transaction() as sess:
            sess["user_id"] = 1
            sess["name"] = "Super Admin"
            sess["role"] = "super_admin"
        with patch("app.routes.saas_routes.ensure_saas_schema"):
            r_pdf = client.get("/saas/invoices/77/pdf")
            assert r_pdf.status_code == 200
            assert r_pdf.mimetype == "application/pdf"
            assert r_pdf.data.startswith(b"%PDF-1.4")


def test_revenue_reports_accuracy_deduplication_growth_and_exports(client):
    import zipfile
    import io
    from datetime import date
    from app.services.revenue_service import (
        compute_revenue_reports,
        export_revenue_csv,
        export_revenue_excel,
        export_revenue_pdf,
    )

    companies = [
        {"id": 2, "name": "Acme India", "status": "active"},
        {"id": 3, "name": "Beta Labs", "status": "active"},
    ]
    plans = [
        {"id": 1, "name": "Starter", "code": "starter", "price": 999, "yearly_price": 9990, "is_custom_pricing": 0},
        {"id": 2, "name": "Professional", "code": "professional", "price": 2499, "yearly_price": 24990, "is_custom_pricing": 0},
    ]
    subs = [
        {"id": 10, "company_id": 2, "plan_id": 2, "plan_name": "Professional", "status": "active", "billing_cycle": "monthly"},
        {"id": 11, "company_id": 3, "plan_id": 1, "plan_name": "Starter", "status": "active", "billing_cycle": "monthly"},
    ]
    # Invoice 101 is linked to Transaction 501 (must NOT be double-counted!).
    # Invoice 102 is legacy paid with no txn (counted once).
    # Invoice 103 is overdue/unpaid (counted ONLY in outstanding, never in collected!).
    invoices = [
        {"id": 101, "company_id": 2, "company_name": "Acme India", "plan_id": 2, "plan_name": "Professional", "status": "paid", "issued_on": date(2026, 12, 5), "paid_at": date(2026, 12, 5), "due_on": date(2026, 12, 19), "subtotal_inr": 2000, "gst_amount_inr": 360, "cgst_inr": 180, "sgst_inr": 180, "igst_inr": 0, "discount_inr": 499, "amount": 2360},
        {"id": 102, "company_id": 3, "company_name": "Beta Labs", "plan_id": 1, "plan_name": "Starter", "status": "paid", "issued_on": date(2026, 11, 10), "paid_at": date(2026, 11, 10), "due_on": date(2026, 11, 24), "subtotal_inr": 1000, "gst_amount_inr": 180, "cgst_inr": 0, "sgst_inr": 0, "igst_inr": 180, "discount_inr": 0, "amount": 1180},
        {"id": 103, "company_id": 3, "company_name": "Beta Labs", "plan_id": 1, "plan_name": "Starter", "status": "issued", "issued_on": date(2026, 11, 1), "due_on": date(2026, 11, 15), "subtotal_inr": 500, "gst_amount_inr": 90, "amount": 590},
    ]
    txns = [
        {"id": 501, "company_id": 2, "company_name": "Acme India", "billing_record_id": 101, "plan_id": 2, "plan_name": "Professional", "status": "successful", "amount_inr": 2360, "subtotal_inr": 2000, "gst_amount_inr": 360, "paid_at": date(2026, 12, 5), "created_at": date(2026, 12, 5)},
        {"id": 502, "company_id": 3, "company_name": "Beta Labs", "billing_record_id": 103, "plan_id": 1, "plan_name": "Starter", "status": "failed", "amount_inr": 590, "created_at": date(2026, 12, 6)},
        {"id": 503, "company_id": 3, "company_name": "Beta Labs", "billing_record_id": 103, "plan_id": 1, "plan_name": "Starter", "status": "pending", "amount_inr": 590, "created_at": date(2026, 12, 7)},
    ]
    refunds = [
        {"id": 1, "refund_ref": "RFD-1", "transaction_id": 501, "transaction_ref": "TXN-501", "company_id": 2, "company_name": "Acme India", "amount_inr": 360, "reason": "Adjustment", "status": "processed", "reviewed_at": date(2026, 12, 8), "created_at": date(2026, 12, 8)},
    ]

    with patch("app.services.revenue_service.list_companies", return_value=companies), \
         patch("app.services.revenue_service.list_plans", return_value=plans), \
         patch("app.services.revenue_service.list_subscriptions", return_value=subs), \
         patch("app.services.revenue_service.list_billing_records", return_value=invoices), \
         patch("app.services.revenue_service.list_payment_transactions", return_value=txns), \
         patch("app.services.revenue_service.list_refund_requests", return_value=refunds), \
         patch("app.services.revenue_service.list_subscription_history", return_value=[]):
        rep = compute_revenue_reports(granularity="monthly")
        ov = rep["overview"]
        # 2360 + 1180 = 3540 (no duplicate counting of inv 101 + txn 501, and failed/pending 590 excluded)
        assert ov["gross_revenue_inr"] == 3540.0
        assert ov["refunded_inr"] == 360.0
        assert ov["net_revenue_inr"] == 3180.0
        assert ov["gst_collected_inr"] == 540.0
        assert ov["outstanding_inr"] == 590.0
        assert ov["overdue_inr"] == 590.0
        assert ov["failed_inr"] == 590.0
        assert ov["mom_growth_pct"] == 100.0  # Dec (2360) vs Nov (1180)
        assert rep["top_organizations"][0]["company_name"] == "Acme India"

        csv_text = export_revenue_csv(rep)
        assert "Gross Collected Revenue,3540.0" in csv_text
        xlsx_bytes = export_revenue_excel(rep)
        with zipfile.ZipFile(io.BytesIO(xlsx_bytes), "r") as zf:
            assert "xl/workbook.xml" in zf.namelist()
        pdf_bytes = export_revenue_pdf(rep)
        assert pdf_bytes.startswith(b"%PDF-1.4")

    # RBAC blocks non-super-admin
    with client.session_transaction() as sess:
        sess.clear()
        sess["user_id"] = 20
        sess["name"] = "Emp"
        sess["role"] = "user"
        sess["company_id"] = 2
    assert client.get("/api/saas/revenue-reports").status_code == 403


def test_organization_self_registration_creates_admin_and_logs_in(client):
    fake_company = {
        "id": 9,
        "name": "Nova IT Services",
        "email": "support@novait.com",
        "contact_number": "+91 9876543210",
        "org_type": "IT Services",
        "status": "active",
        "subscription_status": "trialing",
    }
    fake_admin = {
        "id": 44,
        "name": "Mrunali Admin",
        "email": "mrunali@novait.com",
        "role": "company_admin",
        "team": None,
        "custom_role_key": None,
        "company_id": 9,
    }
    with patch("app.routes.api.auth_api.ensure_saas_schema"), \
         patch("app.routes.api.auth_api.get_feature_config", return_value={}), \
         patch("app.routes.api.auth_api.get_user_by_email", return_value=None), \
         patch("app.routes.api.auth_api.list_plans", return_value=[{"id": 1, "code": "starter", "name": "Starter"}]), \
         patch("app.routes.api.auth_api.create_company", return_value=9) as mock_create_co, \
         patch("app.routes.api.auth_api.create_user", return_value=44) as mock_create_user, \
         patch("app.routes.api.auth_api.get_company", return_value=fake_company), \
         patch("app.routes.api.auth_api.get_user_by_id", return_value=fake_admin), \
         patch("app.routes.api.auth_api.log_saas_event"), \
         patch("app.routes.api.auth_api.record_login_activity", return_value=12), \
         patch("app.routes.api.auth_api.platform_setting", return_value="SmartDesk AI"), \
         patch("app.routes.api.auth_api.list_announcements", return_value=[]), \
         patch("app.routes.api.auth_api.get_org_feature_matrix", return_value={}), \
         patch("app.routes.api.auth_api.get_effective_permissions", return_value={}), \
         patch("app.routes.api.auth_api.get_all_tickets", return_value=[]):
        resp = client.post(
            "/api/auth/register-organization",
            json={
                "name": "Mrunali Admin",
                "email": "mrunali@novait.com",
                "password": "password123",
                "org_name": "Nova IT Services",
                "org_email": "support@novait.com",
                "contact_number": "+91 9876543210",
                "org_type": "IT Services",
            },
        )
        assert resp.status_code == 201
        data = resp.get_json()
        assert data["authenticated"] is True
        assert data["user"]["role"] == "company_admin"
        assert data["user"]["company_id"] == 9
        assert data["redirect_to"] == "/admin/dashboard"
        assert data["company"]["org_type"] == "IT Services"
        mock_create_co.assert_called_once_with(
            "Nova IT Services",
            "",
            1,
            email="support@novait.com",
            contact_number="+91 9876543210",
            org_type="IT Services",
        )
        assert mock_create_user.call_args.kwargs["status"] == "active"
        assert mock_create_user.call_args.kwargs["company_id"] == 9


def test_employee_join_requires_admin_approval_and_invitations_auto_activate(client):
    from werkzeug.security import generate_password_hash

    fake_company = {"id": 9, "name": "Nova IT Services", "domain": "", "status": "active", "subscription_status": "active"}

    # 1) Direct join -> pending approval
    with patch("app.routes.api.auth_api.ensure_saas_schema"), \
         patch("app.routes.api.auth_api.get_feature_config", return_value={}), \
         patch("app.routes.api.auth_api.get_company", return_value=fake_company), \
         patch("app.routes.api.auth_api.get_user_by_email", return_value=None), \
         patch("app.routes.api.auth_api.ensure_within_plan"), \
         patch("app.routes.api.auth_api.create_user", return_value=71) as mock_create_user:
        resp = client.post(
            "/api/auth/register",
            json={
                "name": "Employee One",
                "email": "emp1@gmail.com",
                "password": "password123",
                "company_id": 9,
                "role": "user",
            },
        )
        assert resp.status_code == 201
        data = resp.get_json()
        assert data["pending_approval"] is True
        assert mock_create_user.call_args.kwargs["status"] == "pending"

    # Pending user cannot log in until approved
    pending_user = {
        "id": 71,
        "name": "Employee One",
        "email": "emp1@gmail.com",
        "password": generate_password_hash("password123"),
        "role": "user",
        "status": "pending",
        "company_id": 9,
    }
    with patch("app.routes.api.auth_api.ensure_saas_schema"), \
         patch("app.routes.api.auth_api.get_user_by_email", return_value=pending_user):
        login_resp = client.post("/api/auth/login", json={"email": "emp1@gmail.com", "password": "password123"})
        assert login_resp.status_code == 403
        assert "pending approval" in login_resp.get_json()["error"].lower()

    # 2) Organization Admin approves pending user (and rejects cross-tenant access)
    with client.session_transaction() as sess:
        sess.clear()
        sess["user_id"] = 44
        sess["name"] = "Mrunali Admin"
        sess["role"] = "company_admin"
        sess["company_id"] = 9

    with patch("app.routes.api.admin_api.enforce_perm", return_value=None), \
         patch("app.routes.api.admin_api.update_company_user_status", return_value=pending_user) as mock_upd, \
         patch("app.routes.api.admin_api.log_saas_event"):
        app_resp = client.post("/api/admin/users/71/approve")
        assert app_resp.status_code == 200
        mock_upd.assert_called_once_with(9, 71, "active")

    # 3) Invitation registration activates immediately
    invite_row = {
        "id": 5,
        "company_id": 9,
        "company_name": "Nova IT Services",
        "company_status": "active",
        "company_domain": "",
        "company_org_type": "IT Services",
        "email": "tech2@gmail.com",
        "role": "technician",
        "team": "Software",
        "department": "IT Support",
        "token": "tok_abc123",
        "status": "pending",
        "expires_at": None,
    }
    with patch("app.routes.api.auth_api.ensure_saas_schema"), \
         patch("app.routes.api.auth_api.get_feature_config", return_value={}), \
         patch("app.routes.api.auth_api.get_invitation_by_token", return_value=invite_row), \
         patch("app.routes.api.auth_api.get_company", return_value=fake_company), \
         patch("app.routes.api.auth_api.get_user_by_email", return_value=None), \
         patch("app.routes.api.auth_api.ensure_within_plan"), \
         patch("app.routes.api.auth_api.create_user", return_value=72) as mock_inv_user, \
         patch("app.routes.api.auth_api.mark_invitation_accepted") as mock_accept:
        val_resp = client.get("/api/auth/invitations/tok_abc123")
        assert val_resp.status_code == 200
        assert val_resp.get_json()["invitation"]["company_name"] == "Nova IT Services"

        reg_resp = client.post(
            "/api/auth/register",
            json={
                "name": "Tech Two",
                "email": "tech2@gmail.com",
                "password": "password123",
                "invite_token": "tok_abc123",
            },
        )
        assert reg_resp.status_code == 201
        assert reg_resp.get_json()["pending_approval"] is False
        assert mock_inv_user.call_args.kwargs["status"] == "active"
        assert mock_inv_user.call_args.kwargs["company_id"] == 9
        mock_accept.assert_called_once_with(5, 72)

    # 4) Organization Admin can manage departments scoped to their company_id
    with patch("app.routes.api.admin_api.ensure_saas_schema"), \
         patch("app.routes.api.admin_api.add_department", return_value=3) as mock_dept, \
         patch("app.routes.api.admin_api.list_departments", return_value=[{"id": 3, "company_id": 9, "name": "SecOps", "is_active": 1}]):
        dept_resp = client.post("/api/admin/departments", json={"name": "SecOps", "description": "Security ops"})
        assert dept_resp.status_code == 201
        mock_dept.assert_called_once_with(9, "SecOps", "Security ops")









import os
from flask import Flask, jsonify, redirect, request, send_from_directory, session, url_for
from flask_mysqldb import MySQL
from app.config import Config
from flask_mail import Mail

mysql = MySQL() 
mail = Mail()


def create_app():
    Config.validate()
    app = Flask(__name__)
    app.config.from_object(Config)
    
    mysql.init_app(app)
    
    mail.init_app(app)

    # ROOT ROUTE MUST BE INSIDE create_app
    @app.route("/")
    def root():
        from flask import render_template, session
        role = session.get("role")
        if session.get("user_id") and role:
            if role == "super_admin":
                return redirect("/saas/dashboard")
            if role in ("admin", "company_admin"):
                return redirect("/admin/dashboard")
            if role == "technician":
                return redirect("/technician/dashboard")
            if role == "user":
                return redirect("/ticket/dashboard")
        return render_template("landing.html")

    @app.route("/login")
    def login_redirect():
        return redirect("/auth/login")

    @app.route("/register")
    def register_redirect():
        return redirect("/auth/register")

    # Import blueprints
    from app.routes.auth_routes import auth_bp
    from app.routes.user_routes import user_bp
    from app.routes.ticket_routes import ticket_bp
    from app.routes.technician_routes import technician_bp
    from app.routes.admin_routes import admin_bp
    from app.routes.kb_routes import kb  
    from app.routes.chatbot_routes import chatbot_bp
    from app.routes.saas_routes import saas_bp
    from app.routes.ticket_routes import attachment_bp
    from app.routes.api import api_bp
    from app.services.knowledge_loader import load_knowledge
    
    load_knowledge()
    

    # Register blueprints
    app.register_blueprint(api_bp)
    app.register_blueprint(auth_bp)
    app.register_blueprint(user_bp, url_prefix="/user")
    app.register_blueprint(ticket_bp, url_prefix="/ticket")
    app.register_blueprint(technician_bp)
    app.register_blueprint(admin_bp)
    app.register_blueprint(kb)
    app.register_blueprint(chatbot_bp)
    app.register_blueprint(saas_bp)
    app.register_blueprint(attachment_bp)

    @app.before_request
    def hydrate_existing_session():
        # Sessions created before tenant support are upgraded on their next request.
        from flask import session
        is_api = (request.path or "").startswith("/api/")
        if session.get("impersonation_id"):
            try:
                from app.models.saas_model import get_impersonation_session_status
                active_session = get_impersonation_session_status(session.get("impersonation_id"))
                if (not active_session or
                        active_session.get("super_admin_id") != session.get("impersonator_id") or
                        active_session.get("target_user_id") != session.get("user_id") or
                        active_session.get("company_id") != session.get("company_id")):
                    session.clear()
                    if is_api:
                        return jsonify({"error": "Session invalid. Please sign in again."}), 401
                    return redirect(url_for("auth.login"))
                target_role = (active_session.get("target_role") or "").lower()
                effective_role = "company_admin" if target_role == "admin" else target_role
                if (active_session.get("target_status") not in ("active", "enabled") or
                        active_session.get("company_status") != "active" or
                        active_session.get("subscription_status") in ("suspended", "canceled", "expired") or
                        effective_role not in ("company_admin", "technician", "user") or
                        effective_role != session.get("role") or
                        active_session.get("custom_role_key") != session.get("custom_role_key")):
                    from app.routes.saas_routes import _restore_impersonator
                    _restore_impersonator("target_unavailable")
                    if is_api:
                        return jsonify({"error": "Target account is no longer eligible. Super Admin session restored.", "impersonation_restored": True, "reason": "terminated"}), 401
                    return redirect(url_for("saas.impersonation", terminated=1))
                if active_session.get("ended_at"):
                    if active_session.get("end_reason") == "expired":
                        from app.routes.saas_routes import _restore_impersonator
                        _restore_impersonator("expired")
                        if is_api:
                            return jsonify({"error": "Impersonation session expired. Super Admin session restored.", "impersonation_restored": True, "reason": "expired"}), 401
                        return redirect(url_for("saas.impersonation", expired=1))
                    session.clear()
                    if is_api:
                        return jsonify({"error": "Support session ended."}), 401
                    return redirect(url_for("auth.login"))
                if active_session.get("is_expired"):
                    from app.routes.saas_routes import _restore_impersonator
                    _restore_impersonator("expired")
                    if is_api:
                        return jsonify({"error": "Impersonation session expired. Super Admin session restored.", "impersonation_restored": True, "reason": "expired"}), 401
                    return redirect(url_for("saas.impersonation", expired=1))
            except Exception:
                app.logger.exception("Could not validate impersonation session")
                if is_api:
                    return jsonify({"error": "Unable to validate this support session. Please retry shortly."}), 503
                return "Unable to validate this support session. Please retry shortly.", 503

            path = (request.path or "").lower()
            method = request.method.upper()
            if (path.startswith("/auth/") and path != "/auth/logout") or (path.startswith("/api/auth/") and path not in ("/api/auth/logout", "/api/auth/me")):
                msg = "Authentication and account settings are unavailable during impersonation."
                return (jsonify({"error": msg}), 403) if is_api else (msg, 403)
            sensitive = path.startswith("/saas/") or path.startswith("/api/saas/") or any(
                part in path for part in ("/billing", "/subscription", "/security", "/password", "/permission", "/role", "user", "/company", "/team", "/categor", "/sla", "/automation", "/settings")
            )
            exit_paths = ("/saas/impersonation/exit", "/api/saas/impersonation/exit")
            if path not in exit_paths and sensitive and (method not in ("GET", "HEAD", "OPTIONS") or "/delete" in path):
                msg = "This action is disabled during a support impersonation session."
                return (jsonify({"error": msg}), 403) if is_api else (msg, 403)
            if (path.startswith("/saas/") or path.startswith("/api/saas/")) and path not in exit_paths:
                msg = "Super Admin controls are unavailable while impersonating."
                return (jsonify({"error": msg}), 403) if is_api else (msg, 403)
        if session.get("user_id") and not session.get("company_id") and session.get("role") != "super_admin":
            from app.models.saas_model import ensure_saas_schema
            ensure_saas_schema()
            from app.models.user_model import get_connection
            connection = get_connection(); cursor = connection.cursor(dictionary=True)
            cursor.execute("SELECT role,company_id,custom_role_key FROM users WHERE id=%s", (session.get("user_id"),))
            user = cursor.fetchone()
            cursor.close(); connection.close()
            if not user:
                session.clear()
            else:
                session["company_id"] = user.get("company_id")
                session["role"] = "company_admin" if user.get("role") == "admin" else user.get("role")
                session["custom_role_key"] = user.get("custom_role_key")

    @app.before_request
    def serve_react_spa():
        if request.method != "GET":
            return None
        path = (request.path or "").lower()
        excluded_prefixes = (
            "/api/",
            "/static/",
            "/attachments/",
            "/ticket/api/",
            "/technician/analytics",
            "/saas/export/",
            "/saas/backups/download/",
            "/auth/logout",
        )
        if any(path.startswith(prefix) for prefix in excluded_prefixes):
            return None
        if path.startswith("/saas/invoices/") and (path.endswith("/download") or path.endswith("/pdf")):
            return None
        dist_dir = os.path.join(app.root_path, "static", "dist")
        index_path = os.path.join(dist_dir, "index.html")
        if os.path.isfile(index_path):
            return send_from_directory(dist_dir, "index.html")
        return None

    @app.after_request
    def audit_impersonated_request(response):
        if session.get("impersonation_id") and not (request.path or "").startswith("/static/"):
            try:
                from app.models.saas_model import audit_impersonation_action
                audit_impersonation_action(
                    session.get("impersonation_id"), session.get("impersonator_id"),
                    session.get("user_id"), session.get("company_id"), request.method,
                    request.path, request.endpoint, response.status_code,
                    (request.headers.get("X-Forwarded-For") or request.remote_addr or "")[:64],
                )
            except Exception:
                # Audit failures must not expose request data or break the ticket workflow.
                app.logger.exception("Could not persist impersonation audit event")
        return response

    @app.context_processor
    def inject_itsm_notifications():
        from flask import session
        if "user_id" not in session:
            return {"nav_notifications": [], "nav_unread_count": 0, "org_features": {}, "user_perms": {}}
        if session.get("role") == "super_admin":
            return {"nav_notifications": [], "nav_unread_count": 0, "org_features": {}, "user_perms": {}}
        try:
            from app.models.ticket_model import get_all_tickets, get_user_tickets
            from app.services.itsm_analytics_service import evaluate_sla_status
            from app.services.feature_service import get_org_feature_matrix
            from app.services.rbac_service import get_effective_permissions
            org_feats = get_org_feature_matrix(session.get("company_id"))
            user_perms = get_effective_permissions(
                role=session.get("role"),
                custom_role_key=session.get("custom_role_key"),
                company_id=session.get("company_id"),
            )

            role = session.get("role")
            if role in ("admin", "company_admin", "technician"):
                tickets = get_all_tickets()
            else:
                tickets = get_user_tickets(session["user_id"])

            alerts = []
            for t in tickets:
                sla = evaluate_sla_status(t)
                if sla["breached"] or sla["level"] == "warning" or t.get("escalated"):
                    alerts.append({
                        "id": t["id"],
                        "ticket_number": t.get("ticket_number") or f"TCK-{t['id']}",
                        "title": t.get("title"),
                        "status": sla["label"] if sla["label"] != "On Track" else "Escalated",
                        "level": "danger" if sla["breached"] or t.get("escalated") else "warning",
                    })
                if len(alerts) >= 6:
                    break
            return {"nav_notifications": alerts, "nav_unread_count": len(alerts), "org_features": org_feats, "user_perms": user_perms}
        except Exception:
            return {"nav_notifications": [], "nav_unread_count": 0, "org_features": {}, "user_perms": {}}

    return app

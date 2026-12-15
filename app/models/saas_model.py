"""Tenant, plan, subscription and billing persistence for the existing MySQL app."""
from datetime import date, datetime
from decimal import Decimal
import re
from app.models.user_model import get_connection

_SAAS_SCHEMA_READY = False
_DEFAULT_COMPANY_ID = None


def _columns(cursor, table):
    cursor.execute("""SELECT COLUMN_NAME FROM INFORMATION_SCHEMA.COLUMNS
                     WHERE TABLE_SCHEMA = DATABASE() AND TABLE_NAME = %s""", (table,))
    return {row[0] for row in cursor.fetchall()}


def ensure_saas_schema():
    """Idempotently upgrade the existing schema; legacy accounts join a default tenant."""
    global _SAAS_SCHEMA_READY, _DEFAULT_COMPANY_ID
    if _SAAS_SCHEMA_READY:
        return _DEFAULT_COMPANY_ID
    connection = get_connection()
    cursor = connection.cursor()
    try:
        cursor.execute("""CREATE TABLE IF NOT EXISTS companies (
            id INT AUTO_INCREMENT PRIMARY KEY,
            name VARCHAR(160) NOT NULL,
            slug VARCHAR(180) NOT NULL UNIQUE,
            domain VARCHAR(190) NULL,
            status VARCHAR(24) NOT NULL DEFAULT 'active',
            created_at TIMESTAMP NOT NULL DEFAULT CURRENT_TIMESTAMP
        ) ENGINE=InnoDB""")
        cursor.execute("""CREATE TABLE IF NOT EXISTS plans (
            id INT AUTO_INCREMENT PRIMARY KEY,
            name VARCHAR(100) NOT NULL,
            code VARCHAR(40) NOT NULL UNIQUE,
            price DECIMAL(10,2) NOT NULL DEFAULT 0,
            billing_interval VARCHAR(20) NOT NULL DEFAULT 'monthly',
            seat_limit INT NOT NULL DEFAULT 25,
            ticket_limit INT NOT NULL DEFAULT 1000,
            features TEXT NULL,
            is_active TINYINT(1) NOT NULL DEFAULT 1,
            created_at TIMESTAMP NOT NULL DEFAULT CURRENT_TIMESTAMP
        ) ENGINE=InnoDB""")
        cursor.execute("""CREATE TABLE IF NOT EXISTS subscriptions (
            id INT AUTO_INCREMENT PRIMARY KEY,
            company_id INT NOT NULL,
            plan_id INT NOT NULL,
            status VARCHAR(24) NOT NULL DEFAULT 'trialing',
            starts_on DATE NOT NULL,
            ends_on DATE NULL,
            created_at TIMESTAMP NOT NULL DEFAULT CURRENT_TIMESTAMP,
            INDEX idx_subscription_company (company_id),
            CONSTRAINT fk_subscription_company FOREIGN KEY (company_id) REFERENCES companies(id),
            CONSTRAINT fk_subscription_plan FOREIGN KEY (plan_id) REFERENCES plans(id)
        ) ENGINE=InnoDB""")
        cursor.execute("""CREATE TABLE IF NOT EXISTS billing_records (
            id INT AUTO_INCREMENT PRIMARY KEY,
            company_id INT NOT NULL,
            subscription_id INT NULL,
            amount DECIMAL(10,2) NOT NULL DEFAULT 0,
            currency CHAR(3) NOT NULL DEFAULT 'INR',
            status VARCHAR(24) NOT NULL DEFAULT 'pending',
            description VARCHAR(255) NULL,
            issued_on DATE NOT NULL,
            due_on DATE NULL,
            created_at TIMESTAMP NOT NULL DEFAULT CURRENT_TIMESTAMP,
            INDEX idx_billing_company (company_id),
            CONSTRAINT fk_billing_company FOREIGN KEY (company_id) REFERENCES companies(id)
        ) ENGINE=InnoDB""")
        cursor.execute("""CREATE TABLE IF NOT EXISTS platform_settings (
            setting_key VARCHAR(100) PRIMARY KEY,
            setting_value TEXT NULL,
            updated_at TIMESTAMP NOT NULL DEFAULT CURRENT_TIMESTAMP ON UPDATE CURRENT_TIMESTAMP
        ) ENGINE=InnoDB""")
        cursor.execute("""CREATE TABLE IF NOT EXISTS ticket_categories (
            id INT AUTO_INCREMENT PRIMARY KEY,
            company_id INT NOT NULL,
            name VARCHAR(100) NOT NULL,
            team VARCHAR(80) NOT NULL DEFAULT 'Software',
            description VARCHAR(255) NULL,
            is_active TINYINT(1) NOT NULL DEFAULT 1,
            created_at TIMESTAMP NOT NULL DEFAULT CURRENT_TIMESTAMP,
            UNIQUE KEY uq_company_category (company_id,name),
            INDEX idx_category_company (company_id),
            CONSTRAINT fk_category_company FOREIGN KEY (company_id) REFERENCES companies(id)
        ) ENGINE=InnoDB""")
        cursor.execute("""CREATE TABLE IF NOT EXISTS automation_rules (
            id INT AUTO_INCREMENT PRIMARY KEY,
            assignment VARCHAR(80) NULL,
            auto_close VARCHAR(80) NULL,
            notify_technician TINYINT(1) NOT NULL DEFAULT 0,
            notify_user TINYINT(1) NOT NULL DEFAULT 0,
            company_id INT NULL,
            created_at TIMESTAMP NOT NULL DEFAULT CURRENT_TIMESTAMP,
            INDEX idx_automation_company (company_id)
        ) ENGINE=InnoDB""")
        cursor.execute("""CREATE TABLE IF NOT EXISTS saas_audit_logs (
            id INT AUTO_INCREMENT PRIMARY KEY,
            actor_id INT NULL,
            actor_name VARCHAR(120) NULL,
            actor_email VARCHAR(190) NULL,
            action VARCHAR(120) NOT NULL,
            category VARCHAR(60) NOT NULL DEFAULT 'admin',
            target_type VARCHAR(60) NULL,
            target_id VARCHAR(60) NULL,
            details TEXT NULL,
            ip_address VARCHAR(64) NULL,
            created_at TIMESTAMP NOT NULL DEFAULT CURRENT_TIMESTAMP,
            INDEX idx_audit_category (category),
            INDEX idx_audit_created (created_at)
        ) ENGINE=InnoDB""")
        cursor.execute("""CREATE TABLE IF NOT EXISTS saas_impersonation_sessions (
            id BIGINT AUTO_INCREMENT PRIMARY KEY,
            super_admin_id INT NOT NULL,
            super_admin_name VARCHAR(120) NOT NULL,
            super_admin_email VARCHAR(190) NULL,
            target_user_id INT NULL,
            target_user_name VARCHAR(120) NOT NULL,
            target_user_email VARCHAR(190) NOT NULL,
            target_role VARCHAR(32) NOT NULL,
            company_id INT NULL,
            company_name VARCHAR(160) NOT NULL,
            reason VARCHAR(1000) NOT NULL,
            ip_address VARCHAR(64) NULL,
            started_at DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP,
            expires_at DATETIME NOT NULL,
            ended_at DATETIME NULL,
            end_reason VARCHAR(32) NULL,
            INDEX idx_impersonation_actor (super_admin_id, started_at),
            INDEX idx_impersonation_target (target_user_id, started_at),
            INDEX idx_impersonation_company (company_id, started_at)
        ) ENGINE=InnoDB""")
        cursor.execute("""CREATE TABLE IF NOT EXISTS saas_impersonation_audit (
            id BIGINT AUTO_INCREMENT PRIMARY KEY,
            impersonation_id BIGINT NOT NULL,
            super_admin_id INT NOT NULL,
            target_user_id INT NOT NULL,
            company_id INT NULL,
            method VARCHAR(10) NOT NULL,
            path VARCHAR(255) NOT NULL,
            endpoint VARCHAR(150) NULL,
            response_status INT NULL,
            ip_address VARCHAR(64) NULL,
            created_at TIMESTAMP NOT NULL DEFAULT CURRENT_TIMESTAMP,
            INDEX idx_impersonation_audit_session (impersonation_id, created_at),
            INDEX idx_impersonation_audit_actor (super_admin_id, created_at)
        ) ENGINE=InnoDB""")
        cursor.execute("""CREATE TABLE IF NOT EXISTS saas_announcements (
            id INT AUTO_INCREMENT PRIMARY KEY,
            title VARCHAR(180) NOT NULL,
            message TEXT NOT NULL,
            category VARCHAR(40) NOT NULL DEFAULT 'General Notices',
            priority VARCHAR(24) NOT NULL DEFAULT 'Medium',
            audience VARCHAR(40) NOT NULL DEFAULT 'all',
            audience_type VARCHAR(32) NOT NULL DEFAULT 'all',
            target_org_ids TEXT NULL,
            target_roles TEXT NULL,
            target_user_ids TEXT NULL,
            severity VARCHAR(24) NOT NULL DEFAULT 'info',
            is_published TINYINT(1) NOT NULL DEFAULT 1,
            is_html TINYINT(1) NOT NULL DEFAULT 0,
            publish_at DATETIME NULL,
            expires_at DATETIME NULL,
            published_at DATETIME NULL,
            created_by VARCHAR(120) NULL,
            created_at TIMESTAMP NOT NULL DEFAULT CURRENT_TIMESTAMP,
            updated_at TIMESTAMP NOT NULL DEFAULT CURRENT_TIMESTAMP ON UPDATE CURRENT_TIMESTAMP
        ) ENGINE=InnoDB""")
        ann_cols = _columns(cursor, "saas_announcements")
        ann_migrations = [
            ("category", "VARCHAR(40) NOT NULL DEFAULT 'General Notices'"),
            ("priority", "VARCHAR(24) NOT NULL DEFAULT 'Medium'"),
            ("audience_type", "VARCHAR(32) NOT NULL DEFAULT 'all'"),
            ("target_org_ids", "TEXT NULL"),
            ("target_roles", "TEXT NULL"),
            ("target_user_ids", "TEXT NULL"),
            ("is_html", "TINYINT(1) NOT NULL DEFAULT 0"),
            ("publish_at", "DATETIME NULL"),
            ("expires_at", "DATETIME NULL"),
            ("published_at", "DATETIME NULL"),
        ]
        for col_name, col_def in ann_migrations:
            if col_name not in ann_cols:
                cursor.execute(f"ALTER TABLE saas_announcements ADD COLUMN `{col_name}` {col_def}")

        cursor.execute("""CREATE TABLE IF NOT EXISTS saas_announcement_reads (
            id INT AUTO_INCREMENT PRIMARY KEY,
            announcement_id INT NOT NULL,
            user_id INT NOT NULL,
            company_id INT NULL,
            read_at TIMESTAMP NOT NULL DEFAULT CURRENT_TIMESTAMP,
            UNIQUE KEY uq_ann_user_read (announcement_id, user_id),
            INDEX idx_ann_read_user (user_id),
            CONSTRAINT fk_ann_read_ann FOREIGN KEY (announcement_id) REFERENCES saas_announcements(id) ON DELETE CASCADE
        ) ENGINE=InnoDB""")
        cursor.execute("""CREATE TABLE IF NOT EXISTS saas_notifications (
            id INT AUTO_INCREMENT PRIMARY KEY,
            company_id INT NULL,
            title VARCHAR(180) NOT NULL,
            message TEXT NOT NULL,
            category VARCHAR(40) NOT NULL DEFAULT 'update',
            status VARCHAR(24) NOT NULL DEFAULT 'sent',
            created_by VARCHAR(120) NULL,
            created_at TIMESTAMP NOT NULL DEFAULT CURRENT_TIMESTAMP,
            INDEX idx_notif_company (company_id)
        ) ENGINE=InnoDB""")
        cursor.execute("""CREATE TABLE IF NOT EXISTS saas_login_activity (
            id INT AUTO_INCREMENT PRIMARY KEY,
            user_id INT NULL,
            user_name VARCHAR(120) NOT NULL,
            user_email VARCHAR(190) NULL,
            user_role VARCHAR(32) NULL,
            company_id INT NULL,
            ip_address VARCHAR(64) NULL,
            user_status VARCHAR(24) NOT NULL DEFAULT 'active',
            is_session_active TINYINT(1) NOT NULL DEFAULT 1,
            login_at TIMESTAMP NOT NULL DEFAULT CURRENT_TIMESTAMP,
            logout_at TIMESTAMP NULL,
            INDEX idx_login_user (user_id),
            INDEX idx_login_time (login_at)
        ) ENGINE=InnoDB""")
        cursor.execute("""CREATE TABLE IF NOT EXISTS saas_features (
            id INT AUTO_INCREMENT PRIMARY KEY,
            feature_key VARCHAR(64) NOT NULL UNIQUE,
            name VARCHAR(120) NOT NULL,
            category VARCHAR(60) NOT NULL DEFAULT 'Ticketing',
            description TEXT NULL,
            is_enabled TINYINT(1) NOT NULL DEFAULT 1,
            maintenance_mode TINYINT(1) NOT NULL DEFAULT 0,
            maintenance_message VARCHAR(255) NULL,
            allowed_plans VARCHAR(255) NULL,
            rollout_mode VARCHAR(24) NOT NULL DEFAULT 'all',
            rollout_orgs TEXT NULL,
            usage_count INT NOT NULL DEFAULT 0,
            last_used_at TIMESTAMP NULL,
            updated_at TIMESTAMP NOT NULL DEFAULT CURRENT_TIMESTAMP ON UPDATE CURRENT_TIMESTAMP
        ) ENGINE=InnoDB""")
        cursor.execute("""CREATE TABLE IF NOT EXISTS saas_org_features (
            id INT AUTO_INCREMENT PRIMARY KEY,
            company_id INT NOT NULL,
            feature_key VARCHAR(64) NOT NULL,
            is_enabled TINYINT(1) NOT NULL DEFAULT 1,
            usage_count INT NOT NULL DEFAULT 0,
            last_used_at TIMESTAMP NULL,
            updated_at TIMESTAMP NOT NULL DEFAULT CURRENT_TIMESTAMP ON UPDATE CURRENT_TIMESTAMP,
            UNIQUE KEY uq_org_feature (company_id, feature_key)
        ) ENGINE=InnoDB""")
        cursor.execute("""CREATE TABLE IF NOT EXISTS saas_roles (
            id INT AUTO_INCREMENT PRIMARY KEY,
            role_key VARCHAR(64) NOT NULL UNIQUE,
            name VARCHAR(120) NOT NULL,
            description TEXT NULL,
            company_id INT NULL,
            base_role VARCHAR(32) NOT NULL DEFAULT 'user',
            is_system TINYINT(1) NOT NULL DEFAULT 0,
            is_active TINYINT(1) NOT NULL DEFAULT 1,
            created_by VARCHAR(120) NULL,
            created_at TIMESTAMP NOT NULL DEFAULT CURRENT_TIMESTAMP,
            updated_at TIMESTAMP NOT NULL DEFAULT CURRENT_TIMESTAMP ON UPDATE CURRENT_TIMESTAMP,
            INDEX idx_roles_company (company_id)
        ) ENGINE=InnoDB""")
        cursor.execute("""CREATE TABLE IF NOT EXISTS saas_role_permissions (
            id INT AUTO_INCREMENT PRIMARY KEY,
            role_key VARCHAR(64) NOT NULL,
            module_key VARCHAR(64) NOT NULL,
            can_view TINYINT(1) NOT NULL DEFAULT 0,
            can_create TINYINT(1) NOT NULL DEFAULT 0,
            can_edit TINYINT(1) NOT NULL DEFAULT 0,
            can_delete TINYINT(1) NOT NULL DEFAULT 0,
            can_approve TINYINT(1) NOT NULL DEFAULT 0,
            can_export TINYINT(1) NOT NULL DEFAULT 0,
            can_manage TINYINT(1) NOT NULL DEFAULT 0,
            UNIQUE KEY uq_role_mod (role_key, module_key)
        ) ENGINE=InnoDB""")

        cursor.execute("""CREATE TABLE IF NOT EXISTS saas_discounts (
            id INT AUTO_INCREMENT PRIMARY KEY,
            code VARCHAR(40) NOT NULL UNIQUE,
            name VARCHAR(120) NOT NULL,
            discount_type VARCHAR(20) NOT NULL DEFAULT 'percent',
            discount_value DECIMAL(10,2) NOT NULL DEFAULT 10,
            applicable_plan_codes TEXT NULL,
            valid_from DATE NULL,
            valid_until DATE NULL,
            max_redemptions INT NULL,
            redemption_count INT NOT NULL DEFAULT 0,
            is_active TINYINT(1) NOT NULL DEFAULT 1,
            created_at TIMESTAMP NOT NULL DEFAULT CURRENT_TIMESTAMP
        ) ENGINE=InnoDB""")
        cursor.execute("""CREATE TABLE IF NOT EXISTS saas_plan_history (
            id INT AUTO_INCREMENT PRIMARY KEY,
            plan_id INT NULL,
            plan_name VARCHAR(100) NOT NULL,
            plan_code VARCHAR(40) NOT NULL,
            change_type VARCHAR(40) NOT NULL,
            changed_by VARCHAR(120) NULL,
            previous_snapshot TEXT NULL,
            new_snapshot TEXT NULL,
            summary VARCHAR(255) NULL,
            created_at TIMESTAMP NOT NULL DEFAULT CURRENT_TIMESTAMP,
            INDEX idx_plan_hist_plan (plan_id, created_at)
        ) ENGINE=InnoDB""")
        cursor.execute("""CREATE TABLE IF NOT EXISTS saas_subscription_history (
            id INT AUTO_INCREMENT PRIMARY KEY,
            company_id INT NOT NULL,
            company_name VARCHAR(150) NOT NULL,
            subscription_id INT NULL,
            plan_id INT NULL,
            plan_name VARCHAR(100) NULL,
            event_type VARCHAR(48) NOT NULL,
            previous_status VARCHAR(32) NULL,
            new_status VARCHAR(32) NULL,
            previous_plan_name VARCHAR(100) NULL,
            new_plan_name VARCHAR(100) NULL,
            billing_cycle VARCHAR(20) NULL,
            amount_inr DECIMAL(10,2) NULL,
            reason VARCHAR(255) NULL,
            effective_date DATE NULL,
            details TEXT NULL,
            changed_by VARCHAR(120) NULL,
            created_at TIMESTAMP NOT NULL DEFAULT CURRENT_TIMESTAMP,
            INDEX idx_sub_hist_company (company_id, created_at)
        ) ENGINE=InnoDB""")
        cursor.execute("""CREATE TABLE IF NOT EXISTS saas_payment_transactions (
            id INT AUTO_INCREMENT PRIMARY KEY,
            transaction_ref VARCHAR(80) NOT NULL UNIQUE,
            gateway_provider VARCHAR(40) NOT NULL DEFAULT 'offline_bank',
            gateway_order_id VARCHAR(100) NULL,
            gateway_payment_id VARCHAR(100) NULL,
            gateway_signature_verified TINYINT(1) NOT NULL DEFAULT 0,
            verification_source VARCHAR(40) NOT NULL DEFAULT 'unverified',
            company_id INT NOT NULL,
            subscription_id INT NULL,
            billing_record_id INT NULL,
            plan_id INT NULL,
            plan_name VARCHAR(100) NULL,
            payment_method VARCHAR(40) NOT NULL DEFAULT 'bank_transfer',
            payment_method_hint VARCHAR(80) NULL,
            subtotal_inr DECIMAL(10,2) NOT NULL DEFAULT 0,
            gst_rate DECIMAL(5,2) NOT NULL DEFAULT 18.00,
            gst_amount_inr DECIMAL(10,2) NOT NULL DEFAULT 0,
            amount_inr DECIMAL(10,2) NOT NULL DEFAULT 0,
            currency CHAR(3) NOT NULL DEFAULT 'INR',
            status VARCHAR(24) NOT NULL DEFAULT 'pending',
            failure_reason VARCHAR(255) NULL,
            retry_count INT NOT NULL DEFAULT 0,
            reconciliation_status VARCHAR(24) NOT NULL DEFAULT 'unmatched',
            reconciled_by VARCHAR(120) NULL,
            reconciled_at TIMESTAMP NULL,
            paid_at TIMESTAMP NULL,
            is_recurring TINYINT(1) NOT NULL DEFAULT 0,
            notes VARCHAR(255) NULL,
            idempotency_key VARCHAR(80) NULL UNIQUE,
            created_by VARCHAR(120) NULL,
            created_at TIMESTAMP NOT NULL DEFAULT CURRENT_TIMESTAMP,
            INDEX idx_txn_company (company_id, created_at),
            INDEX idx_txn_billing (billing_record_id),
            INDEX idx_txn_gateway (gateway_payment_id)
        ) ENGINE=InnoDB""")
        cursor.execute("""CREATE TABLE IF NOT EXISTS saas_refund_requests (
            id INT AUTO_INCREMENT PRIMARY KEY,
            refund_ref VARCHAR(80) NOT NULL UNIQUE,
            transaction_id INT NOT NULL,
            billing_record_id INT NULL,
            company_id INT NOT NULL,
            amount_inr DECIMAL(10,2) NOT NULL DEFAULT 0,
            reason VARCHAR(255) NOT NULL,
            status VARCHAR(24) NOT NULL DEFAULT 'pending',
            requested_by VARCHAR(120) NULL,
            reviewed_by VARCHAR(120) NULL,
            review_note VARCHAR(255) NULL,
            gateway_refund_id VARCHAR(100) NULL,
            reviewed_at TIMESTAMP NULL,
            created_at TIMESTAMP NOT NULL DEFAULT CURRENT_TIMESTAMP,
            INDEX idx_refund_txn (transaction_id),
            INDEX idx_refund_company (company_id)
        ) ENGINE=InnoDB""")
        cursor.execute("""CREATE TABLE IF NOT EXISTS saas_credit_notes (
            id INT AUTO_INCREMENT PRIMARY KEY,
            credit_note_number VARCHAR(40) NOT NULL UNIQUE,
            billing_record_id INT NOT NULL,
            company_id INT NOT NULL,
            refund_request_id INT NULL,
            note_type VARCHAR(32) NOT NULL DEFAULT 'credit_note',
            subtotal_inr DECIMAL(10,2) NOT NULL DEFAULT 0,
            gst_amount_inr DECIMAL(10,2) NOT NULL DEFAULT 0,
            amount_inr DECIMAL(10,2) NOT NULL DEFAULT 0,
            reason VARCHAR(255) NOT NULL,
            status VARCHAR(24) NOT NULL DEFAULT 'issued',
            created_by VARCHAR(120) NULL,
            created_at TIMESTAMP NOT NULL DEFAULT CURRENT_TIMESTAMP,
            INDEX idx_cn_invoice (billing_record_id),
            INDEX idx_cn_company (company_id)
        ) ENGINE=InnoDB""")
        cursor.execute("""CREATE TABLE IF NOT EXISTS saas_invoice_activity (
            id INT AUTO_INCREMENT PRIMARY KEY,
            billing_record_id INT NOT NULL,
            company_id INT NOT NULL,
            action VARCHAR(48) NOT NULL,
            details TEXT NULL,
            actor_name VARCHAR(120) NULL,
            created_at TIMESTAMP NOT NULL DEFAULT CURRENT_TIMESTAMP,
            INDEX idx_inv_act_invoice (billing_record_id, created_at)
        ) ENGINE=InnoDB""")
        cursor.execute("""CREATE TABLE IF NOT EXISTS departments (
            id INT AUTO_INCREMENT PRIMARY KEY,
            company_id INT NOT NULL,
            name VARCHAR(100) NOT NULL,
            description VARCHAR(255) NULL,
            is_active TINYINT(1) NOT NULL DEFAULT 1,
            created_at TIMESTAMP NOT NULL DEFAULT CURRENT_TIMESTAMP,
            UNIQUE KEY uq_company_department (company_id, name),
            INDEX idx_department_company (company_id),
            CONSTRAINT fk_department_company FOREIGN KEY (company_id) REFERENCES companies(id)
        ) ENGINE=InnoDB""")
        cursor.execute("""CREATE TABLE IF NOT EXISTS organization_invitations (
            id INT AUTO_INCREMENT PRIMARY KEY,
            company_id INT NOT NULL,
            email VARCHAR(190) NULL,
            role VARCHAR(32) NOT NULL DEFAULT 'user',
            team VARCHAR(80) NULL,
            department VARCHAR(100) NULL,
            token VARCHAR(96) NOT NULL UNIQUE,
            invited_by INT NULL,
            status VARCHAR(24) NOT NULL DEFAULT 'pending',
            expires_at TIMESTAMP NULL,
            accepted_by INT NULL,
            accepted_at TIMESTAMP NULL,
            created_at TIMESTAMP NOT NULL DEFAULT CURRENT_TIMESTAMP,
            INDEX idx_invite_company (company_id),
            INDEX idx_invite_token (token),
            CONSTRAINT fk_invite_company FOREIGN KEY (company_id) REFERENCES companies(id)
        ) ENGINE=InnoDB""")

        c_cols = _columns(cursor, "companies")
        company_migrations = [
            ("email", "VARCHAR(190) NULL"),
            ("contact_number", "VARCHAR(40) NULL"),
            ("org_type", "VARCHAR(80) NULL"),
            ("billing_address", "TEXT NULL"),
            ("billing_state", "VARCHAR(80) NULL"),
            ("billing_gstin", "VARCHAR(24) NULL"),
            ("billing_email", "VARCHAR(190) NULL"),
        ]
        for col_name, col_def in company_migrations:
            if col_name not in c_cols:
                cursor.execute(f"ALTER TABLE companies ADD COLUMN `{col_name}` {col_def}")

        p_cols = _columns(cursor, "plans")
        plan_migrations = [
            ("yearly_price", "DECIMAL(10,2) NOT NULL DEFAULT 0"),
            ("is_custom_pricing", "TINYINT(1) NOT NULL DEFAULT 0"),
            ("custom_pricing_label", "VARCHAR(80) NULL"),
            ("description", "TEXT NULL"),
            ("employee_limit", "INT NOT NULL DEFAULT 25"),
            ("technician_limit", "INT NOT NULL DEFAULT 5"),
            ("attachment_limit_mb", "INT NOT NULL DEFAULT 10"),
            ("ai_chatbot_limit", "INT NOT NULL DEFAULT 500"),
            ("included_features", "TEXT NULL"),
            ("trial_days", "INT NOT NULL DEFAULT 14"),
            ("trial_eligible", "TINYINT(1) NOT NULL DEFAULT 1"),
            ("display_order", "INT NOT NULL DEFAULT 10"),
        ]
        for col_name, col_def in plan_migrations:
            if col_name not in p_cols:
                cursor.execute(f"ALTER TABLE plans ADD COLUMN `{col_name}` {col_def}")

        s_cols = _columns(cursor, "subscriptions")
        sub_migrations = [
            ("billing_cycle", "VARCHAR(20) NOT NULL DEFAULT 'monthly'"),
            ("discount_code", "VARCHAR(40) NULL"),
            ("trial_ends_on", "DATE NULL"),
            ("custom_price_inr", "DECIMAL(10,2) NULL"),
            ("cancellation_reason", "VARCHAR(255) NULL"),
            ("canceled_effective_on", "DATE NULL"),
            ("renewed_at", "DATE NULL"),
        ]
        for col_name, col_def in sub_migrations:
            if col_name not in s_cols:
                cursor.execute(f"ALTER TABLE subscriptions ADD COLUMN `{col_name}` {col_def}")

        b_cols = _columns(cursor, "billing_records")
        billing_migrations = [
            ("plan_id", "INT NULL"),
            ("plan_name", "VARCHAR(100) NULL"),
            ("billing_cycle", "VARCHAR(20) NULL"),
            ("subtotal_inr", "DECIMAL(10,2) NOT NULL DEFAULT 0"),
            ("gst_rate", "DECIMAL(5,2) NOT NULL DEFAULT 18.00"),
            ("gst_amount_inr", "DECIMAL(10,2) NOT NULL DEFAULT 0"),
            ("payment_method", "VARCHAR(40) NULL"),
            ("paid_at", "TIMESTAMP NULL"),
            ("reconciled", "TINYINT(1) NOT NULL DEFAULT 0"),
            ("reconciled_at", "TIMESTAMP NULL"),
            ("invoice_number", "VARCHAR(40) NULL"),
            ("invoice_type", "VARCHAR(24) NOT NULL DEFAULT 'invoice'"),
            ("billing_period_start", "DATE NULL"),
            ("billing_period_end", "DATE NULL"),
            ("plan_price_inr", "DECIMAL(10,2) NOT NULL DEFAULT 0"),
            ("discount_inr", "DECIMAL(10,2) NOT NULL DEFAULT 0"),
            ("additional_charges_inr", "DECIMAL(10,2) NOT NULL DEFAULT 0"),
            ("cgst_inr", "DECIMAL(10,2) NOT NULL DEFAULT 0"),
            ("sgst_inr", "DECIMAL(10,2) NOT NULL DEFAULT 0"),
            ("igst_inr", "DECIMAL(10,2) NOT NULL DEFAULT 0"),
            ("amount_paid_inr", "DECIMAL(10,2) NOT NULL DEFAULT 0"),
            ("credit_applied_inr", "DECIMAL(10,2) NOT NULL DEFAULT 0"),
            ("billing_address_snapshot", "TEXT NULL"),
            ("company_gstin_snapshot", "VARCHAR(24) NULL"),
            ("company_state_snapshot", "VARCHAR(80) NULL"),
            ("billing_email_snapshot", "VARCHAR(190) NULL"),
            ("billing_event_key", "VARCHAR(120) NULL"),
            ("cancellation_reason", "VARCHAR(255) NULL"),
            ("emailed_at", "TIMESTAMP NULL"),
            ("emailed_to", "VARCHAR(190) NULL"),
            ("notes", "TEXT NULL"),
            ("created_by", "VARCHAR(120) NULL"),
        ]
        for col_name, col_def in billing_migrations:
            if col_name not in b_cols:
                cursor.execute(f"ALTER TABLE billing_records ADD COLUMN `{col_name}` {col_def}")

        for table in ("users", "tickets"):
            cols = _columns(cursor, table)
            if "company_id" not in cols:
                cursor.execute(f"ALTER TABLE `{table}` ADD COLUMN company_id INT NULL, ADD INDEX idx_{table}_company (company_id)")
            if "department" not in cols:
                cursor.execute(f"ALTER TABLE `{table}` ADD COLUMN department VARCHAR(100) NULL")
        u_cols = _columns(cursor, "users")
        if "custom_role_key" not in u_cols:
            cursor.execute("ALTER TABLE users ADD COLUMN custom_role_key VARCHAR(64) NULL")
        if "status" not in u_cols:
            cursor.execute("ALTER TABLE users ADD COLUMN status VARCHAR(24) NOT NULL DEFAULT 'active'")
        # Knowledge articles are tenant data too. Keep legacy articles with the
        # legacy workspace and prevent reads across newly created workspaces.
        cursor.execute("SELECT COUNT(*) FROM INFORMATION_SCHEMA.TABLES WHERE TABLE_SCHEMA=DATABASE() AND TABLE_NAME='knowledge_base'")
        if cursor.fetchone()[0]:
            kb_cols = _columns(cursor, "knowledge_base")
            if "company_id" not in kb_cols:
                cursor.execute("ALTER TABLE knowledge_base ADD COLUMN company_id INT NULL, ADD INDEX idx_knowledge_base_company (company_id)")
        cursor.execute("SELECT COUNT(*) FROM INFORMATION_SCHEMA.TABLES WHERE TABLE_SCHEMA=DATABASE() AND TABLE_NAME='sla_rules'")
        if cursor.fetchone()[0]:
            sla_cols = _columns(cursor, "sla_rules")
            if "company_id" not in sla_cols:
                cursor.execute("ALTER TABLE sla_rules ADD COLUMN company_id INT NULL, ADD INDEX idx_sla_company (company_id)")
        cursor.execute("SELECT COUNT(*) FROM INFORMATION_SCHEMA.TABLES WHERE TABLE_SCHEMA=DATABASE() AND TABLE_NAME='automation_rules'")
        if cursor.fetchone()[0]:
            automation_cols = _columns(cursor, "automation_rules")
            if "company_id" not in automation_cols:
                cursor.execute("ALTER TABLE automation_rules ADD COLUMN company_id INT NULL, ADD INDEX idx_automation_company (company_id)")
        # Roles are strings throughout the current application; widen older compact columns safely.
        cursor.execute("ALTER TABLE users MODIFY role VARCHAR(32) NOT NULL")
        cursor.execute("SELECT id FROM companies WHERE slug='default-workspace' LIMIT 1")
        row = cursor.fetchone()
        if row:
            company_id = row[0]
        else:
            cursor.execute("INSERT INTO companies(name,slug,status) VALUES ('Default Workspace','default-workspace','active')")
            company_id = cursor.lastrowid
        cursor.execute("SELECT id FROM companies ORDER BY id")
        for tenant_row in cursor.fetchall():
            tenant_id = tenant_row[0]
            cursor.execute("SELECT COUNT(*) FROM ticket_categories WHERE company_id=%s", (tenant_id,))
            if cursor.fetchone()[0] == 0:
                cursor.executemany("""INSERT INTO ticket_categories(company_id,name,team,description)
                                    VALUES(%s,%s,%s,%s)""", [
                    (tenant_id, "Hardware", "Hardware", "Devices, peripherals, and equipment"),
                    (tenant_id, "Software", "Software", "Applications, installation, and operating systems"),
                    (tenant_id, "Network", "Networking", "VPN, Wi-Fi, and connectivity"),
                    (tenant_id, "Access / Login", "Software", "Accounts, identity, and access requests"),
                ])
            cursor.execute("SELECT COUNT(*) FROM departments WHERE company_id=%s", (tenant_id,))
            if cursor.fetchone()[0] == 0:
                cursor.executemany("""INSERT INTO departments(company_id,name,description)
                                    VALUES(%s,%s,%s)""", [
                    (tenant_id, "IT Support", "General IT helpdesk and service requests"),
                    (tenant_id, "Hardware", "Workstations, peripherals, and device provisioning"),
                    (tenant_id, "Software", "Enterprise applications, licenses, and access"),
                    (tenant_id, "Networking", "VPN, Wi-Fi, firewall, and connectivity"),
                ])
        cursor.execute("UPDATE users SET company_id=%s WHERE company_id IS NULL", (company_id,))
        cursor.execute("SELECT COUNT(*) FROM INFORMATION_SCHEMA.TABLES WHERE TABLE_SCHEMA=DATABASE() AND TABLE_NAME='knowledge_base'")
        if cursor.fetchone()[0]:
            cursor.execute("UPDATE knowledge_base SET company_id=%s WHERE company_id IS NULL", (company_id,))
        cursor.execute("UPDATE automation_rules SET company_id=%s WHERE company_id IS NULL", (company_id,))
        cursor.execute("""UPDATE users SET role='company_admin'
                         WHERE role='admin' AND company_id=%s""", (company_id,))
        cursor.execute("""UPDATE tickets t JOIN users u ON u.id=t.user_id
                         SET t.company_id=u.company_id WHERE t.company_id IS NULL""")
        cursor.execute("SELECT COUNT(*) FROM plans WHERE code<>'legacy'")
        if cursor.fetchone()[0] == 0:
            cursor.executemany("""INSERT INTO plans
                                (name,code,price,yearly_price,is_custom_pricing,custom_pricing_label,billing_interval,
                                 seat_limit,employee_limit,technician_limit,ticket_limit,attachment_limit_mb,ai_chatbot_limit,
                                 features,included_features,trial_days,trial_eligible,display_order,description)
                                VALUES(%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s)""", [
                ("Starter", "starter", 999, 9990, 0, None, "monthly", 25, 20, 5, 1000, 5, 250,
                 "Core ticketing, Knowledge Base, File Attachments",
                 "ticket_management,knowledge_base,file_attachments", 14, 1, 1,
                 "Essential IT service desk for small support teams."),
                ("Professional", "professional", 2499, 24990, 0, None, "monthly", 100, 80, 20, 10000, 25, 2500,
                 "AI triage, Chatbot, SLA escalation, Workflow automation",
                 "ticket_management,knowledge_base,file_attachments,ai_triage,chatbot,sla_escalation,automation_rules", 14, 1, 2,
                 "Automated ITSM workflows, AI classification, and SLA governance."),
                ("Enterprise", "enterprise", 0, 0, 1, "Custom Pricing", "yearly", 1000, 800, 200, 100000, 100, 50000,
                 "Full suite, Custom SLAs, Reports & Analytics export, Dedicated limits",
                 "ticket_management,knowledge_base,file_attachments,ai_triage,chatbot,sla_escalation,automation_rules,reports_export", 30, 1, 3,
                 "Tailored enterprise capacity, full AI/ML suite, and compliance reporting."),
            ])
        cursor.execute("SELECT id FROM plans WHERE code='legacy' LIMIT 1")
        legacy = cursor.fetchone()
        if not legacy:
            cursor.execute("""INSERT INTO plans(name,code,price,billing_interval,seat_limit,ticket_limit,features,is_active)
                             VALUES('Legacy Workspace','legacy',0,'monthly',1000000,1000000000,
                                    'Existing workspace compatibility',0)""")
            legacy_plan_id = cursor.lastrowid
        else:
            legacy_plan_id = legacy[0]
        cursor.execute("SELECT id FROM subscriptions WHERE company_id=%s LIMIT 1", (company_id,))
        if not cursor.fetchone():
            cursor.execute("INSERT INTO subscriptions(company_id,plan_id,status,starts_on) VALUES(%s,%s,'active',CURRENT_DATE)",
                           (company_id, legacy_plan_id))
        cursor.execute("""SELECT COUNT(*) FROM INFORMATION_SCHEMA.TABLES
                         WHERE TABLE_SCHEMA=DATABASE() AND TABLE_NAME='sla_rules'""")
        if cursor.fetchone()[0]:
            cursor.execute("SELECT COUNT(*) FROM sla_rules WHERE company_id=%s", (company_id,))
            if cursor.fetchone()[0] == 0:
                cursor.execute("""INSERT INTO sla_rules(priority,first_response_minutes,resolution_hours,company_id)
                                 SELECT priority,first_response_minutes,resolution_hours,%s
                                 FROM sla_rules WHERE company_id IS NULL""", (company_id,))
        # Optional first platform owner. No public bootstrap endpoint is exposed.
        import os
        owner_email = os.getenv("SAAS_SUPER_ADMIN_EMAIL", "").strip().lower()
        owner_password = os.getenv("SAAS_SUPER_ADMIN_PASSWORD", "")
        cursor.executemany("""INSERT IGNORE INTO saas_features
                              (feature_key, name, category, description, is_enabled, maintenance_mode, allowed_plans, rollout_mode)
                              VALUES (%s,%s,%s,%s,1,0,'','all')""", [
            ("ticket_management", "Ticket Management", "Ticketing", "Core helpdesk ticket creation, triage, status lifecycle, and user replies."),
            ("ai_triage", "AI Ticket Classification", "AI & Automation", "TF-IDF machine learning classification for ticket category, priority, and agent recommendations."),
            ("chatbot", "AI Support Chatbot", "AI & Automation", "Conversational NLP self-service assistant for employee troubleshooting."),
            ("knowledge_base", "Knowledge Base", "Knowledge & Collaboration", "Self-service IT troubleshooting articles and category guides."),
            ("sla_escalation", "SLA & Auto-Escalation", "SLA & Operations", "Response/resolution SLA countdowns, breach alerts, and escalation triggers."),
            ("automation_rules", "Workflow Automation", "AI & Automation", "Rule-based ticket auto-assignment, auto-close, and event notifications."),
            ("technician_management", "Technician & Team Queue", "Ticketing", "Support team queues, technician workload tracking, and agent analytics."),
            ("file_attachments", "File Attachments", "Security & Reporting", "Ticket file uploads, extension filtering, and size enforcement."),
            ("email_notifications", "Email & Notifications", "SLA & Operations", "Automated outbound email notifications for ticket creation, updates, and SLA breaches."),
            ("reports_export", "Analytics & CSV Exports", "Security & Reporting", "Executive KPI reporting dashboards and dataset CSV exports."),
        ])
        cursor.executemany("""INSERT IGNORE INTO saas_roles
                              (role_key, name, description, company_id, base_role, is_system, is_active, created_by)
                              VALUES (%s,%s,%s,NULL,%s,1,1,'System')""", [
            ("super_admin", "SaaS Super Admin", "Full multi-organization platform governance, billing, security, feature flags, and RBAC.", "super_admin"),
            ("company_admin", "Company Admin", "Organization-level administrator managing workspace users, roles, tickets, SLAs, automation, and reports.", "company_admin"),
            ("technician", "Technician", "Support agent handling assigned queues, updates, internal notes, KB, and analytics.", "technician"),
            ("user", "User / Employee", "Employee requester submitting support tickets, attachments, chatbot queries, and viewing Knowledge Base.", "user"),
        ])
        from app.services.rbac_service import seed_default_role_permissions_rows
        perm_seed_rows = seed_default_role_permissions_rows()
        if perm_seed_rows:
            cursor.executemany("""INSERT IGNORE INTO saas_role_permissions
                                  (role_key, module_key, can_view, can_create, can_edit, can_delete, can_approve, can_export, can_manage)
                                  VALUES (%s,%s,%s,%s,%s,%s,%s,%s,%s)""", perm_seed_rows)
        if owner_email and owner_password:
            cursor.execute("SELECT id FROM users WHERE LOWER(email)=%s LIMIT 1", (owner_email,))
            if not cursor.fetchone():
                from werkzeug.security import generate_password_hash
                cursor.execute("""INSERT INTO users(name,email,password,role,company_id)
                                 VALUES(%s,%s,%s,'super_admin',NULL)""",
                               (os.getenv("SAAS_SUPER_ADMIN_NAME", "Platform Owner"), owner_email,
                                generate_password_hash(owner_password)))
        connection.commit()
        _DEFAULT_COMPANY_ID = company_id
        _SAAS_SCHEMA_READY = True
        return company_id
    finally:
        cursor.close()
        connection.close()


def list_companies():
    connection = get_connection()
    cursor = connection.cursor(dictionary=True)
    cursor.execute("""SELECT c.*, p.name AS plan_name, p.code AS plan_code,
                             CASE WHEN s.ends_on IS NOT NULL AND s.ends_on<CURDATE() THEN 'expired' ELSE s.status END AS subscription_status,
                             s.ends_on AS subscription_ends,
                             (SELECT COUNT(*) FROM users u WHERE u.company_id=c.id) AS user_count
                      FROM companies c LEFT JOIN subscriptions s ON s.id=(
                          SELECT MAX(s2.id) FROM subscriptions s2 WHERE s2.company_id=c.id)
                      LEFT JOIN plans p ON p.id=s.plan_id ORDER BY c.name""")
    rows = cursor.fetchall()
    cursor.close(); connection.close()
    return rows


def get_company(company_id):
    connection = get_connection()
    cursor = connection.cursor(dictionary=True)
    cursor.execute("""SELECT c.*,
                      CASE WHEN s.ends_on IS NOT NULL AND s.ends_on<CURDATE() THEN 'expired' ELSE s.status END AS subscription_status,
                      s.plan_id, s.ends_on AS subscription_ends, p.name AS plan_name, p.code AS plan_code
                      FROM companies c LEFT JOIN subscriptions s ON s.id=(
                          SELECT MAX(s2.id) FROM subscriptions s2 WHERE s2.company_id=c.id)
                      LEFT JOIN plans p ON p.id=s.plan_id WHERE c.id=%s""", (company_id,))
    row = cursor.fetchone()
    cursor.close(); connection.close()
    return row


def list_categories(company_id, include_inactive=False):
    connection = get_connection(); cursor = connection.cursor(dictionary=True)
    query = "SELECT * FROM ticket_categories WHERE company_id=%s"
    if not include_inactive:
        query += " AND is_active=1"
    query += " ORDER BY name"
    cursor.execute(query, (company_id,))
    rows = cursor.fetchall(); cursor.close(); connection.close()
    return rows


def add_category(company_id, name, team, description):
    connection = get_connection(); cursor = connection.cursor()
    cursor.execute("INSERT INTO ticket_categories(company_id,name,team,description) VALUES(%s,%s,%s,%s)",
                   (company_id, name, team, description or None))
    connection.commit(); cursor.close(); connection.close()


def deactivate_category(company_id, category_id):
    connection = get_connection(); cursor = connection.cursor()
    cursor.execute("UPDATE ticket_categories SET is_active=0 WHERE company_id=%s AND id=%s",
                   (company_id, category_id))
    connection.commit(); cursor.close(); connection.close()


def ensure_within_plan(company_id, resource, extra=None):
    """Raise ValueError when the tenant reached its subscription quota or trial expired."""
    if not company_id:
        return
    connection = get_connection(); cursor = connection.cursor(dictionary=True)
    cursor.execute("""SELECT p.*, s.status AS sub_status, s.ends_on, s.trial_ends_on
                      FROM subscriptions s JOIN plans p ON p.id=s.plan_id
                      WHERE s.company_id=%s ORDER BY s.id DESC LIMIT 1""", (company_id,))
    sub = cursor.fetchone()
    if sub:
        if sub["sub_status"] in ("canceled", "suspended", "expired") or (sub.get("ends_on") and sub["ends_on"] < date.today()):
            cursor.close(); connection.close()
            raise ValueError("This workspace subscription is inactive. Contact your Company Admin.")
        if sub["sub_status"] == "trialing" and sub.get("trial_ends_on") and sub["trial_ends_on"] < date.today():
            cursor.close(); connection.close()
            raise ValueError("Your free trial has expired. Upgrade or activate a subscription plan to continue.")

        if resource == "attachments":
            max_mb = int(sub.get("attachment_limit_mb") or 0)
            size_mb = float(extra or 0)
            if max_mb > 0 and size_mb > max_mb:
                cursor.close(); connection.close()
                raise ValueError(f"Attachment exceeds your plan's {max_mb} MB limit ({sub.get('name', 'Current')} Plan).")
            cursor.close(); connection.close()
            return

        if resource == "ai":
            ai_limit = int(sub.get("ai_chatbot_limit") or 0)
            if ai_limit > 0:
                cursor.execute("""SELECT COALESCE(SUM(usage_count), 0) AS used
                                  FROM saas_org_features
                                  WHERE company_id=%s AND feature_key IN ('ai_triage', 'chatbot')""", (company_id,))
                used = int((cursor.fetchone() or {}).get("used") or 0)
                if used >= ai_limit:
                    cursor.close(); connection.close()
                    raise ValueError(f"This workspace reached its {ai_limit} AI/Chatbot usage limit on the {sub.get('name', 'Current')} plan.")
            cursor.close(); connection.close()
            return

        if resource == "employees":
            limit = int(sub.get("employee_limit") or sub.get("seat_limit") or 0)
            cursor.execute("SELECT COUNT(*) AS cnt FROM users WHERE company_id=%s AND role='user'", (company_id,))
        elif resource == "technicians":
            limit = int(sub.get("technician_limit") or sub.get("seat_limit") or 0)
            cursor.execute("SELECT COUNT(*) AS cnt FROM users WHERE company_id=%s AND role='technician'", (company_id,))
        elif resource == "seats":
            limit = int(sub.get("seat_limit") or 0)
            cursor.execute("SELECT COUNT(*) AS cnt FROM users WHERE company_id=%s", (company_id,))
        else:
            limit = int(sub.get("ticket_limit") or 0)
            cursor.execute("SELECT COUNT(*) AS cnt FROM tickets WHERE company_id=%s", (company_id,))
        count = int((cursor.fetchone() or {}).get("cnt") or 0)
        if limit > 0 and count >= limit:
            cursor.close(); connection.close()
            raise ValueError(f"This workspace has reached its subscription {resource} limit ({count}/{limit} on {sub.get('name', 'Current')} Plan).")
    cursor.close(); connection.close()


def create_company(name, domain, plan_id, email=None, contact_number=None, org_type=None):
    from datetime import date
    connection = get_connection()
    cursor = connection.cursor()
    slug = re.sub(r"[^a-z0-9]+", "-", name.lower()).strip("-") or "organization"
    cursor.execute("SELECT COUNT(*) FROM companies WHERE slug=%s OR name=%s", (slug, name))
    if cursor.fetchone()[0]:
        cursor.close(); connection.close()
        raise ValueError("An organization with this name already exists.")
    cursor.execute(
        "INSERT INTO companies(name,slug,domain,email,contact_number,org_type) VALUES(%s,%s,%s,%s,%s,%s)",
        (name, slug, (domain or None), (email or None), (contact_number or None), (org_type or None)),
    )
    company_id = cursor.lastrowid
    cursor.execute("INSERT INTO subscriptions(company_id,plan_id,status,starts_on) VALUES(%s,%s,'trialing',%s)",
                   (company_id, plan_id, date.today()))
    cursor.execute("""SELECT COUNT(*) FROM INFORMATION_SCHEMA.TABLES
                     WHERE TABLE_SCHEMA=DATABASE() AND TABLE_NAME='automation_rules'""")
    if cursor.fetchone()[0]:
        cursor.execute("""INSERT INTO automation_rules(assignment,auto_close,notify_technician,notify_user,company_id)
                         SELECT assignment,auto_close,notify_technician,notify_user,%s FROM automation_rules
                         WHERE company_id=(SELECT MIN(id) FROM companies WHERE id<>%s)
                           AND NOT EXISTS (SELECT 1 FROM automation_rules own WHERE own.company_id=%s) LIMIT 1""",
                       (company_id, company_id, company_id))
    cursor.executemany("""INSERT INTO ticket_categories(company_id,name,team,description)
                         VALUES(%s,%s,%s,%s)""", [
        (company_id, "Hardware", "Hardware", "Devices, peripherals, and equipment"),
        (company_id, "Software", "Software", "Applications, installation, and operating systems"),
        (company_id, "Network", "Networking", "VPN, Wi-Fi, and connectivity"),
        (company_id, "Access / Login", "Software", "Accounts, identity, and access requests"),
    ])
    cursor.executemany("""INSERT INTO departments(company_id,name,description)
                         VALUES(%s,%s,%s)""", [
        (company_id, "IT Support", "General IT helpdesk and service requests"),
        (company_id, "Hardware", "Workstations, peripherals, and device provisioning"),
        (company_id, "Software", "Enterprise applications, licenses, and access"),
        (company_id, "Networking", "VPN, Wi-Fi, firewall, and connectivity"),
    ])
    cursor.execute("""SELECT COUNT(*) FROM INFORMATION_SCHEMA.TABLES
                     WHERE TABLE_SCHEMA=DATABASE() AND TABLE_NAME='sla_rules'""")
    if cursor.fetchone()[0]:
        cursor.execute("""INSERT INTO sla_rules(priority,first_response_minutes,resolution_hours,company_id)
                         SELECT r.priority,r.first_response_minutes,r.resolution_hours,%s
                         FROM sla_rules r WHERE r.company_id=(SELECT MIN(id) FROM companies WHERE id<>%s)
                           AND NOT EXISTS (SELECT 1 FROM sla_rules own WHERE own.company_id=%s)""",
                       (company_id, company_id, company_id))
    connection.commit()
    cursor.close(); connection.close()
    return company_id


def list_plans(active_only=False):
    connection = get_connection()
    cursor = connection.cursor(dictionary=True)
    cursor.execute("SELECT * FROM plans" + (" WHERE is_active=1" if active_only else "") + " ORDER BY display_order ASC, is_custom_pricing ASC, price ASC, id ASC")
    rows = cursor.fetchall()
    cursor.close(); connection.close()
    return rows


def get_plan(plan_id):
    connection = get_connection()
    cursor = connection.cursor(dictionary=True)
    cursor.execute("SELECT * FROM plans WHERE id=%s", (plan_id,))
    row = cursor.fetchone()
    cursor.close(); connection.close()
    return row


def save_plan(data, plan_id=None):
    connection = get_connection()
    cursor = connection.cursor()
    values = (
        data["name"],
        data["code"],
        data["price"],
        data.get("yearly_price", 0),
        1 if data.get("is_custom_pricing") else 0,
        data.get("custom_pricing_label") or ("Custom Pricing" if data.get("is_custom_pricing") else None),
        data.get("description") or "",
        data["billing_interval"],
        data["seat_limit"],
        data.get("employee_limit", data["seat_limit"]),
        data.get("technician_limit", 5),
        data["ticket_limit"],
        data.get("attachment_limit_mb", 10),
        data.get("ai_chatbot_limit", 500),
        data.get("features", ""),
        data.get("included_features", ""),
        data.get("trial_days", 14),
        1 if data.get("trial_eligible", True) else 0,
        data.get("display_order", 10),
        1 if data.get("is_active", 1) else 0,
    )
    if plan_id:
        cursor.execute("""UPDATE plans SET
                       name=%s,code=%s,price=%s,yearly_price=%s,is_custom_pricing=%s,
                       custom_pricing_label=%s,description=%s,billing_interval=%s,
                       seat_limit=%s,employee_limit=%s,technician_limit=%s,ticket_limit=%s,
                       attachment_limit_mb=%s,ai_chatbot_limit=%s,features=%s,included_features=%s,
                       trial_days=%s,trial_eligible=%s,display_order=%s,is_active=%s
                       WHERE id=%s""", values + (plan_id,))
        saved_id = plan_id
    else:
        cursor.execute("""INSERT INTO plans
                       (name,code,price,yearly_price,is_custom_pricing,custom_pricing_label,description,
                        billing_interval,seat_limit,employee_limit,technician_limit,ticket_limit,
                        attachment_limit_mb,ai_chatbot_limit,features,included_features,
                        trial_days,trial_eligible,display_order,is_active)
                       VALUES(%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s)""", values)
        saved_id = cursor.lastrowid
    connection.commit()
    cursor.close(); connection.close()
    return saved_id


def set_plan_active(plan_id, is_active):
    connection = get_connection(); cursor = connection.cursor()
    cursor.execute("UPDATE plans SET is_active=%s WHERE id=%s", (1 if is_active else 0, plan_id))
    connection.commit(); cursor.close(); connection.close()


def get_platform_metrics():
    connection = get_connection()
    cursor = connection.cursor(dictionary=True)
    cursor.execute("SELECT COUNT(*) AS companies FROM companies")
    metrics = cursor.fetchone()
    cursor.execute("SELECT COUNT(*) AS users FROM users")
    metrics["users"] = cursor.fetchone()["users"]
    cursor.execute("SELECT COUNT(*) AS tickets FROM tickets")
    metrics["tickets"] = cursor.fetchone()["tickets"]
    cursor.execute("SELECT COALESCE(SUM(amount),0) AS mrr FROM billing_records WHERE status='paid' AND issued_on >= DATE_FORMAT(CURDATE(), '%Y-%m-01')")
    metrics["mrr"] = cursor.fetchone()["mrr"]
    cursor.execute("SELECT COUNT(*) AS active_subscriptions FROM subscriptions WHERE status IN ('active','trialing') AND (ends_on IS NULL OR ends_on>=CURDATE())")
    metrics["active_subscriptions"] = cursor.fetchone()["active_subscriptions"]
    cursor.close(); connection.close()
    return metrics


def list_billing_records():
    connection = get_connection()
    cursor = connection.cursor(dictionary=True)
    cursor.execute("""SELECT b.*, c.name AS company_name, c.domain AS company_domain,
                             c.billing_address, c.billing_state, c.billing_gstin, c.billing_email,
                             (SELECT MAX(u.email) FROM users u WHERE u.company_id=c.id AND u.role IN ('company_admin','admin') AND u.status='active') AS admin_email,
                             (SELECT COALESCE(SUM(t.amount_inr), 0) FROM saas_payment_transactions t WHERE t.billing_record_id=b.id AND t.status='successful') AS verified_paid_inr,
                             (SELECT t.transaction_ref FROM saas_payment_transactions t WHERE t.billing_record_id=b.id ORDER BY t.id DESC LIMIT 1) AS latest_txn_ref
                      FROM billing_records b
                      JOIN companies c ON c.id=b.company_id ORDER BY b.issued_on DESC,b.id DESC""")
    rows = cursor.fetchall()
    cursor.close(); connection.close()
    return rows


def create_billing_record(
    company_id,
    amount,
    currency,
    status,
    description,
    due_on,
    subscription_id=None,
    plan_id=None,
    plan_name=None,
    billing_cycle=None,
    subtotal_inr=None,
    gst_rate=Decimal("0.00"),
    gst_amount_inr=Decimal("0.00"),
    payment_method=None,
    invoice_number=None,
    billing_period_start=None,
    billing_period_end=None,
    plan_price_inr=None,
    discount_inr=Decimal("0.00"),
    additional_charges_inr=Decimal("0.00"),
    cgst_inr=Decimal("0.00"),
    sgst_inr=Decimal("0.00"),
    igst_inr=Decimal("0.00"),
    billing_address_snapshot=None,
    company_gstin_snapshot=None,
    company_state_snapshot=None,
    billing_email_snapshot=None,
    billing_event_key=None,
    notes=None,
    created_by=None,
):
    import secrets
    connection = get_connection()
    cursor = connection.cursor()
    paid_at_sql = "NOW()" if status == "paid" else "NULL"
    sub_amt = Decimal(str(subtotal_inr)) if subtotal_inr is not None else Decimal(str(amount))
    base_plan_amt = Decimal(str(plan_price_inr)) if plan_price_inr is not None else sub_amt
    inv_no = invoice_number or f"SD-INV-{date.today().year}-{secrets.token_hex(3).upper()}"
    cursor.execute(f"""INSERT INTO billing_records
                      (company_id,subscription_id,plan_id,plan_name,billing_cycle,
                       invoice_number,invoice_type,billing_period_start,billing_period_end,
                       plan_price_inr,discount_inr,additional_charges_inr,
                       subtotal_inr,gst_rate,cgst_inr,sgst_inr,igst_inr,gst_amount_inr,
                       amount,amount_paid_inr,currency,status,payment_method,description,
                       billing_address_snapshot,company_gstin_snapshot,company_state_snapshot,billing_email_snapshot,
                       billing_event_key,notes,created_by,issued_on,due_on,paid_at)
                      VALUES(%s,%s,%s,%s,%s,%s,'invoice',%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,{paid_at_sql})""",
                   (
                       company_id, subscription_id, plan_id, plan_name, billing_cycle,
                       inv_no, billing_period_start, billing_period_end,
                       base_plan_amt, discount_inr, additional_charges_inr,
                       sub_amt, gst_rate, cgst_inr, sgst_inr, igst_inr, gst_amount_inr,
                       amount, Decimal(str(amount)) if status == "paid" else Decimal("0.00"),
                       currency, status, payment_method, description,
                       billing_address_snapshot, company_gstin_snapshot, company_state_snapshot, billing_email_snapshot,
                       billing_event_key, notes, created_by, date.today(), due_on or None,
                   ))
    record_id = cursor.lastrowid
    if not invoice_number:
        final_no = f"SD-INV-{date.today().year}-{record_id:04d}"
        cursor.execute("UPDATE billing_records SET invoice_number=%s WHERE id=%s", (final_no, record_id))
    connection.commit()
    cursor.close(); connection.close()
    return record_id


def find_billing_record_by_event_key(event_key):
    if not event_key:
        return None
    connection = get_connection(); cursor = connection.cursor(dictionary=True)
    cursor.execute("SELECT * FROM billing_records WHERE billing_event_key=%s LIMIT 1", (event_key,))
    row = cursor.fetchone()
    cursor.close(); connection.close()
    return row


def save_company_billing_profile(company_id, billing_address=None, billing_state=None, billing_gstin=None, billing_email=None):
    connection = get_connection(); cursor = connection.cursor()
    cursor.execute("""UPDATE companies
                      SET billing_address=%s, billing_state=%s, billing_gstin=%s, billing_email=%s
                      WHERE id=%s""",
                   (billing_address or None, billing_state or None, (billing_gstin or "").upper() or None, billing_email or None, company_id))
    connection.commit(); cursor.close(); connection.close()


def update_subscription(company_id, plan_id, status, ends_on=None, billing_cycle=None, discount_code=None, trial_ends_on=None, custom_price_inr=None, cancellation_reason=None, canceled_effective_on=None, renewed_at=None):
    if status not in ("trialing", "active", "past_due", "suspended", "canceled", "expired"):
        raise ValueError("Invalid subscription status.")
    connection = get_connection(); cursor = connection.cursor(dictionary=True)
    cursor.execute("SELECT id FROM companies WHERE id=%s", (company_id,))
    if not cursor.fetchone():
        cursor.close(); connection.close()
        raise ValueError("Organization not found.")
    cursor.execute("SELECT id, billing_interval FROM plans WHERE id=%s", (plan_id,))
    plan_row = cursor.fetchone()
    if not plan_row:
        cursor.close(); connection.close()
        raise ValueError("Subscription plan not found.")
    cycle = billing_cycle or plan_row.get("billing_interval") or "monthly"
    cursor.execute("SELECT id FROM subscriptions WHERE company_id=%s ORDER BY id DESC LIMIT 1", (company_id,))
    row = cursor.fetchone()
    if row:
        cursor.execute("""UPDATE subscriptions
                          SET plan_id=%s,status=%s,ends_on=%s,billing_cycle=%s,
                              discount_code=%s,trial_ends_on=%s,custom_price_inr=%s,
                              cancellation_reason=%s,canceled_effective_on=%s,
                              renewed_at=COALESCE(%s, renewed_at)
                          WHERE id=%s""",
                       (plan_id, status, ends_on, cycle, discount_code, trial_ends_on, custom_price_inr,
                        cancellation_reason, canceled_effective_on, renewed_at, row["id"]))
    else:
        cursor.execute("""INSERT INTO subscriptions
                          (company_id,plan_id,status,starts_on,ends_on,billing_cycle,discount_code,trial_ends_on,custom_price_inr,cancellation_reason,canceled_effective_on,renewed_at)
                          VALUES(%s,%s,%s,CURRENT_DATE,%s,%s,%s,%s,%s,%s,%s,%s)""",
                       (company_id, plan_id, status, ends_on, cycle, discount_code, trial_ends_on, custom_price_inr,
                        cancellation_reason, canceled_effective_on, renewed_at))
    connection.commit(); cursor.close(); connection.close()


def list_platform_users():
    connection = get_connection(); cursor = connection.cursor(dictionary=True)
    cursor.execute("""SELECT u.id,u.name,u.email,u.role,u.team,u.custom_role_key,
                             COALESCE(NULLIF(u.custom_role_key, ''), CASE WHEN u.role='admin' THEN 'company_admin' ELSE u.role END) AS effective_role_key,
                             LOWER(COALESCE(u.status,'active')) AS status,u.company_id,c.name AS company_name
                      FROM users u LEFT JOIN companies c ON c.id=u.company_id ORDER BY c.name,u.name""")
    rows = cursor.fetchall(); cursor.close(); connection.close()
    return rows


def update_user_access(user_id, status):
    if status not in ("active", "suspended", "blocked", "inactive"):
        raise ValueError("Invalid account status.")
    connection = get_connection(); cursor = connection.cursor(dictionary=True)
    cursor.execute("SELECT id, role FROM users WHERE id=%s", (user_id,))
    user = cursor.fetchone()
    if not user:
        cursor.close(); connection.close()
        raise ValueError("User not found.")
    if (user.get("role") or "").lower() == "super_admin":
        cursor.close(); connection.close()
        raise ValueError("Super Admin account cannot be blocked or suspended.")
    cursor.execute("UPDATE users SET status=%s WHERE id=%s", (status, user_id))
    connection.commit(); cursor.close(); connection.close()


def delete_platform_user(user_id):
    connection = get_connection(); cursor = connection.cursor(dictionary=True)
    cursor.execute("SELECT id, role, email FROM users WHERE id=%s", (user_id,))
    user = cursor.fetchone()
    if not user:
        cursor.close(); connection.close()
        raise ValueError("User not found.")
    if (user.get("role") or "").lower() == "super_admin":
        cursor.close(); connection.close()
        raise ValueError("Super Admin account cannot be deleted.")
    cursor.execute("UPDATE tickets SET assigned_to=NULL WHERE assigned_to=%s", (user_id,))
    cursor.execute("SELECT COUNT(*) AS cnt FROM INFORMATION_SCHEMA.TABLES WHERE TABLE_SCHEMA=DATABASE() AND TABLE_NAME='ticket_attachments'")
    if cursor.fetchone()["cnt"]:
        cursor.execute("DELETE a FROM ticket_attachments a JOIN tickets t ON t.id=a.ticket_id WHERE t.user_id=%s", (user_id,))
    cursor.execute("SELECT COUNT(*) AS cnt FROM INFORMATION_SCHEMA.TABLES WHERE TABLE_SCHEMA=DATABASE() AND TABLE_NAME='comments'")
    if cursor.fetchone()["cnt"]:
        cursor.execute("DELETE c FROM comments c JOIN tickets t ON t.id=c.ticket_id WHERE t.user_id=%s", (user_id,))
    cursor.execute("DELETE FROM tickets WHERE user_id=%s", (user_id,))
    cursor.execute("DELETE FROM users WHERE id=%s", (user_id,))
    connection.commit(); cursor.close(); connection.close()
    return user.get("email")


def platform_setting(key, value=None):
    connection = get_connection()
    cursor = connection.cursor()
    if value is None:
        cursor.execute("SELECT setting_value FROM platform_settings WHERE setting_key=%s", (key,))
        row = cursor.fetchone()
        result = row[0] if row else None
    else:
        cursor.execute("""INSERT INTO platform_settings(setting_key,setting_value) VALUES(%s,%s)
                          ON DUPLICATE KEY UPDATE setting_value=VALUES(setting_value)""", (key, value))
        connection.commit()
        result = value
    cursor.close(); connection.close()
    return result


def get_setting_json(key, default=None):
    import json
    raw = platform_setting(key)
    if not raw:
        return default if default is not None else {}
    try:
        return json.loads(raw)
    except Exception:
        return default if default is not None else {}


def save_setting_json(key, data):
    import json
    return platform_setting(key, json.dumps(data))


def log_saas_event(actor_id, actor_name, actor_email, action, category="admin",
                   target_type=None, target_id=None, details=None, ip_address=None):
    connection = get_connection(); cursor = connection.cursor()
    try:
        cursor.execute("""INSERT INTO saas_audit_logs
                          (actor_id, actor_name, actor_email, action, category, target_type, target_id, details, ip_address)
                          VALUES (%s,%s,%s,%s,%s,%s,%s,%s,%s)""",
                       (actor_id, actor_name, actor_email, action, category,
                        target_type, str(target_id) if target_id is not None else None,
                        details, ip_address))
        connection.commit()
    finally:
        cursor.close(); connection.close()



def list_roles(company_id=None, include_global=True):
    connection = get_connection(); cursor = connection.cursor(dictionary=True)
    query = """SELECT r.*, c.name AS company_name
               FROM saas_roles r LEFT JOIN companies c ON c.id=r.company_id WHERE 1=1"""
    params = []
    if company_id is not None:
        if include_global:
            query += " AND (r.company_id=%s OR r.company_id IS NULL)"
        else:
            query += " AND r.company_id=%s"
        params.append(company_id)
    query += " ORDER BY r.is_system DESC, r.company_id IS NOT NULL, r.name ASC"
    cursor.execute(query, tuple(params))
    rows = cursor.fetchall()
    cursor.close(); connection.close()
    return rows


def get_role(role_key):
    connection = get_connection(); cursor = connection.cursor(dictionary=True)
    cursor.execute("""SELECT r.*, c.name AS company_name
                      FROM saas_roles r LEFT JOIN companies c ON c.id=r.company_id
                      WHERE r.role_key=%s LIMIT 1""", (role_key,))
    row = cursor.fetchone()
    cursor.close(); connection.close()
    return row


def get_role_permissions(role_key):
    connection = get_connection(); cursor = connection.cursor(dictionary=True)
    cursor.execute("SELECT * FROM saas_role_permissions WHERE role_key=%s", (role_key,))
    rows = cursor.fetchall()
    cursor.close(); connection.close()
    return {
        r["module_key"]: {
            "view": bool(r["can_view"]),
            "create": bool(r["can_create"]),
            "edit": bool(r["can_edit"]),
            "delete": bool(r["can_delete"]),
            "approve": bool(r["can_approve"]),
            "export": bool(r["can_export"]),
            "manage": bool(r["can_manage"]),
        }
        for r in rows
    }


def save_role(role_key, name, description, company_id, base_role, is_active=1, created_by=None, create_only=False):
    if base_role not in ("super_admin", "company_admin", "technician", "user"):
        raise ValueError("Invalid base portal role.")
    clean_key = re.sub(r"[^a-z0-9_]+", "_", (role_key or "").lower()).strip("_")[:64]
    if not clean_key:
        raise ValueError("Valid role key is required.")
    connection = get_connection(); cursor = connection.cursor(dictionary=True)
    cursor.execute("SELECT role_key, is_system FROM saas_roles WHERE role_key=%s", (clean_key,))
    existing = cursor.fetchone()
    if existing and create_only:
        cursor.close(); connection.close()
        raise ValueError(f"Role key '{clean_key}' already exists.")
    if existing:
        if existing["is_system"] and clean_key == "super_admin" and not is_active:
            cursor.close(); connection.close()
            raise ValueError("SaaS Super Admin role cannot be deactivated.")
        cursor.execute("""UPDATE saas_roles
                          SET name=%s, description=%s, is_active=%s
                          WHERE role_key=%s""",
                       (name, description, int(bool(is_active)), clean_key))
    else:
        cursor.execute("""INSERT INTO saas_roles
                          (role_key, name, description, company_id, base_role, is_system, is_active, created_by)
                          VALUES (%s,%s,%s,%s,%s,0,%s,%s)""",
                       (clean_key, name, description, company_id or None, base_role, int(bool(is_active)), created_by))
    connection.commit(); cursor.close(); connection.close()
    return clean_key


def save_role_permissions(role_key, matrix_dict):
    role = get_role(role_key)
    if not role:
        raise ValueError("Role not found.")
    connection = get_connection(); cursor = connection.cursor()
    for mod_key, acts in matrix_dict.items():
        # Safeguard: Super Admin always retains access & management on platform/roles/system modules
        v = 1 if (role_key == "super_admin" or acts.get("view")) else 0
        c = 1 if (role_key == "super_admin" or acts.get("create")) else 0
        e = 1 if (role_key == "super_admin" or acts.get("edit")) else 0
        d = 1 if (role_key == "super_admin" or acts.get("delete")) else 0
        a = 1 if (role_key == "super_admin" or acts.get("approve")) else 0
        x = 1 if (role_key == "super_admin" or acts.get("export")) else 0
        m = 1 if (role_key == "super_admin" or acts.get("manage")) else 0
        cursor.execute("""INSERT INTO saas_role_permissions
                          (role_key, module_key, can_view, can_create, can_edit, can_delete, can_approve, can_export, can_manage)
                          VALUES (%s,%s,%s,%s,%s,%s,%s,%s,%s)
                          ON DUPLICATE KEY UPDATE
                            can_view=VALUES(can_view), can_create=VALUES(can_create),
                            can_edit=VALUES(can_edit), can_delete=VALUES(can_delete),
                            can_approve=VALUES(can_approve), can_export=VALUES(can_export),
                            can_manage=VALUES(can_manage)""",
                       (role_key, mod_key, v, c, e, d, a, x, m))
    connection.commit(); cursor.close(); connection.close()


def duplicate_role(source_key, new_name, company_id=None, created_by=None):
    src = get_role(source_key)
    if not src:
        raise ValueError("Source role not found.")
    base_role = "company_admin" if src["base_role"] == "super_admin" and company_id else src["base_role"]
    if base_role == "super_admin":
        base_role = "company_admin"
    slug = re.sub(r"[^a-z0-9]+", "_", new_name.lower()).strip("_")[:48] or "custom_role"
    new_key = f"org_{company_id}_{slug}" if company_id else slug
    new_key = save_role(
        new_key, new_name, src.get("description") or f"Duplicated from {src['name']}",
        company_id if company_id is not None else src.get("company_id"),
        base_role, is_active=1, created_by=created_by, create_only=True,
    )
    perms = get_role_permissions(source_key)
    save_role_permissions(new_key, perms)
    return new_key


def delete_role(role_key, acting_company_id=None):
    role = get_role(role_key)
    if not role:
        raise ValueError("Role not found.")
    if role.get("is_system") or role_key in ("super_admin", "company_admin", "technician", "user"):
        raise ValueError("Protected system roles cannot be deleted.")
    if acting_company_id is not None and role.get("company_id") != acting_company_id:
        raise ValueError("You can only delete roles belonging to your own organization.")
    connection = get_connection(); cursor = connection.cursor()
    # Reassign any users holding this deleted custom role back to its safe base role
    cursor.execute("UPDATE users SET custom_role_key=NULL WHERE custom_role_key=%s", (role_key,))
    cursor.execute("DELETE FROM saas_role_permissions WHERE role_key=%s", (role_key,))
    cursor.execute("DELETE FROM saas_roles WHERE role_key=%s", (role_key,))
    connection.commit(); cursor.close(); connection.close()


def assign_user_role(user_id, target_role_key, acting_company_id=None, allow_super_admin=False):
    role = get_role(target_role_key)
    if not role or not role.get("is_active"):
        raise ValueError("Selected role is invalid or inactive.")
    if target_role_key == "super_admin" and not allow_super_admin:
        raise ValueError("Super Admin role assignment is restricted.")
    connection = get_connection(); cursor = connection.cursor(dictionary=True)
    cursor.execute("SELECT id, role, company_id FROM users WHERE id=%s", (user_id,))
    usr = cursor.fetchone()
    if not usr:
        cursor.close(); connection.close()
        raise ValueError("User not found.")
    if (usr.get("role") or "").lower() == "super_admin":
        cursor.close(); connection.close()
        raise ValueError("Platform Super Admin account cannot be reassigned here.")
    if acting_company_id is not None and usr.get("company_id") != acting_company_id:
        cursor.close(); connection.close()
        raise ValueError("You can only manage users within your own organization.")
    if role.get("company_id") is not None and usr.get("company_id") != role.get("company_id"):
        cursor.close(); connection.close()
        raise ValueError("Organization-specific roles can only be assigned to users in the same organization.")

    new_base = role["base_role"]
    if new_base == "super_admin" and not allow_super_admin:
        cursor.close(); connection.close()
        raise ValueError("Cannot elevate account to Super Admin.")
    custom_key = None if target_role_key in ("super_admin", "company_admin", "technician", "user") else target_role_key
    cursor.execute("UPDATE users SET role=%s, custom_role_key=%s WHERE id=%s", (new_base, custom_key, user_id))
    connection.commit(); cursor.close(); connection.close()
    return usr, role


def list_audit_logs(category=None, limit=250):
    connection = get_connection(); cursor = connection.cursor(dictionary=True)
    query = "SELECT * FROM saas_audit_logs"
    params = []
    if category:
        query += " WHERE category=%s"
        params.append(category)
    query += " ORDER BY created_at DESC, id DESC LIMIT %s"
    params.append(int(limit))
    cursor.execute(query, tuple(params))
    rows = cursor.fetchall()
    cursor.close(); connection.close()
    return rows


def list_impersonatable_users(company_id, search=""):
    """List active tenant users that a platform admin may safely impersonate."""
    connection = get_connection(); cursor = connection.cursor(dictionary=True)
    query = """SELECT u.id,u.name,u.email,u.role,u.team,u.custom_role_key,u.company_id,
                     c.name AS company_name
              FROM users u JOIN companies c ON c.id=u.company_id
              WHERE u.company_id=%s AND LOWER(COALESCE(u.status,'active')) IN ('active','enabled')
                AND LOWER(u.role) IN ('admin','company_admin','technician','user')"""
    params = [company_id]
    if search:
        like = f"%{search[:100]}%"
        query += " AND (u.name LIKE %s OR u.email LIKE %s OR u.role LIKE %s)"
        params.extend([like, like, like])
    query += " ORDER BY u.name LIMIT 100"
    cursor.execute(query, tuple(params)); rows = cursor.fetchall()
    cursor.close(); connection.close()
    for row in rows:
        if row.get("role") == "admin":
            row["role"] = "company_admin"
        row["effective_role_key"] = row.get("custom_role_key") or row.get("role")
    return rows


def get_impersonation_target(company_id, user_id):
    connection = get_connection(); cursor = connection.cursor(dictionary=True)
    cursor.execute("""SELECT u.id,u.name,u.email,u.role,u.team,u.custom_role_key,u.company_id,
                            LOWER(COALESCE(u.status,'active')) AS status,c.name AS company_name,
                            c.status AS company_status,
                            CASE WHEN s.ends_on IS NOT NULL AND s.ends_on<CURDATE() THEN 'expired' ELSE s.status END AS subscription_status
                     FROM users u JOIN companies c ON c.id=u.company_id
                     LEFT JOIN subscriptions s ON s.id=(SELECT MAX(s2.id) FROM subscriptions s2 WHERE s2.company_id=c.id)
                     WHERE u.id=%s AND u.company_id=%s LIMIT 1""", (user_id, company_id))
    row = cursor.fetchone(); cursor.close(); connection.close()
    return row


def create_impersonation_session(super_admin_id, super_admin_name, super_admin_email,
                                 target, reason, ip_address, timeout_minutes):
    connection = get_connection(); cursor = connection.cursor()
    try:
        cursor.execute("""INSERT INTO saas_impersonation_sessions
            (super_admin_id,super_admin_name,super_admin_email,target_user_id,target_user_name,
             target_user_email,target_role,company_id,company_name,reason,ip_address,expires_at)
            VALUES(%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,DATE_ADD(NOW(), INTERVAL %s MINUTE))""",
            (super_admin_id, super_admin_name, super_admin_email, target["id"], target["name"],
             target["email"], "company_admin" if target["role"] == "admin" else target["role"],
             target["company_id"], target["company_name"], reason, ip_address, timeout_minutes))
        session_id = cursor.lastrowid
        connection.commit()
        cursor.execute("SELECT expires_at FROM saas_impersonation_sessions WHERE id=%s", (session_id,))
        row = cursor.fetchone()
        return session_id, row[0]
    finally:
        cursor.close(); connection.close()


def finish_impersonation_session(session_id, end_reason):
    connection = get_connection(); cursor = connection.cursor()
    try:
        cursor.execute("""UPDATE saas_impersonation_sessions
                         SET ended_at=CASE WHEN %s='expired' THEN LEAST(NOW(),expires_at) ELSE NOW() END,
                             end_reason=%s WHERE id=%s AND ended_at IS NULL""",
                       (end_reason, end_reason, session_id))
        connection.commit()
        return cursor.rowcount > 0
    finally:
        cursor.close(); connection.close()


def get_impersonation_session_status(session_id):
    connection = get_connection(); cursor = connection.cursor(dictionary=True)
    try:
        cursor.execute("""SELECT s.id,s.super_admin_id,s.target_user_id,s.company_id,s.expires_at,
                                s.ended_at,s.end_reason,(s.expires_at <= NOW()) AS is_expired,
                                LOWER(COALESCE(u.status,'active')) AS target_status,u.role AS target_role,
                                u.custom_role_key,c.status AS company_status,
                                CASE WHEN sub.ends_on IS NOT NULL AND sub.ends_on<CURDATE() THEN 'expired' ELSE sub.status END AS subscription_status
                         FROM saas_impersonation_sessions s
                         LEFT JOIN users u ON u.id=s.target_user_id
                         LEFT JOIN companies c ON c.id=s.company_id
                         LEFT JOIN subscriptions sub ON sub.id=(SELECT MAX(s2.id) FROM subscriptions s2 WHERE s2.company_id=s.company_id)
                         WHERE s.id=%s""", (session_id,))
        return cursor.fetchone()
    finally:
        cursor.close(); connection.close()


def audit_impersonation_action(session_id, super_admin_id, target_user_id, company_id,
                               method, path, endpoint, status, ip_address):
    connection = get_connection(); cursor = connection.cursor()
    try:
        cursor.execute("""INSERT INTO saas_impersonation_audit
                         (impersonation_id,super_admin_id,target_user_id,company_id,method,path,endpoint,response_status,ip_address)
                         VALUES(%s,%s,%s,%s,%s,%s,%s,%s,%s)""",
                       (session_id, super_admin_id, target_user_id, company_id,
                        method[:10], path[:255], (endpoint or "")[:150], status, ip_address))
        connection.commit()
    finally:
        cursor.close(); connection.close()


def list_impersonation_history(search="", company_id=None, role=None, limit=300):
    connection = get_connection(); cursor = connection.cursor(dictionary=True)
    cursor.execute("""UPDATE saas_impersonation_sessions SET ended_at=expires_at,end_reason='expired'
                     WHERE ended_at IS NULL AND expires_at<=NOW()""")
    connection.commit()
    query = """SELECT *, TIMESTAMPDIFF(SECOND,started_at,COALESCE(ended_at,NOW())) AS duration_seconds
              FROM saas_impersonation_sessions WHERE 1=1"""
    params = []
    if search:
        like = f"%{search[:100]}%"
        query += " AND (target_user_name LIKE %s OR target_user_email LIKE %s OR company_name LIKE %s OR reason LIKE %s OR super_admin_name LIKE %s)"
        params.extend([like, like, like, like, like])
    if company_id:
        query += " AND company_id=%s"; params.append(company_id)
    if role:
        query += " AND target_role=%s"; params.append(role)
    query += " ORDER BY started_at DESC,id DESC LIMIT %s"; params.append(int(limit))
    cursor.execute(query, tuple(params)); rows = cursor.fetchall()
    cursor.close(); connection.close()
    return rows


def record_login_activity(user_id, user_name, user_email, user_role, company_id, ip_address, user_status="active"):
    connection = get_connection(); cursor = connection.cursor()
    try:
        if user_id:
            cursor.execute("UPDATE saas_login_activity SET is_session_active=0, logout_at=COALESCE(logout_at, NOW()) WHERE user_id=%s AND is_session_active=1", (user_id,))
        cursor.execute("""INSERT INTO saas_login_activity
                          (user_id, user_name, user_email, user_role, company_id, ip_address, user_status, is_session_active)
                          VALUES (%s,%s,%s,%s,%s,%s,%s,1)""",
                       (user_id, user_name, user_email, user_role, company_id, ip_address, (user_status or "active").lower()))
        lid = cursor.lastrowid
        connection.commit()
        return lid
    finally:
        cursor.close(); connection.close()


def mark_logout_activity(login_activity_id=None, user_id=None):
    if not login_activity_id and not user_id:
        return
    connection = get_connection(); cursor = connection.cursor()
    try:
        if login_activity_id:
            cursor.execute("UPDATE saas_login_activity SET is_session_active=0, logout_at=NOW() WHERE id=%s", (login_activity_id,))
        elif user_id:
            cursor.execute("UPDATE saas_login_activity SET is_session_active=0, logout_at=NOW() WHERE user_id=%s AND is_session_active=1", (user_id,))
        connection.commit()
    finally:
        cursor.close(); connection.close()



def list_roles(company_id=None, include_global=True):
    connection = get_connection(); cursor = connection.cursor(dictionary=True)
    query = """SELECT r.*, c.name AS company_name
               FROM saas_roles r LEFT JOIN companies c ON c.id=r.company_id WHERE 1=1"""
    params = []
    if company_id is not None:
        if include_global:
            query += " AND (r.company_id=%s OR r.company_id IS NULL)"
        else:
            query += " AND r.company_id=%s"
        params.append(company_id)
    query += " ORDER BY r.is_system DESC, r.company_id IS NOT NULL, r.name ASC"
    cursor.execute(query, tuple(params))
    rows = cursor.fetchall()
    cursor.close(); connection.close()
    return rows


def get_role(role_key):
    connection = get_connection(); cursor = connection.cursor(dictionary=True)
    cursor.execute("""SELECT r.*, c.name AS company_name
                      FROM saas_roles r LEFT JOIN companies c ON c.id=r.company_id
                      WHERE r.role_key=%s LIMIT 1""", (role_key,))
    row = cursor.fetchone()
    cursor.close(); connection.close()
    return row


def get_role_permissions(role_key):
    connection = get_connection(); cursor = connection.cursor(dictionary=True)
    cursor.execute("SELECT * FROM saas_role_permissions WHERE role_key=%s", (role_key,))
    rows = cursor.fetchall()
    cursor.close(); connection.close()
    return {
        r["module_key"]: {
            "view": bool(r["can_view"]),
            "create": bool(r["can_create"]),
            "edit": bool(r["can_edit"]),
            "delete": bool(r["can_delete"]),
            "approve": bool(r["can_approve"]),
            "export": bool(r["can_export"]),
            "manage": bool(r["can_manage"]),
        }
        for r in rows
    }


def save_role(role_key, name, description, company_id, base_role, is_active=1, created_by=None, create_only=False):
    if base_role not in ("super_admin", "company_admin", "technician", "user"):
        raise ValueError("Invalid base portal role.")
    clean_key = re.sub(r"[^a-z0-9_]+", "_", (role_key or "").lower()).strip("_")[:64]
    if not clean_key:
        raise ValueError("Valid role key is required.")
    connection = get_connection(); cursor = connection.cursor(dictionary=True)
    cursor.execute("SELECT role_key, is_system FROM saas_roles WHERE role_key=%s", (clean_key,))
    existing = cursor.fetchone()
    if existing and create_only:
        cursor.close(); connection.close()
        raise ValueError(f"Role key '{clean_key}' already exists.")
    if existing:
        if existing["is_system"] and clean_key == "super_admin" and not is_active:
            cursor.close(); connection.close()
            raise ValueError("SaaS Super Admin role cannot be deactivated.")
        cursor.execute("""UPDATE saas_roles
                          SET name=%s, description=%s, is_active=%s
                          WHERE role_key=%s""",
                       (name, description, int(bool(is_active)), clean_key))
    else:
        cursor.execute("""INSERT INTO saas_roles
                          (role_key, name, description, company_id, base_role, is_system, is_active, created_by)
                          VALUES (%s,%s,%s,%s,%s,0,%s,%s)""",
                       (clean_key, name, description, company_id or None, base_role, int(bool(is_active)), created_by))
    connection.commit(); cursor.close(); connection.close()
    return clean_key


def save_role_permissions(role_key, matrix_dict):
    role = get_role(role_key)
    if not role:
        raise ValueError("Role not found.")
    connection = get_connection(); cursor = connection.cursor()
    for mod_key, acts in matrix_dict.items():
        # Safeguard: Super Admin always retains access & management on platform/roles/system modules
        v = 1 if (role_key == "super_admin" or acts.get("view")) else 0
        c = 1 if (role_key == "super_admin" or acts.get("create")) else 0
        e = 1 if (role_key == "super_admin" or acts.get("edit")) else 0
        d = 1 if (role_key == "super_admin" or acts.get("delete")) else 0
        a = 1 if (role_key == "super_admin" or acts.get("approve")) else 0
        x = 1 if (role_key == "super_admin" or acts.get("export")) else 0
        m = 1 if (role_key == "super_admin" or acts.get("manage")) else 0
        cursor.execute("""INSERT INTO saas_role_permissions
                          (role_key, module_key, can_view, can_create, can_edit, can_delete, can_approve, can_export, can_manage)
                          VALUES (%s,%s,%s,%s,%s,%s,%s,%s,%s)
                          ON DUPLICATE KEY UPDATE
                            can_view=VALUES(can_view), can_create=VALUES(can_create),
                            can_edit=VALUES(can_edit), can_delete=VALUES(can_delete),
                            can_approve=VALUES(can_approve), can_export=VALUES(can_export),
                            can_manage=VALUES(can_manage)""",
                       (role_key, mod_key, v, c, e, d, a, x, m))
    connection.commit(); cursor.close(); connection.close()


def duplicate_role(source_key, new_name, company_id=None, created_by=None):
    src = get_role(source_key)
    if not src:
        raise ValueError("Source role not found.")
    base_role = "company_admin" if src["base_role"] == "super_admin" and company_id else src["base_role"]
    if base_role == "super_admin":
        base_role = "company_admin"
    slug = re.sub(r"[^a-z0-9]+", "_", new_name.lower()).strip("_")[:48] or "custom_role"
    new_key = f"org_{company_id}_{slug}" if company_id else slug
    new_key = save_role(
        new_key, new_name, src.get("description") or f"Duplicated from {src['name']}",
        company_id if company_id is not None else src.get("company_id"),
        base_role, is_active=1, created_by=created_by, create_only=True,
    )
    perms = get_role_permissions(source_key)
    save_role_permissions(new_key, perms)
    return new_key


def delete_role(role_key, acting_company_id=None):
    role = get_role(role_key)
    if not role:
        raise ValueError("Role not found.")
    if role.get("is_system") or role_key in ("super_admin", "company_admin", "technician", "user"):
        raise ValueError("Protected system roles cannot be deleted.")
    if acting_company_id is not None and role.get("company_id") != acting_company_id:
        raise ValueError("You can only delete roles belonging to your own organization.")
    connection = get_connection(); cursor = connection.cursor()
    # Reassign any users holding this deleted custom role back to its safe base role
    cursor.execute("UPDATE users SET custom_role_key=NULL WHERE custom_role_key=%s", (role_key,))
    cursor.execute("DELETE FROM saas_role_permissions WHERE role_key=%s", (role_key,))
    cursor.execute("DELETE FROM saas_roles WHERE role_key=%s", (role_key,))
    connection.commit(); cursor.close(); connection.close()


def assign_user_role(user_id, target_role_key, acting_company_id=None, allow_super_admin=False):
    role = get_role(target_role_key)
    if not role or not role.get("is_active"):
        raise ValueError("Selected role is invalid or inactive.")
    if target_role_key == "super_admin" and not allow_super_admin:
        raise ValueError("Super Admin role assignment is restricted.")
    connection = get_connection(); cursor = connection.cursor(dictionary=True)
    cursor.execute("SELECT id, role, company_id FROM users WHERE id=%s", (user_id,))
    usr = cursor.fetchone()
    if not usr:
        cursor.close(); connection.close()
        raise ValueError("User not found.")
    if (usr.get("role") or "").lower() == "super_admin":
        cursor.close(); connection.close()
        raise ValueError("Platform Super Admin account cannot be reassigned here.")
    if acting_company_id is not None and usr.get("company_id") != acting_company_id:
        cursor.close(); connection.close()
        raise ValueError("You can only manage users within your own organization.")
    if role.get("company_id") is not None and usr.get("company_id") != role.get("company_id"):
        cursor.close(); connection.close()
        raise ValueError("Organization-specific roles can only be assigned to users in the same organization.")

    new_base = role["base_role"]
    if new_base == "super_admin" and not allow_super_admin:
        cursor.close(); connection.close()
        raise ValueError("Cannot elevate account to Super Admin.")
    custom_key = None if target_role_key in ("super_admin", "company_admin", "technician", "user") else target_role_key
    cursor.execute("UPDATE users SET role=%s, custom_role_key=%s WHERE id=%s", (new_base, custom_key, user_id))
    connection.commit(); cursor.close(); connection.close()
    return usr, role


def list_login_activity(limit=150):
    connection = get_connection(); cursor = connection.cursor(dictionary=True)
    try:
        cursor.execute("""SELECT l.id, l.user_id, l.user_name, l.user_email, l.user_role,
                                 l.ip_address, l.is_session_active, l.login_at, l.logout_at,
                                 c.name AS company_name,
                                 LOWER(COALESCE(u.status, l.user_status, 'active')) AS account_status
                          FROM saas_login_activity l
                          LEFT JOIN users u ON u.id=l.user_id
                          LEFT JOIN companies c ON c.id=l.company_id
                          ORDER BY l.login_at DESC, l.id DESC
                          LIMIT %s""", (int(limit),))
        rows = cursor.fetchall()
        for r in rows:
            acct = (r.get("account_status") or "active").lower()
            if acct in ("blocked", "suspended", "inactive"):
                r["active_status"] = acct.capitalize()
            elif r.get("is_session_active"):
                r["active_status"] = "Active"
            else:
                r["active_status"] = "Signed Out"
        return rows
    finally:
        cursor.close(); connection.close()


def list_global_activity(limit=150):
    """Aggregate real platform events across login activity, audit logs, companies, tickets, and billing."""
    connection = get_connection(); cursor = connection.cursor(dictionary=True)
    events = []
    try:
        cursor.execute("""SELECT l.id, l.user_name, l.user_email, l.user_role, l.ip_address,
                                 l.is_session_active, l.login_at, c.name AS org,
                                 LOWER(COALESCE(u.status, l.user_status, 'active')) AS account_status
                          FROM saas_login_activity l
                          LEFT JOIN users u ON u.id=l.user_id
                          LEFT JOIN companies c ON c.id=l.company_id
                          ORDER BY l.login_at DESC, l.id DESC LIMIT 80""")
        for l in cursor.fetchall():
            acct = (l.get("account_status") or "active").lower()
            if acct in ("blocked", "suspended", "inactive"):
                act_state = acct.capitalize()
            elif l.get("is_session_active"):
                act_state = "Active"
            else:
                act_state = "Signed Out"
            events.append({
                "source": "login",
                "title": "User Login",
                "actor": l["user_name"],
                "ip_address": l["ip_address"] or "-",
                "active_status": act_state,
                "detail": f"{l['user_email'] or ''} ({(l['user_role'] or 'user').replace('_', ' ').title()}) · {l['org'] or 'Platform'}",
                "created_at": l["login_at"],
            })

        cursor.execute("SELECT id, actor_name, action, category, target_type, target_id, details, ip_address, created_at FROM saas_audit_logs ORDER BY created_at DESC LIMIT 60")
        for r in cursor.fetchall():
            events.append({
                "source": r["category"] or "audit",
                "title": r["action"],
                "actor": r["actor_name"] or "System",
                "ip_address": r.get("ip_address") or "-",
                "active_status": "-",
                "detail": r["details"] or f"{r['target_type'] or ''} #{r['target_id'] or ''}".strip(),
                "created_at": r["created_at"],
            })

        cursor.execute("""SELECT t.ticket_number, t.title, t.status, t.created_at, u.name AS actor, c.name AS org
                          FROM tickets t LEFT JOIN users u ON u.id=t.user_id
                          LEFT JOIN companies c ON c.id=t.company_id
                          ORDER BY t.created_at DESC LIMIT 40""")
        for t in cursor.fetchall():
            events.append({
                "source": "ticket",
                "title": f"Ticket {t['ticket_number'] or ''} ({t['status']})",
                "actor": t["actor"] or "User",
                "ip_address": "-",
                "active_status": "-",
                "detail": f"{t['title']} · {t['org'] or 'Workspace'}",
                "created_at": t["created_at"],
            })

        cursor.execute("""SELECT b.id, b.amount, b.currency, b.status, b.description, b.created_at, c.name AS org
                          FROM billing_records b JOIN companies c ON c.id=b.company_id
                          ORDER BY b.created_at DESC LIMIT 30""")
        for b in cursor.fetchall():
            events.append({
                "source": "billing",
                "title": f"Invoice #{b['id']} · {b['status'].upper()}",
                "actor": b["org"],
                "ip_address": "-",
                "active_status": "-",
                "detail": f"₹{float(b['amount']):.2f} (INR) — {b['description'] or 'Subscription invoice'}",
                "created_at": b["created_at"],
            })

        cursor.execute("SELECT name, status, created_at FROM companies ORDER BY created_at DESC LIMIT 20")
        for c in cursor.fetchall():
            events.append({
                "source": "organization",
                "title": f"Organization: {c['name']}",
                "actor": "Platform",
                "ip_address": "-",
                "active_status": (c.get("status") or "active").capitalize(),
                "detail": f"Workspace status: {c['status']}",
                "created_at": c["created_at"],
            })
    finally:
        cursor.close(); connection.close()

    events.sort(key=lambda x: str(x.get("created_at") or ""), reverse=True)
    return events[:limit]


_UNSET = object()


def update_company(company_id, name, domain, status, email=_UNSET, contact_number=_UNSET, org_type=_UNSET):
    if status not in ("active", "suspended", "pending", "rejected"):
        raise ValueError("Invalid organization status.")
    connection = get_connection(); cursor = connection.cursor()
    slug = re.sub(r"[^a-z0-9]+", "-", name.lower()).strip("-") or "organization"
    cursor.execute("SELECT COUNT(*) FROM companies WHERE (slug=%s OR name=%s) AND id<>%s", (slug, name, company_id))
    if cursor.fetchone()[0]:
        cursor.close(); connection.close()
        raise ValueError("Another organization already uses this name.")
    fields = ["name=%s", "slug=%s", "domain=%s", "status=%s"]
    values = [name, slug, domain or None, status]
    if email is not _UNSET:
        fields.append("email=%s")
        values.append(email or None)
    if contact_number is not _UNSET:
        fields.append("contact_number=%s")
        values.append(contact_number or None)
    if org_type is not _UNSET:
        fields.append("org_type=%s")
        values.append(org_type or None)
    values.append(company_id)
    cursor.execute(f"UPDATE companies SET {', '.join(fields)} WHERE id=%s", tuple(values))
    connection.commit(); cursor.close(); connection.close()


def delete_company(company_id):
    connection = get_connection(); cursor = connection.cursor()
    cursor.execute("SELECT slug FROM companies WHERE id=%s", (company_id,))
    row = cursor.fetchone()
    if not row:
        cursor.close(); connection.close()
        raise ValueError("Organization not found.")
    if row[0] == "default-workspace":
        cursor.close(); connection.close()
        raise ValueError("Default Workspace cannot be deleted.")
    cursor.execute("SELECT COUNT(*) FROM users WHERE company_id=%s", (company_id,))
    if cursor.fetchone()[0] > 0:
        cursor.close(); connection.close()
        raise ValueError("Cannot delete an organization that still has users. Suspend it instead.")
    cursor.execute("DELETE FROM billing_records WHERE company_id=%s", (company_id,))
    cursor.execute("DELETE FROM subscriptions WHERE company_id=%s", (company_id,))
    cursor.execute("DELETE FROM ticket_categories WHERE company_id=%s", (company_id,))
    cursor.execute("DELETE FROM departments WHERE company_id=%s", (company_id,))
    cursor.execute("DELETE FROM organization_invitations WHERE company_id=%s", (company_id,))
    cursor.execute("DELETE FROM companies WHERE id=%s", (company_id,))
    connection.commit(); cursor.close(); connection.close()


def create_platform_user(name, email, password_hash, role, company_id=None, team=None):
    if role not in ("user", "technician", "company_admin", "super_admin"):
        raise ValueError("Invalid role selected.")
    connection = get_connection(); cursor = connection.cursor()
    cursor.execute("SELECT id FROM users WHERE LOWER(email)=%s", (email.lower(),))
    if cursor.fetchone():
        cursor.close(); connection.close()
        raise ValueError("Email already exists.")
    cursor.execute("""INSERT INTO users(name, email, password, role, team, company_id, status)
                      VALUES(%s,%s,%s,%s,%s,%s,'active')""",
                   (name, email, password_hash, role, team or None, company_id))
    uid = cursor.lastrowid
    connection.commit(); cursor.close(); connection.close()
    return uid


def update_platform_user(user_id, name, email, role, company_id=None, team=None):
    if role not in ("user", "technician", "company_admin", "super_admin"):
        raise ValueError("Invalid role.")
    connection = get_connection(); cursor = connection.cursor()
    cursor.execute("SELECT role FROM users WHERE id=%s", (user_id,))
    existing = cursor.fetchone()
    if not existing:
        cursor.close(); connection.close()
        raise ValueError("User not found.")
    if existing[0] == "super_admin" and role != "super_admin":
        cursor.close(); connection.close()
        raise ValueError("Platform owner role cannot be downgraded here.")
    cursor.execute("""UPDATE users SET name=%s, email=%s, role=%s, company_id=%s, team=%s
                      WHERE id=%s""", (name, email, role, company_id, team or None, user_id))
    connection.commit(); cursor.close(); connection.close()


def delete_plan(plan_id):
    connection = get_connection(); cursor = connection.cursor()
    cursor.execute("SELECT code FROM plans WHERE id=%s", (plan_id,))
    row = cursor.fetchone()
    if not row:
        cursor.close(); connection.close()
        raise ValueError("Plan not found.")
    if row[0] == "legacy":
        cursor.close(); connection.close()
        raise ValueError("Legacy compatibility plan cannot be deleted.")
    cursor.execute("SELECT COUNT(*) FROM subscriptions WHERE plan_id=%s", (plan_id,))
    if cursor.fetchone()[0] > 0:
        cursor.close(); connection.close()
        raise ValueError("Cannot delete a plan currently assigned to subscriptions.")
    cursor.execute("DELETE FROM plans WHERE id=%s", (plan_id,))
    connection.commit(); cursor.close(); connection.close()


def list_subscriptions():
    connection = get_connection(); cursor = connection.cursor(dictionary=True)
    cursor.execute("""SELECT s.*, c.name AS company_name, c.slug AS company_slug,
                             c.domain AS company_domain, c.status AS company_status,
                             p.name AS plan_name, p.code AS plan_code, p.price AS plan_price,
                             p.yearly_price, p.is_custom_pricing, p.custom_pricing_label,
                             p.billing_interval, p.seat_limit, p.employee_limit,
                             p.technician_limit, p.ticket_limit, p.attachment_limit_mb,
                             p.ai_chatbot_limit, p.trial_days, p.trial_eligible, p.display_order,
                             (SELECT COUNT(*) FROM users u WHERE u.company_id=c.id) AS used_seats,
                             (SELECT COUNT(*) FROM users u WHERE u.company_id=c.id AND u.role='user') AS used_employees,
                             (SELECT COUNT(*) FROM users u WHERE u.company_id=c.id AND u.role='technician') AS used_technicians,
                             (SELECT COUNT(*) FROM tickets t WHERE t.company_id=c.id) AS used_tickets,
                             (SELECT COALESCE(SUM(f.usage_count),0) FROM saas_org_features f WHERE f.company_id=c.id AND f.feature_key IN ('ai_triage','chatbot')) AS used_ai_calls,
                             (SELECT b.status FROM billing_records b WHERE b.company_id=c.id ORDER BY b.issued_on DESC, b.id DESC LIMIT 1) AS latest_payment_status,
                             (SELECT b.amount FROM billing_records b WHERE b.company_id=c.id ORDER BY b.issued_on DESC, b.id DESC LIMIT 1) AS latest_payment_amount,
                             (SELECT b.issued_on FROM billing_records b WHERE b.company_id=c.id ORDER BY b.issued_on DESC, b.id DESC LIMIT 1) AS latest_payment_date,
                             (SELECT COALESCE(SUM(CASE WHEN b.status='paid' THEN b.amount ELSE 0 END), 0) FROM billing_records b WHERE b.company_id=c.id) AS paid_revenue_inr,
                             (SELECT COALESCE(SUM(CASE WHEN b.status IN ('pending','overdue','failed') THEN b.amount ELSE 0 END), 0) FROM billing_records b WHERE b.company_id=c.id) AS outstanding_inr
                      FROM subscriptions s
                      JOIN companies c ON c.id=s.company_id
                      JOIN plans p ON p.id=s.plan_id
                      ORDER BY s.id DESC""")
    rows = cursor.fetchall()
    cursor.close(); connection.close()
    return rows


def get_subscription_by_company(company_id):
    rows = [r for r in list_subscriptions() if int(r.get("company_id") or 0) == int(company_id)]
    return rows[0] if rows else None


def list_company_billing_records(company_id):
    connection = get_connection(); cursor = connection.cursor(dictionary=True)
    cursor.execute("""SELECT b.*, c.name AS company_name
                      FROM billing_records b
                      JOIN companies c ON c.id=b.company_id
                      WHERE b.company_id=%s
                      ORDER BY b.issued_on DESC, b.id DESC""", (company_id,))
    rows = cursor.fetchall()
    cursor.close(); connection.close()
    return rows


def list_discounts(active_only=False):
    connection = get_connection(); cursor = connection.cursor(dictionary=True)
    cursor.execute("SELECT * FROM saas_discounts" + (" WHERE is_active=1" if active_only else "") + " ORDER BY id DESC")
    rows = cursor.fetchall()
    cursor.close(); connection.close()
    return rows


def save_discount(data, discount_id=None):
    connection = get_connection(); cursor = connection.cursor()
    values = (
        data["code"].strip().upper(),
        data["name"].strip(),
        data["discount_type"],
        data["discount_value"],
        data.get("applicable_plan_codes") or "",
        data.get("valid_from") or None,
        data.get("valid_until") or None,
        data.get("max_redemptions") or None,
        1 if data.get("is_active", True) else 0,
    )
    if discount_id:
        cursor.execute("""UPDATE saas_discounts
                          SET code=%s,name=%s,discount_type=%s,discount_value=%s,
                              applicable_plan_codes=%s,valid_from=%s,valid_until=%s,
                              max_redemptions=%s,is_active=%s
                          WHERE id=%s""", values + (discount_id,))
        saved_id = discount_id
    else:
        cursor.execute("""INSERT INTO saas_discounts
                          (code,name,discount_type,discount_value,applicable_plan_codes,
                           valid_from,valid_until,max_redemptions,is_active)
                          VALUES(%s,%s,%s,%s,%s,%s,%s,%s,%s)""", values)
        saved_id = cursor.lastrowid
    connection.commit(); cursor.close(); connection.close()
    return saved_id


def increment_discount_redemption(code):
    connection = get_connection(); cursor = connection.cursor()
    cursor.execute("UPDATE saas_discounts SET redemption_count = redemption_count + 1 WHERE code=%s", (code.upper(),))
    connection.commit(); cursor.close(); connection.close()


def delete_discount(discount_id):
    connection = get_connection(); cursor = connection.cursor()
    cursor.execute("DELETE FROM saas_discounts WHERE id=%s", (discount_id,))
    connection.commit(); cursor.close(); connection.close()


def record_plan_history(plan_id, plan_name, plan_code, change_type, changed_by, previous_snapshot=None, new_snapshot=None, summary=None):
    import json
    connection = get_connection(); cursor = connection.cursor()
    cursor.execute("""INSERT INTO saas_plan_history
                      (plan_id, plan_name, plan_code, change_type, changed_by, previous_snapshot, new_snapshot, summary)
                      VALUES(%s,%s,%s,%s,%s,%s,%s,%s)""",
                   (plan_id, plan_name, plan_code, change_type, changed_by,
                    json.dumps(previous_snapshot, default=str) if previous_snapshot is not None else None,
                    json.dumps(new_snapshot, default=str) if new_snapshot is not None else None,
                    summary))
    connection.commit(); cursor.close(); connection.close()


def list_plan_history(limit=100):
    connection = get_connection(); cursor = connection.cursor(dictionary=True)
    cursor.execute("SELECT * FROM saas_plan_history ORDER BY created_at DESC, id DESC LIMIT %s", (int(limit),))
    rows = cursor.fetchall()
    cursor.close(); connection.close()
    return rows


def record_subscription_history(
    company_id,
    company_name,
    event_type,
    changed_by,
    subscription_id=None,
    plan_id=None,
    plan_name=None,
    previous_status=None,
    new_status=None,
    previous_plan_name=None,
    new_plan_name=None,
    billing_cycle=None,
    amount_inr=None,
    reason=None,
    effective_date=None,
    details=None,
):
    connection = get_connection(); cursor = connection.cursor()
    cursor.execute("""INSERT INTO saas_subscription_history
                      (company_id, company_name, subscription_id, plan_id, plan_name, event_type,
                       previous_status, new_status, previous_plan_name, new_plan_name,
                       billing_cycle, amount_inr, reason, effective_date, details, changed_by)
                      VALUES(%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s)""",
                   (company_id, company_name, subscription_id, plan_id, plan_name, event_type,
                    previous_status, new_status, previous_plan_name, new_plan_name,
                    billing_cycle, amount_inr, reason, effective_date, details, changed_by))
    connection.commit(); cursor.close(); connection.close()


def list_subscription_history(company_id=None, limit=150):
    connection = get_connection(); cursor = connection.cursor(dictionary=True)
    if company_id is not None:
        cursor.execute("""SELECT * FROM saas_subscription_history
                          WHERE company_id=%s
                          ORDER BY created_at DESC, id DESC LIMIT %s""", (company_id, int(limit)))
    else:
        cursor.execute("""SELECT * FROM saas_subscription_history
                          ORDER BY created_at DESC, id DESC LIMIT %s""", (int(limit),))
    rows = cursor.fetchall()
    cursor.close(); connection.close()
    return rows


def renew_subscription(company_id, days=30):
    from datetime import timedelta
    connection = get_connection(); cursor = connection.cursor(dictionary=True)
    cursor.execute("SELECT * FROM subscriptions WHERE company_id=%s ORDER BY id DESC LIMIT 1", (company_id,))
    sub = cursor.fetchone()
    if not sub:
        cursor.close(); connection.close()
        raise ValueError("No subscription found for this organization.")
    base_date = sub["ends_on"] if (sub["ends_on"] and sub["ends_on"] >= date.today()) else date.today()
    new_end = base_date + timedelta(days=int(days))
    cursor.execute("""UPDATE subscriptions
                      SET status='active', ends_on=%s, renewed_at=CURRENT_DATE,
                          cancellation_reason=NULL, canceled_effective_on=NULL
                      WHERE id=%s""", (new_end, sub["id"]))
    connection.commit(); cursor.close(); connection.close()
    return new_end


def get_billing_record(record_id):
    connection = get_connection(); cursor = connection.cursor(dictionary=True)
    cursor.execute("""SELECT b.*, c.name AS company_name, c.domain AS company_domain,
                             c.billing_address, c.billing_state, c.billing_gstin, c.billing_email,
                             (SELECT MAX(u.email) FROM users u WHERE u.company_id=c.id AND u.role IN ('company_admin','admin') AND u.status='active') AS admin_email
                      FROM billing_records b JOIN companies c ON c.id=b.company_id
                      WHERE b.id=%s""", (record_id,))
    row = cursor.fetchone()
    cursor.close(); connection.close()
    return row


def update_billing_status(record_id, status):
    allowed = ("draft", "issued", "pending", "paid", "partially_paid", "overdue", "canceled", "void", "failed", "refunded")
    if status not in allowed:
        raise ValueError("Invalid payment status.")
    connection = get_connection(); cursor = connection.cursor()
    if status == "paid":
        cursor.execute("UPDATE billing_records SET status=%s, paid_at=COALESCE(paid_at, NOW()) WHERE id=%s", (status, record_id))
    else:
        cursor.execute("UPDATE billing_records SET status=%s WHERE id=%s", (status, record_id))
    connection.commit(); cursor.close(); connection.close()


def update_draft_billing_record(record_id, fields):
    connection = get_connection(); cursor = connection.cursor()
    sets = []
    params = []
    allowed_cols = (
        "plan_id", "plan_name", "billing_cycle", "billing_period_start", "billing_period_end",
        "plan_price_inr", "discount_inr", "additional_charges_inr", "subtotal_inr",
        "gst_rate", "cgst_inr", "sgst_inr", "igst_inr", "gst_amount_inr", "amount",
        "description", "due_on", "billing_address_snapshot", "company_gstin_snapshot",
        "company_state_snapshot", "billing_email_snapshot", "notes", "status",
    )
    for col in allowed_cols:
        if col in fields:
            sets.append(f"`{col}`=%s")
            params.append(fields[col])
    if not sets:
        cursor.close(); connection.close()
        return
    params.append(record_id)
    cursor.execute(f"UPDATE billing_records SET {', '.join(sets)} WHERE id=%s AND status='draft'", tuple(params))
    connection.commit(); cursor.close(); connection.close()


def update_invoice_lifecycle(
    record_id,
    status=None,
    amount_paid_inr=None,
    credit_applied_inr=None,
    cancellation_reason=None,
    emailed_to=None,
):
    connection = get_connection(); cursor = connection.cursor()
    sets = []
    params = []
    if status is not None:
        sets.append("status=%s")
        params.append(status)
        if status == "paid":
            sets.append("paid_at=COALESCE(paid_at, NOW())")
    if amount_paid_inr is not None:
        sets.append("amount_paid_inr=%s")
        params.append(amount_paid_inr)
    if credit_applied_inr is not None:
        sets.append("credit_applied_inr=%s")
        params.append(credit_applied_inr)
    if cancellation_reason is not None:
        sets.append("cancellation_reason=%s")
        params.append(cancellation_reason)
    if emailed_to is not None:
        sets.append("emailed_to=%s")
        sets.append("emailed_at=NOW()")
        params.append(emailed_to)
    if not sets:
        cursor.close(); connection.close()
        return
    params.append(record_id)
    cursor.execute(f"UPDATE billing_records SET {', '.join(sets)} WHERE id=%s", tuple(params))
    connection.commit(); cursor.close(); connection.close()


def create_credit_note(data):
    connection = get_connection(); cursor = connection.cursor()
    cursor.execute("""INSERT INTO saas_credit_notes
                      (credit_note_number, billing_record_id, company_id, refund_request_id,
                       note_type, subtotal_inr, gst_amount_inr, amount_inr, reason, status, created_by)
                      VALUES(%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s)""",
                   (
                       data["credit_note_number"],
                       data["billing_record_id"],
                       data["company_id"],
                       data.get("refund_request_id"),
                       data.get("note_type", "credit_note"),
                       data.get("subtotal_inr", 0),
                       data.get("gst_amount_inr", 0),
                       data["amount_inr"],
                       data["reason"],
                       data.get("status", "issued"),
                       data.get("created_by"),
                   ))
    cn_id = cursor.lastrowid
    connection.commit(); cursor.close(); connection.close()
    return cn_id


def list_credit_notes(billing_record_id=None, limit=200):
    connection = get_connection(); cursor = connection.cursor(dictionary=True)
    if billing_record_id is not None:
        cursor.execute("""SELECT cn.*, c.name AS company_name, b.invoice_number
                          FROM saas_credit_notes cn
                          JOIN companies c ON c.id=cn.company_id
                          JOIN billing_records b ON b.id=cn.billing_record_id
                          WHERE cn.billing_record_id=%s
                          ORDER BY cn.created_at DESC, cn.id DESC""", (billing_record_id,))
    else:
        cursor.execute("""SELECT cn.*, c.name AS company_name, b.invoice_number
                          FROM saas_credit_notes cn
                          JOIN companies c ON c.id=cn.company_id
                          JOIN billing_records b ON b.id=cn.billing_record_id
                          ORDER BY cn.created_at DESC, cn.id DESC LIMIT %s""", (int(limit),))
    rows = cursor.fetchall()
    cursor.close(); connection.close()
    return rows


def record_invoice_activity(billing_record_id, company_id, action, details, actor_name="Super Admin"):
    connection = get_connection(); cursor = connection.cursor()
    cursor.execute("""INSERT INTO saas_invoice_activity (billing_record_id, company_id, action, details, actor_name)
                      VALUES(%s,%s,%s,%s,%s)""", (billing_record_id, company_id, action, details, actor_name))
    connection.commit(); cursor.close(); connection.close()


def list_invoice_activity(billing_record_id=None, limit=150):
    connection = get_connection(); cursor = connection.cursor(dictionary=True)
    if billing_record_id is not None:
        cursor.execute("""SELECT * FROM saas_invoice_activity
                          WHERE billing_record_id=%s ORDER BY created_at DESC, id DESC LIMIT %s""",
                       (billing_record_id, int(limit)))
    else:
        cursor.execute("""SELECT * FROM saas_invoice_activity
                          ORDER BY created_at DESC, id DESC LIMIT %s""", (int(limit),))
    rows = cursor.fetchall()
    cursor.close(); connection.close()
    return rows


def mark_billing_reconciled(record_id, reconciled=True):
    connection = get_connection(); cursor = connection.cursor()
    if reconciled:
        cursor.execute("UPDATE billing_records SET reconciled=1, reconciled_at=NOW() WHERE id=%s", (record_id,))
    else:
        cursor.execute("UPDATE billing_records SET reconciled=0, reconciled_at=NULL WHERE id=%s", (record_id,))
    connection.commit(); cursor.close(); connection.close()


def list_payment_transactions(limit=300):
    connection = get_connection(); cursor = connection.cursor(dictionary=True)
    cursor.execute("""SELECT t.*, c.name AS company_name, c.domain AS company_domain,
                             b.description AS invoice_description, b.status AS invoice_status,
                             b.amount AS invoice_amount, b.due_on AS invoice_due_on,
                             s.status AS subscription_status, s.billing_cycle AS subscription_cycle,
                             s.ends_on AS subscription_ends_on
                      FROM saas_payment_transactions t
                      JOIN companies c ON c.id=t.company_id
                      LEFT JOIN billing_records b ON b.id=t.billing_record_id
                      LEFT JOIN subscriptions s ON s.id=t.subscription_id
                      ORDER BY t.created_at DESC, t.id DESC LIMIT %s""", (int(limit),))
    rows = cursor.fetchall()
    cursor.close(); connection.close()
    return rows


def get_payment_transaction(txn_id):
    connection = get_connection(); cursor = connection.cursor(dictionary=True)
    cursor.execute("""SELECT t.*, c.name AS company_name, c.domain AS company_domain,
                             b.description AS invoice_description, b.status AS invoice_status,
                             b.amount AS invoice_amount, b.due_on AS invoice_due_on, b.issued_on AS invoice_issued_on,
                             s.status AS subscription_status, s.billing_cycle AS subscription_cycle,
                             s.ends_on AS subscription_ends_on
                      FROM saas_payment_transactions t
                      JOIN companies c ON c.id=t.company_id
                      LEFT JOIN billing_records b ON b.id=t.billing_record_id
                      LEFT JOIN subscriptions s ON s.id=t.subscription_id
                      WHERE t.id=%s""", (txn_id,))
    row = cursor.fetchone()
    cursor.close(); connection.close()
    return row


def find_payment_transaction_by_gateway_or_idempotency(gateway_payment_id=None, idempotency_key=None, billing_record_id=None):
    connection = get_connection(); cursor = connection.cursor(dictionary=True)
    if gateway_payment_id:
        cursor.execute("SELECT * FROM saas_payment_transactions WHERE gateway_payment_id=%s LIMIT 1", (gateway_payment_id,))
        hit = cursor.fetchone()
        if hit:
            cursor.close(); connection.close()
            return hit
    if idempotency_key:
        cursor.execute("SELECT * FROM saas_payment_transactions WHERE idempotency_key=%s LIMIT 1", (idempotency_key,))
        hit = cursor.fetchone()
        if hit:
            cursor.close(); connection.close()
            return hit
    if billing_record_id is not None:
        cursor.execute("SELECT * FROM saas_payment_transactions WHERE billing_record_id=%s AND status IN ('successful','refunded') LIMIT 1", (billing_record_id,))
        hit = cursor.fetchone()
        if hit:
            cursor.close(); connection.close()
            return hit
    cursor.close(); connection.close()
    return None


def create_payment_transaction(data):
    connection = get_connection(); cursor = connection.cursor()
    paid_sql = "NOW()" if data.get("status") == "successful" else "NULL"
    rec_sql = "NOW()" if data.get("reconciliation_status") == "matched" else "NULL"
    cursor.execute(f"""INSERT INTO saas_payment_transactions
                      (transaction_ref, gateway_provider, gateway_order_id, gateway_payment_id,
                       gateway_signature_verified, verification_source, company_id, subscription_id,
                       billing_record_id, plan_id, plan_name, payment_method, payment_method_hint,
                       subtotal_inr, gst_rate, gst_amount_inr, amount_inr, currency, status,
                       failure_reason, retry_count, reconciliation_status, reconciled_by, reconciled_at,
                       paid_at, is_recurring, notes, idempotency_key, created_by)
                      VALUES(%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,'INR',%s,%s,%s,%s,%s,{rec_sql},{paid_sql},%s,%s,%s,%s)""",
                   (
                       data["transaction_ref"],
                       data.get("gateway_provider", "offline_bank"),
                       data.get("gateway_order_id"),
                       data.get("gateway_payment_id"),
                       1 if data.get("gateway_signature_verified") else 0,
                       data.get("verification_source", "unverified"),
                       data["company_id"],
                       data.get("subscription_id"),
                       data.get("billing_record_id"),
                       data.get("plan_id"),
                       data.get("plan_name"),
                       data.get("payment_method", "bank_transfer"),
                       data.get("payment_method_hint"),
                       data.get("subtotal_inr", 0),
                       data.get("gst_rate", 18),
                       data.get("gst_amount_inr", 0),
                       data["amount_inr"],
                       data.get("status", "pending"),
                       data.get("failure_reason"),
                       int(data.get("retry_count") or 0),
                       data.get("reconciliation_status", "unmatched"),
                       data.get("reconciled_by"),
                       1 if data.get("is_recurring") else 0,
                       data.get("notes"),
                       data.get("idempotency_key"),
                       data.get("created_by"),
                   ))
    txn_id = cursor.lastrowid
    connection.commit(); cursor.close(); connection.close()
    return txn_id


def update_payment_transaction_lifecycle(
    txn_id,
    status=None,
    gateway_payment_id=None,
    gateway_order_id=None,
    gateway_signature_verified=None,
    verification_source=None,
    failure_reason=None,
    retry_count=None,
    reconciliation_status=None,
    reconciled_by=None,
):
    connection = get_connection(); cursor = connection.cursor()
    sets = []
    params = []
    if status is not None:
        sets.append("status=%s")
        params.append(status)
        if status == "successful":
            sets.append("paid_at=COALESCE(paid_at, NOW())")
    if gateway_payment_id is not None:
        sets.append("gateway_payment_id=%s")
        params.append(gateway_payment_id)
    if gateway_order_id is not None:
        sets.append("gateway_order_id=%s")
        params.append(gateway_order_id)
    if gateway_signature_verified is not None:
        sets.append("gateway_signature_verified=%s")
        params.append(1 if gateway_signature_verified else 0)
    if verification_source is not None:
        sets.append("verification_source=%s")
        params.append(verification_source)
    if failure_reason is not None:
        sets.append("failure_reason=%s")
        params.append(failure_reason)
    if retry_count is not None:
        sets.append("retry_count=%s")
        params.append(int(retry_count))
    if reconciliation_status is not None:
        sets.append("reconciliation_status=%s")
        params.append(reconciliation_status)
        if reconciliation_status == "matched":
            sets.append("reconciled_at=NOW()")
    if reconciled_by is not None:
        sets.append("reconciled_by=%s")
        params.append(reconciled_by)
    if not sets:
        cursor.close(); connection.close()
        return
    params.append(txn_id)
    cursor.execute(f"UPDATE saas_payment_transactions SET {', '.join(sets)} WHERE id=%s", tuple(params))
    connection.commit(); cursor.close(); connection.close()


def list_refund_requests(limit=200):
    connection = get_connection(); cursor = connection.cursor(dictionary=True)
    cursor.execute("""SELECT r.*, c.name AS company_name,
                             t.transaction_ref, t.payment_method, t.gateway_provider, t.amount_inr AS txn_amount_inr
                      FROM saas_refund_requests r
                      JOIN companies c ON c.id=r.company_id
                      JOIN saas_payment_transactions t ON t.id=r.transaction_id
                      ORDER BY r.created_at DESC, r.id DESC LIMIT %s""", (int(limit),))
    rows = cursor.fetchall()
    cursor.close(); connection.close()
    return rows


def get_refund_request(refund_id):
    connection = get_connection(); cursor = connection.cursor(dictionary=True)
    cursor.execute("""SELECT r.*, c.name AS company_name,
                             t.transaction_ref, t.payment_method, t.gateway_provider,
                             t.gateway_payment_id, t.amount_inr AS txn_amount_inr, t.status AS txn_status
                      FROM saas_refund_requests r
                      JOIN companies c ON c.id=r.company_id
                      JOIN saas_payment_transactions t ON t.id=r.transaction_id
                      WHERE r.id=%s""", (refund_id,))
    row = cursor.fetchone()
    cursor.close(); connection.close()
    return row


def get_transaction_refund_total(txn_id):
    connection = get_connection(); cursor = connection.cursor()
    cursor.execute("""SELECT COALESCE(SUM(amount_inr), 0) FROM saas_refund_requests
                      WHERE transaction_id=%s AND status IN ('pending','approved','processed')""", (txn_id,))
    total = float(cursor.fetchone()[0] or 0)
    cursor.close(); connection.close()
    return total


def create_refund_request(data):
    connection = get_connection(); cursor = connection.cursor()
    cursor.execute("""INSERT INTO saas_refund_requests
                      (refund_ref, transaction_id, billing_record_id, company_id, amount_inr, reason, status, requested_by)
                      VALUES(%s,%s,%s,%s,%s,%s,%s,%s)""",
                   (
                       data["refund_ref"],
                       data["transaction_id"],
                       data.get("billing_record_id"),
                       data["company_id"],
                       data["amount_inr"],
                       data["reason"],
                       data.get("status", "pending"),
                       data.get("requested_by"),
                   ))
    rid = cursor.lastrowid
    connection.commit(); cursor.close(); connection.close()
    return rid


def update_refund_request(refund_id, status, reviewed_by, review_note=None, gateway_refund_id=None):
    connection = get_connection(); cursor = connection.cursor()
    cursor.execute("""UPDATE saas_refund_requests
                      SET status=%s, reviewed_by=%s, review_note=%s, gateway_refund_id=%s, reviewed_at=NOW()
                      WHERE id=%s""",
                   (status, reviewed_by, review_note, gateway_refund_id, refund_id))
    connection.commit(); cursor.close(); connection.close()


def delete_billing_record(record_id):
    connection = get_connection(); cursor = connection.cursor()
    cursor.execute("DELETE FROM billing_records WHERE id=%s", (record_id,))
    connection.commit(); cursor.close(); connection.close()


def list_platform_tickets():
    connection = get_connection(); cursor = connection.cursor(dictionary=True)
    cursor.execute("""SELECT t.*, u.name AS requester_name, u.email AS requester_email,
                             tech.name AS technician_name, tech.email AS technician_email,
                             c.name AS company_name
                      FROM tickets t
                      LEFT JOIN users u ON u.id=t.user_id
                      LEFT JOIN users tech ON tech.id=t.assigned_to
                      LEFT JOIN companies c ON c.id=t.company_id
                      ORDER BY t.created_at DESC""")
    rows = cursor.fetchall()
    cursor.close(); connection.close()
    return rows


def get_platform_ticket_detail(ticket_id):
    connection = get_connection(); cursor = connection.cursor(dictionary=True)
    cursor.execute("""SELECT t.*, u.name AS requester_name, u.email AS requester_email,
                             tech.name AS technician_name, tech.email AS technician_email, tech.team AS technician_team,
                             c.name AS company_name
                      FROM tickets t
                      LEFT JOIN users u ON u.id=t.user_id
                      LEFT JOIN users tech ON tech.id=t.assigned_to
                      LEFT JOIN companies c ON c.id=t.company_id
                      WHERE t.id=%s""", (ticket_id,))
    ticket = cursor.fetchone()
    comments = []
    if ticket:
        cursor.execute("SELECT * FROM comments WHERE ticket_id=%s ORDER BY created_at DESC", (ticket_id,))
        comments = cursor.fetchall()
    cursor.close(); connection.close()
    return ticket, comments


def update_platform_ticket(ticket_id, status, priority, assigned_to):
    connection = get_connection(); cursor = connection.cursor()
    cursor.execute("""UPDATE tickets SET status=%s, priority=%s, assigned_to=%s, updated_at=NOW()
                      WHERE id=%s""", (status, priority, assigned_to, ticket_id))
    connection.commit(); cursor.close(); connection.close()


def add_platform_ticket_comment(ticket_id, user_name, message, note_type="public"):
    connection = get_connection(); cursor = connection.cursor()
    cursor.execute("INSERT INTO comments(ticket_id, user, message, type) VALUES(%s,%s,%s,%s)",
                   (ticket_id, user_name, message, note_type))
    connection.commit(); cursor.close(); connection.close()


def list_announcements(published_only=False):
    connection = get_connection(); cursor = connection.cursor(dictionary=True)
    query = "SELECT * FROM saas_announcements"
    if published_only:
        query += " WHERE is_published=1"
    query += " ORDER BY created_at DESC, id DESC"
    cursor.execute(query)
    rows = cursor.fetchall()
    cursor.close(); connection.close()
    return rows


def get_announcement(ann_id):
    connection = get_connection(); cursor = connection.cursor(dictionary=True)
    cursor.execute("SELECT * FROM saas_announcements WHERE id=%s", (ann_id,))
    row = cursor.fetchone()
    cursor.close(); connection.close()
    return row


def save_announcement(
    title,
    message,
    audience="all",
    severity="info",
    is_published=1,
    created_by=None,
    ann_id=None,
    category="General Notices",
    priority="Medium",
    audience_type="all",
    target_org_ids=None,
    target_roles=None,
    target_user_ids=None,
    publish_at=None,
    expires_at=None,
    is_html=0,
):
    connection = get_connection(); cursor = connection.cursor()
    pub_flag = 1 if int(bool(is_published)) else 0
    published_at_val = datetime.now() if pub_flag else None
    if ann_id:
        cursor.execute("""UPDATE saas_announcements
                          SET title=%s, message=%s, category=%s, priority=%s,
                              audience=%s, audience_type=%s, target_org_ids=%s,
                              target_roles=%s, target_user_ids=%s, severity=%s,
                              is_published=%s, is_html=%s, publish_at=%s, expires_at=%s,
                              published_at=COALESCE(published_at, %s)
                          WHERE id=%s""",
                       (title, message, category, priority, audience, audience_type,
                        target_org_ids, target_roles, target_user_ids, severity,
                        pub_flag, int(bool(is_html)), publish_at, expires_at,
                        published_at_val, ann_id))
        saved_id = ann_id
    else:
        cursor.execute("""INSERT INTO saas_announcements
                          (title, message, category, priority, audience, audience_type,
                           target_org_ids, target_roles, target_user_ids, severity,
                           is_published, is_html, publish_at, expires_at, published_at, created_by)
                          VALUES(%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s)""",
                       (title, message, category, priority, audience, audience_type,
                        target_org_ids, target_roles, target_user_ids, severity,
                        pub_flag, int(bool(is_html)), publish_at, expires_at,
                        published_at_val, created_by))
        saved_id = cursor.lastrowid
    connection.commit(); cursor.close(); connection.close()
    return saved_id


def set_announcement_published(ann_id, is_published):
    connection = get_connection(); cursor = connection.cursor()
    pub_flag = 1 if is_published else 0
    if pub_flag:
        cursor.execute(
            "UPDATE saas_announcements SET is_published=1, published_at=COALESCE(published_at, NOW()) WHERE id=%s",
            (ann_id,),
        )
    else:
        cursor.execute("UPDATE saas_announcements SET is_published=0 WHERE id=%s", (ann_id,))
    connection.commit(); cursor.close(); connection.close()


def mark_announcement_read(ann_id, user_id, company_id=None):
    connection = get_connection(); cursor = connection.cursor()
    cursor.execute("""INSERT IGNORE INTO saas_announcement_reads(announcement_id, user_id, company_id)
                      VALUES(%s, %s, %s)""", (ann_id, user_id, company_id))
    connection.commit(); cursor.close(); connection.close()


def get_announcement_read_rows(ann_id=None):
    connection = get_connection(); cursor = connection.cursor(dictionary=True)
    if ann_id is not None:
        cursor.execute("""SELECT r.*, u.name AS user_name, u.email AS user_email, u.role AS user_role,
                                 c.name AS company_name
                          FROM saas_announcement_reads r
                          JOIN users u ON u.id = r.user_id
                          LEFT JOIN companies c ON c.id = r.company_id
                          WHERE r.announcement_id=%s
                          ORDER BY r.read_at DESC""", (ann_id,))
    else:
        cursor.execute("SELECT announcement_id, user_id, company_id, read_at FROM saas_announcement_reads")
    rows = cursor.fetchall()
    cursor.close(); connection.close()
    return rows


def delete_announcement(ann_id):
    connection = get_connection(); cursor = connection.cursor()
    cursor.execute("DELETE FROM saas_announcements WHERE id=%s", (ann_id,))
    connection.commit(); cursor.close(); connection.close()


def list_notifications():
    connection = get_connection(); cursor = connection.cursor(dictionary=True)
    cursor.execute("""SELECT n.*, c.name AS company_name
                      FROM saas_notifications n
                      LEFT JOIN companies c ON c.id=n.company_id
                      ORDER BY n.created_at DESC, n.id DESC""")
    rows = cursor.fetchall()
    cursor.close(); connection.close()
    return rows


def create_notification(company_id, title, message, category, created_by):
    connection = get_connection(); cursor = connection.cursor()
    cursor.execute("""INSERT INTO saas_notifications(company_id, title, message, category, status, created_by)
                      VALUES(%s,%s,%s,%s,'sent',%s)""",
                   (company_id or None, title, message, category, created_by))
    connection.commit(); cursor.close(); connection.close()


def delete_notification(notif_id):
    connection = get_connection(); cursor = connection.cursor()
    cursor.execute("DELETE FROM saas_notifications WHERE id=%s", (notif_id,))
    connection.commit(); cursor.close(); connection.close()


def list_features():
    connection = get_connection(); cursor = connection.cursor(dictionary=True)
    cursor.execute("SELECT * FROM saas_features ORDER BY category, name")
    rows = cursor.fetchall()
    cursor.close(); connection.close()
    return rows


def get_feature(feature_key):
    connection = get_connection(); cursor = connection.cursor(dictionary=True)
    cursor.execute("SELECT * FROM saas_features WHERE feature_key=%s", (feature_key,))
    row = cursor.fetchone()
    cursor.close(); connection.close()
    return row


def save_feature(feature_key, name, category, description, is_enabled, maintenance_mode,
                 maintenance_message, allowed_plans, rollout_mode, rollout_orgs, create_if_missing=False):
    if rollout_mode not in ("all", "selected", "disabled"):
        raise ValueError("Invalid rollout mode.")
    connection = get_connection(); cursor = connection.cursor()
    cursor.execute("SELECT id FROM saas_features WHERE feature_key=%s", (feature_key,))
    exists = cursor.fetchone()
    if exists:
        cursor.execute("""UPDATE saas_features
                          SET name=%s, category=%s, description=%s, is_enabled=%s,
                              maintenance_mode=%s, maintenance_message=%s,
                              allowed_plans=%s, rollout_mode=%s, rollout_orgs=%s
                          WHERE feature_key=%s""",
                       (name, category, description, int(bool(is_enabled)),
                        int(bool(maintenance_mode)), maintenance_message or None,
                        allowed_plans or "", rollout_mode, rollout_orgs or "", feature_key))
    elif create_if_missing:
        cursor.execute("""INSERT INTO saas_features
                          (feature_key, name, category, description, is_enabled, maintenance_mode,
                           maintenance_message, allowed_plans, rollout_mode, rollout_orgs)
                          VALUES (%s,%s,%s,%s,%s,%s,%s,%s,%s,%s)""",
                       (feature_key, name, category, description, int(bool(is_enabled)),
                        int(bool(maintenance_mode)), maintenance_message or None,
                        allowed_plans or "", rollout_mode, rollout_orgs or ""))
    else:
        cursor.close(); connection.close()
        raise ValueError("Feature not found in catalogue.")
    connection.commit(); cursor.close(); connection.close()


def list_org_feature_rows(company_id=None, feature_key=None):
    connection = get_connection(); cursor = connection.cursor(dictionary=True)
    query = "SELECT * FROM saas_org_features WHERE 1=1"
    params = []
    if company_id is not None:
        query += " AND company_id=%s"
        params.append(company_id)
    if feature_key is not None:
        query += " AND feature_key=%s"
        params.append(feature_key)
    cursor.execute(query, tuple(params))
    rows = cursor.fetchall()
    cursor.close(); connection.close()
    return rows


def set_org_feature(company_id, feature_key, is_enabled):
    connection = get_connection(); cursor = connection.cursor()
    cursor.execute("""INSERT INTO saas_org_features (company_id, feature_key, is_enabled)
                      VALUES (%s,%s,%s)
                      ON DUPLICATE KEY UPDATE is_enabled=VALUES(is_enabled)""",
                   (company_id, feature_key, int(bool(is_enabled))))
    connection.commit(); cursor.close(); connection.close()


def increment_feature_usage(feature_key, company_id=None):
    connection = get_connection(); cursor = connection.cursor()
    try:
        cursor.execute("UPDATE saas_features SET usage_count=usage_count+1, last_used_at=NOW() WHERE feature_key=%s", (feature_key,))
        if company_id:
            cursor.execute("""INSERT INTO saas_org_features (company_id, feature_key, is_enabled, usage_count, last_used_at)
                              VALUES (%s,%s,1,1,NOW())
                              ON DUPLICATE KEY UPDATE usage_count=usage_count+1, last_used_at=NOW()""",
                           (company_id, feature_key))
        connection.commit()
    finally:
        cursor.close(); connection.close()


def list_roles(company_id=None, include_global=True):
    connection = get_connection(); cursor = connection.cursor(dictionary=True)
    query = """SELECT r.*, c.name AS company_name
               FROM saas_roles r LEFT JOIN companies c ON c.id=r.company_id WHERE 1=1"""
    params = []
    if company_id is not None:
        if include_global:
            query += " AND (r.company_id=%s OR r.company_id IS NULL)"
        else:
            query += " AND r.company_id=%s"
        params.append(company_id)
    query += " ORDER BY r.is_system DESC, r.company_id IS NOT NULL, r.name ASC"
    cursor.execute(query, tuple(params))
    rows = cursor.fetchall()
    cursor.close(); connection.close()
    return rows


def get_role(role_key):
    connection = get_connection(); cursor = connection.cursor(dictionary=True)
    cursor.execute("""SELECT r.*, c.name AS company_name
                      FROM saas_roles r LEFT JOIN companies c ON c.id=r.company_id
                      WHERE r.role_key=%s LIMIT 1""", (role_key,))
    row = cursor.fetchone()
    cursor.close(); connection.close()
    return row


def get_role_permissions(role_key):
    connection = get_connection(); cursor = connection.cursor(dictionary=True)
    cursor.execute("SELECT * FROM saas_role_permissions WHERE role_key=%s", (role_key,))
    rows = cursor.fetchall()
    cursor.close(); connection.close()
    return {
        r["module_key"]: {
            "view": bool(r["can_view"]),
            "create": bool(r["can_create"]),
            "edit": bool(r["can_edit"]),
            "delete": bool(r["can_delete"]),
            "approve": bool(r["can_approve"]),
            "export": bool(r["can_export"]),
            "manage": bool(r["can_manage"]),
        }
        for r in rows
    }


def save_role(role_key, name, description, company_id, base_role, is_active=1, created_by=None, create_only=False):
    if base_role not in ("super_admin", "company_admin", "technician", "user"):
        raise ValueError("Invalid base portal role.")
    clean_key = re.sub(r"[^a-z0-9_]+", "_", (role_key or "").lower()).strip("_")[:64]
    if not clean_key:
        raise ValueError("Valid role key is required.")
    connection = get_connection(); cursor = connection.cursor(dictionary=True)
    cursor.execute("SELECT role_key, is_system FROM saas_roles WHERE role_key=%s", (clean_key,))
    existing = cursor.fetchone()
    if existing and create_only:
        cursor.close(); connection.close()
        raise ValueError(f"Role key '{clean_key}' already exists.")
    if existing:
        if existing["is_system"] and clean_key == "super_admin" and not is_active:
            cursor.close(); connection.close()
            raise ValueError("SaaS Super Admin role cannot be deactivated.")
        cursor.execute("""UPDATE saas_roles
                          SET name=%s, description=%s, is_active=%s
                          WHERE role_key=%s""",
                       (name, description, int(bool(is_active)), clean_key))
    else:
        cursor.execute("""INSERT INTO saas_roles
                          (role_key, name, description, company_id, base_role, is_system, is_active, created_by)
                          VALUES (%s,%s,%s,%s,%s,0,%s,%s)""",
                       (clean_key, name, description, company_id or None, base_role, int(bool(is_active)), created_by))
    connection.commit(); cursor.close(); connection.close()
    return clean_key


def save_role_permissions(role_key, matrix_dict):
    role = get_role(role_key)
    if not role:
        raise ValueError("Role not found.")
    connection = get_connection(); cursor = connection.cursor()
    for mod_key, acts in matrix_dict.items():
        # Safeguard: Super Admin always retains access & management on platform/roles/system modules
        v = 1 if (role_key == "super_admin" or acts.get("view")) else 0
        c = 1 if (role_key == "super_admin" or acts.get("create")) else 0
        e = 1 if (role_key == "super_admin" or acts.get("edit")) else 0
        d = 1 if (role_key == "super_admin" or acts.get("delete")) else 0
        a = 1 if (role_key == "super_admin" or acts.get("approve")) else 0
        x = 1 if (role_key == "super_admin" or acts.get("export")) else 0
        m = 1 if (role_key == "super_admin" or acts.get("manage")) else 0
        cursor.execute("""INSERT INTO saas_role_permissions
                          (role_key, module_key, can_view, can_create, can_edit, can_delete, can_approve, can_export, can_manage)
                          VALUES (%s,%s,%s,%s,%s,%s,%s,%s,%s)
                          ON DUPLICATE KEY UPDATE
                            can_view=VALUES(can_view), can_create=VALUES(can_create),
                            can_edit=VALUES(can_edit), can_delete=VALUES(can_delete),
                            can_approve=VALUES(can_approve), can_export=VALUES(can_export),
                            can_manage=VALUES(can_manage)""",
                       (role_key, mod_key, v, c, e, d, a, x, m))
    connection.commit(); cursor.close(); connection.close()


def duplicate_role(source_key, new_name, company_id=None, created_by=None):
    src = get_role(source_key)
    if not src:
        raise ValueError("Source role not found.")
    base_role = "company_admin" if src["base_role"] == "super_admin" and company_id else src["base_role"]
    if base_role == "super_admin":
        base_role = "company_admin"
    slug = re.sub(r"[^a-z0-9]+", "_", new_name.lower()).strip("_")[:48] or "custom_role"
    new_key = f"org_{company_id}_{slug}" if company_id else slug
    new_key = save_role(
        new_key, new_name, src.get("description") or f"Duplicated from {src['name']}",
        company_id if company_id is not None else src.get("company_id"),
        base_role, is_active=1, created_by=created_by, create_only=True,
    )
    perms = get_role_permissions(source_key)
    save_role_permissions(new_key, perms)
    return new_key


def delete_role(role_key, acting_company_id=None):
    role = get_role(role_key)
    if not role:
        raise ValueError("Role not found.")
    if role.get("is_system") or role_key in ("super_admin", "company_admin", "technician", "user"):
        raise ValueError("Protected system roles cannot be deleted.")
    if acting_company_id is not None and role.get("company_id") != acting_company_id:
        raise ValueError("You can only delete roles belonging to your own organization.")
    connection = get_connection(); cursor = connection.cursor()
    # Reassign any users holding this deleted custom role back to its safe base role
    cursor.execute("UPDATE users SET custom_role_key=NULL WHERE custom_role_key=%s", (role_key,))
    cursor.execute("DELETE FROM saas_role_permissions WHERE role_key=%s", (role_key,))
    cursor.execute("DELETE FROM saas_roles WHERE role_key=%s", (role_key,))
    connection.commit(); cursor.close(); connection.close()


def assign_user_role(user_id, target_role_key, acting_company_id=None, allow_super_admin=False):
    role = get_role(target_role_key)
    if not role or not role.get("is_active"):
        raise ValueError("Selected role is invalid or inactive.")
    if target_role_key == "super_admin" and not allow_super_admin:
        raise ValueError("Super Admin role assignment is restricted.")
    connection = get_connection(); cursor = connection.cursor(dictionary=True)
    cursor.execute("SELECT id, role, company_id FROM users WHERE id=%s", (user_id,))
    usr = cursor.fetchone()
    if not usr:
        cursor.close(); connection.close()
        raise ValueError("User not found.")
    if (usr.get("role") or "").lower() == "super_admin":
        cursor.close(); connection.close()
        raise ValueError("Platform Super Admin account cannot be reassigned here.")
    if acting_company_id is not None and usr.get("company_id") != acting_company_id:
        cursor.close(); connection.close()
        raise ValueError("You can only manage users within your own organization.")
    if role.get("company_id") is not None and usr.get("company_id") != role.get("company_id"):
        cursor.close(); connection.close()
        raise ValueError("Organization-specific roles can only be assigned to users in the same organization.")

    new_base = role["base_role"]
    if new_base == "super_admin" and not allow_super_admin:
        cursor.close(); connection.close()
        raise ValueError("Cannot elevate account to Super Admin.")
    custom_key = None if target_role_key in ("super_admin", "company_admin", "technician", "user") else target_role_key
    cursor.execute("UPDATE users SET role=%s, custom_role_key=%s WHERE id=%s", (new_base, custom_key, user_id))
    connection.commit(); cursor.close(); connection.close()
    return usr, role


# ==================== DEPARTMENTS, INVITATIONS & USER APPROVALS ====================

def list_departments(company_id, include_inactive=False):
    connection = get_connection(); cursor = connection.cursor(dictionary=True)
    query = "SELECT * FROM departments WHERE company_id=%s"
    if not include_inactive:
        query += " AND is_active=1"
    query += " ORDER BY name"
    cursor.execute(query, (company_id,))
    rows = cursor.fetchall()
    cursor.close(); connection.close()
    return rows


def add_department(company_id, name, description=None):
    clean = (name or "").strip()
    if not clean:
        raise ValueError("Department name is required.")
    connection = get_connection(); cursor = connection.cursor()
    cursor.execute("SELECT id FROM departments WHERE company_id=%s AND LOWER(name)=LOWER(%s)", (company_id, clean))
    if cursor.fetchone():
        cursor.close(); connection.close()
        raise ValueError("Department already exists in this organization.")
    cursor.execute(
        "INSERT INTO departments(company_id, name, description) VALUES(%s, %s, %s)",
        (company_id, clean, (description or "").strip() or None),
    )
    dept_id = cursor.lastrowid
    connection.commit(); cursor.close(); connection.close()
    return dept_id


def deactivate_department(company_id, department_id):
    connection = get_connection(); cursor = connection.cursor()
    cursor.execute(
        "UPDATE departments SET is_active=0 WHERE company_id=%s AND id=%s",
        (company_id, department_id),
    )
    connection.commit(); cursor.close(); connection.close()


def create_invitation(company_id, email=None, role="user", team=None, department=None, invited_by=None, expires_days=7):
    import secrets
    from datetime import timedelta
    clean_role = (role or "user").strip().lower()
    if clean_role not in ("user", "technician", "company_admin"):
        raise ValueError("Invalid invitation role.")
    clean_email = (email or "").strip().lower() or None
    token = secrets.token_urlsafe(24)
    expires_at = datetime.now() + timedelta(days=max(1, int(expires_days or 7)))
    connection = get_connection(); cursor = connection.cursor()
    cursor.execute(
        """INSERT INTO organization_invitations
           (company_id, email, role, team, department, token, invited_by, status, expires_at)
           VALUES(%s, %s, %s, %s, %s, %s, %s, 'pending', %s)""",
        (company_id, clean_email, clean_role, (team or None), (department or None), token, invited_by, expires_at),
    )
    inv_id = cursor.lastrowid
    connection.commit(); cursor.close(); connection.close()
    return {"id": inv_id, "token": token, "company_id": company_id, "email": clean_email, "role": clean_role, "expires_at": expires_at}


def list_invitations(company_id):
    connection = get_connection(); cursor = connection.cursor(dictionary=True)
    cursor.execute(
        """SELECT i.*, u.name AS invited_by_name
           FROM organization_invitations i
           LEFT JOIN users u ON u.id = i.invited_by
           WHERE i.company_id=%s
           ORDER BY i.created_at DESC""",
        (company_id,),
    )
    rows = cursor.fetchall()
    cursor.close(); connection.close()
    return rows


def get_invitation_by_token(token):
    clean = (token or "").strip()
    if not clean:
        return None
    connection = get_connection(); cursor = connection.cursor(dictionary=True)
    cursor.execute(
        """SELECT i.*, c.name AS company_name, c.status AS company_status, c.domain AS company_domain,
                  c.org_type AS company_org_type
           FROM organization_invitations i
           JOIN companies c ON c.id = i.company_id
           WHERE i.token=%s LIMIT 1""",
        (clean,),
    )
    row = cursor.fetchone()
    cursor.close(); connection.close()
    return row


def mark_invitation_accepted(invite_id, user_id):
    connection = get_connection(); cursor = connection.cursor()
    cursor.execute(
        "UPDATE organization_invitations SET status='accepted', accepted_by=%s, accepted_at=NOW() WHERE id=%s",
        (user_id, invite_id),
    )
    connection.commit(); cursor.close(); connection.close()


def revoke_invitation(company_id, invite_id):
    connection = get_connection(); cursor = connection.cursor()
    cursor.execute(
        "UPDATE organization_invitations SET status='revoked' WHERE company_id=%s AND id=%s AND status='pending'",
        (company_id, invite_id),
    )
    changed = cursor.rowcount
    connection.commit(); cursor.close(); connection.close()
    return changed > 0


def update_company_user_status(company_id, user_id, status):
    clean_status = (status or "").strip().lower()
    if clean_status not in ("active", "suspended", "pending", "rejected"):
        raise ValueError("Invalid user status.")
    connection = get_connection(); cursor = connection.cursor(dictionary=True)
    cursor.execute("SELECT id, name, email, role, status, company_id FROM users WHERE id=%s", (user_id,))
    usr = cursor.fetchone()
    if not usr:
        cursor.close(); connection.close()
        raise ValueError("User not found.")
    if usr.get("company_id") != company_id or (usr.get("role") or "").lower() == "super_admin":
        cursor.close(); connection.close()
        raise ValueError("You can only manage users within your own organization.")
    cursor.execute("UPDATE users SET status=%s WHERE id=%s AND company_id=%s", (clean_status, user_id, company_id))
    connection.commit(); cursor.close(); connection.close()
    return usr

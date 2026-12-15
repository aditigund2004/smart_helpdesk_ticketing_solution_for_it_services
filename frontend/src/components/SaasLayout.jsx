import React, { useEffect, useRef, useState } from 'react';
import { Link, useLocation, useNavigate } from 'react-router-dom';
import {
  Activity,
  Banknote,
  BarChart3,
  Bell,
  BellRing,
  Building,
  Building2,
  CircleHelp,
  Cpu,
  CreditCard,
  DatabaseBackup,
  FileLock2,
  HeartPulse,
  Layers3,
  LayoutDashboard,
  Lock,
  LogOut,
  Mail,
  Megaphone,
  Menu,
  Moon,
  Package,
  PanelLeftClose,
  ReceiptText,
  Repeat2,
  Search,
  Settings2,
  ShieldCheck,
  SlidersHorizontal,
  Sparkles,
  Sun,
  Ticket,
  TrendingUp,
  UserCheck,
  UserRoundCog,
  UsersRound,
} from 'lucide-react';
import { useAuth } from '../context/AuthContext';

export default function SaasLayout({ breadcrumb = 'Control Plane', searchQuery, onSearchChange, children }) {
  const { user, theme, toggleTheme, logout } = useAuth();
  const location = useLocation();
  const navigate = useNavigate();

  const [collapsed, setCollapsed] = useState(false);
  const [mobileOpen, setMobileOpen] = useState(false);
  const searchRef = useRef(null);

  useEffect(() => {
    setMobileOpen(false);
  }, [location.pathname]);

  useEffect(() => {
    const onKeyDown = (e) => {
      if (e.key === '/' && document.activeElement?.tagName !== 'INPUT' && document.activeElement?.tagName !== 'TEXTAREA') {
        if (searchRef.current) {
          e.preventDefault();
          searchRef.current.focus();
        }
      }
    };
    document.addEventListener('keydown', onKeyDown);
    return () => document.removeEventListener('keydown', onKeyDown);
  }, []);

  const isPath = (p, prefix = false) =>
    prefix ? location.pathname.startsWith(p) : location.pathname === p;

  const handleLogout = async () => {
    await logout();
    navigate('/login', { replace: true });
  };

  return (
    <div className="saas-body">
      <div className="saas-shell">
        <aside className={`saas-sidebar ${collapsed ? 'collapsed' : ''} ${mobileOpen ? 'open' : ''}`} aria-label="Super Admin navigation">
          <div className="sidebar-brand-row">
            <Link className="saas-brand" to="/saas/dashboard">
              <span className="saas-brand-icon"><Layers3 size={17} /></span>
              <span className="brand-copy">
                <strong>SmartDesk AI</strong>
              </span>
            </Link>
            <button
              className="sidebar-collapse"
              type="button"
              onClick={() => setCollapsed((v) => !v)}
              aria-label="Collapse navigation"
              title="Collapse navigation"
            >
              <PanelLeftClose size={16} />
            </button>
          </div>

          <nav className="sidebar-nav">
            <span className="nav-section-label">Workspace</span>
            <Link className={`side-link ${isPath('/saas/dashboard') ? 'active' : ''}`} to="/saas/dashboard" title="Overview"><LayoutDashboard size={16} /><span>Overview</span></Link>
            <Link className={`side-link ${isPath('/saas/companies', true) ? 'active' : ''}`} to="/saas/companies" title="Organizations"><Building2 size={16} /><span>Organizations</span></Link>
            <Link className={`side-link ${isPath('/saas/users') ? 'active' : ''}`} to="/saas/users" title="Users & Teams"><UsersRound size={16} /><span>Users &amp; Teams</span></Link>
            <Link className={`side-link ${isPath('/saas/impersonation') ? 'active' : ''}`} to="/saas/impersonation" title="User Impersonation"><UserRoundCog size={16} /><span>User Impersonation</span></Link>
            <Link className={`side-link ${isPath('/saas/activity-logs') ? 'active' : ''}`} to="/saas/activity-logs" title="Global Activity Logs"><Activity size={16} /><span>Global Activity Logs</span></Link>

            <span className="nav-section-label nav-space">Platform Management</span>
            <Link className={`side-link ${isPath('/saas/platform-config') || isPath('/saas/features/', true) ? 'active' : ''}`} to="/saas/platform-config" title="Features & Config"><SlidersHorizontal size={16} /><span>Features &amp; Config</span></Link>
            <Link className={`side-link ${isPath('/saas/roles', true) ? 'active' : ''}`} to="/saas/roles" title="Roles & Permissions"><ShieldCheck size={16} /><span>Roles &amp; Permissions</span></Link>
            <Link className={`side-link ${isPath('/saas/announcements') ? 'active' : ''}`} to="/saas/announcements" title="Announcements"><Megaphone size={16} /><span>Announcements</span></Link>

            <span className="nav-section-label nav-space">Revenue &amp; Billing</span>
            <Link className={`side-link ${isPath('/saas/plans') ? 'active' : ''}`} to="/saas/plans" title="Plans & Pricing"><Package size={16} /><span>Plans &amp; Pricing</span></Link>
            <Link className={`side-link ${isPath('/saas/subscriptions') ? 'active' : ''}`} to="/saas/subscriptions" title="Subscriptions"><Repeat2 size={16} /><span>Subscriptions</span></Link>
            <Link className={`side-link ${isPath('/saas/billing') ? 'active' : ''}`} to="/saas/billing" title="Billing & Payments"><CreditCard size={16} /><span>Billing &amp; Payments</span></Link>
            <Link className={`side-link ${isPath('/saas/invoices', true) ? 'active' : ''}`} to="/saas/invoices" title="Invoices"><ReceiptText size={16} /><span>Invoices</span></Link>
            <Link className={`side-link ${isPath('/saas/revenue-reports') ? 'active' : ''}`} to="/saas/revenue-reports" title="Revenue Reports"><Banknote size={16} /><span>Revenue Reports</span></Link>

            <span className="nav-section-label nav-space">Support &amp; Operations</span>
            <Link className={`side-link ${isPath('/saas/tickets', true) ? 'active' : ''}`} to="/saas/tickets" title="Support Tickets"><Ticket size={16} /><span>Support Tickets</span></Link>
            <Link className={`side-link ${isPath('/saas/system-health') ? 'active' : ''}`} to="/saas/system-health" title="System Health"><HeartPulse size={16} /><span>System Health</span></Link>
            <Link className={`side-link ${isPath('/saas/ai-monitoring') ? 'active' : ''}`} to="/saas/ai-monitoring" title="AI/ML Monitoring"><Cpu size={16} /><span>AI/ML Monitoring</span></Link>
            <Link className={`side-link ${isPath('/saas/audit-logs') ? 'active' : ''}`} to="/saas/audit-logs" title="Audit Logs"><FileLock2 size={16} /><span>Audit Logs</span></Link>
            <Link className={`side-link ${isPath('/saas/notifications') ? 'active' : ''}`} to="/saas/notifications" title="Notifications"><BellRing size={16} /><span>Notifications</span></Link>

            <span className="nav-section-label nav-space">Analytics &amp; Reports</span>
            <Link className={`side-link ${isPath('/saas/analytics') ? 'active' : ''}`} to="/saas/analytics" title="Platform Analytics"><TrendingUp size={16} /><span>Platform Analytics</span></Link>
            <Link className={`side-link ${isPath('/saas/org-reports') ? 'active' : ''}`} to="/saas/org-reports" title="Organization Reports"><Building size={16} /><span>Organization Reports</span></Link>
            <Link className={`side-link ${isPath('/saas/user-reports') ? 'active' : ''}`} to="/saas/user-reports" title="User Reports"><UserCheck size={16} /><span>User Reports</span></Link>
            <Link className={`side-link ${isPath('/saas/ticket-reports') ? 'active' : ''}`} to="/saas/ticket-reports" title="Ticket Analytics"><BarChart3 size={16} /><span>Ticket Analytics</span></Link>
            <Link className={`side-link ${isPath('/saas/ai-reports') ? 'active' : ''}`} to="/saas/ai-reports" title="AI Performance"><Sparkles size={16} /><span>AI Performance</span></Link>

            <span className="nav-section-label nav-space">Administration</span>
            <Link className={`side-link ${isPath('/saas/settings') ? 'active' : ''}`} to="/saas/settings" title="General Settings"><Settings2 size={16} /><span>General Settings</span></Link>
            <Link className={`side-link ${isPath('/saas/email-settings') ? 'active' : ''}`} to="/saas/email-settings" title="Email Configuration"><Mail size={16} /><span>Email Configuration</span></Link>
            <Link className={`side-link ${isPath('/saas/security-settings') ? 'active' : ''}`} to="/saas/security-settings" title="Security Settings"><Lock size={16} /><span>Security Settings</span></Link>
            <Link className={`side-link ${isPath('/saas/backups') ? 'active' : ''}`} to="/saas/backups" title="Backup & Data"><DatabaseBackup size={16} /><span>Backup &amp; Data</span></Link>
            <Link className={`side-link ${isPath('/saas/help-support') ? 'active' : ''}`} to="/saas/help-support" title="Help & Support"><CircleHelp size={16} /><span>Help &amp; Support</span></Link>
          </nav>

          <div className="sidebar-footer">
            <div className="profile-row">
              <span className="profile-avatar">{(user?.name || 'S')[0].toUpperCase()}</span>
              <span className="profile-copy">
                <strong>{user?.name || 'Super Admin'}</strong>
                <small>Super Administrator</small>
              </span>
              <button
                type="button"
                className="profile-logout"
                onClick={handleLogout}
                title="Sign out"
                aria-label="Sign out"
                style={{ background: 'none', border: 0, cursor: 'pointer' }}
              >
                <LogOut size={15} />
              </button>
            </div>
          </div>
        </aside>

        {mobileOpen && (
          <button
            className="sidebar-backdrop show"
            type="button"
            aria-label="Close navigation"
            onClick={() => setMobileOpen(false)}
          />
        )}

        <div className="saas-main">
          <header className="saas-topbar">
            <div className="topbar-leading">
              <Link className="topbar-profile" to="/profile" title="My profile" aria-label="Open profile">
                <span className="topbar-profile-avatar">{(user?.name || 'S')[0].toUpperCase()}</span>
                <span className="topbar-profile-copy">
                  <strong>{user?.name || 'Super Admin'}</strong>
                  <small>Super Administrator</small>
                </span>
              </Link>
              <button
                className="mobile-menu-btn"
                type="button"
                aria-label="Open navigation"
                aria-expanded={mobileOpen}
                onClick={() => setMobileOpen((v) => !v)}
              >
                <Menu size={16} />
              </button>
            </div>

            <div className="topbar-tools">
              {onSearchChange !== undefined ? (
                <label className="global-search">
                  <Search size={14} />
                  <input
                    ref={searchRef}
                    type="search"
                    value={searchQuery || ''}
                    onChange={(e) => onSearchChange(e.target.value)}
                    placeholder="Search current view..."
                    aria-label="Search current view"
                  />
                  <kbd>/</kbd>
                </label>
              ) : null}
              <Link className="topbar-icon-btn" to="/saas/notifications" aria-label="Notifications" title="Platform notifications">
                <Bell size={16} />
              </Link>
              <button
                className="topbar-icon-btn"
                type="button"
                onClick={toggleTheme}
                aria-label="Switch theme"
                title="Switch light/dark theme"
              >
                {theme === 'dark' ? <Sun size={16} /> : <Moon size={16} />}
              </button>
            </div>
          </header>

          <main className="saas-content">
            {children}
          </main>

          <footer className="saas-page-footer">
            <span>&copy; 2026 SmartDesk AI &middot; Enterprise ITSM Platform</span>
          </footer>
        </div>
      </div>
    </div>
  );
}

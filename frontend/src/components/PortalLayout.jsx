import React, { useEffect, useRef, useState } from 'react';
import { Link, useLocation, useNavigate } from 'react-router-dom';
import {
  Bell,
  BookOpen,
  Bot,
  Building2,
  ChevronDown,
  Clock,
  HelpCircle,
  Inbox,
  LayoutDashboard,
  LifeBuoy,
  ListChecks,
  LogOut,
  Menu,
  Moon,
  PanelLeft,
  Plus,
  PlusCircle,
  Search,
  Settings,
  Sparkles,
  Sun,
  Ticket,
  User,
  UserCircle,
  Users,
  Workflow,
  BarChart3,
} from 'lucide-react';
import { useAuth } from '../context/AuthContext';
import ImpersonationBanner from './ImpersonationBanner';

export default function PortalLayout({ portalRole, children }) {
  const {
    user,
    navNotifications,
    navUnreadCount,
    announcements,
    unreadAnnouncementCount,
    markAnnouncementRead,
    theme,
    toggleTheme,
    logout,
    hasPerm,
    hasFeature,
  } = useAuth();
  const location = useLocation();
  const navigate = useNavigate();

  const [collapsed, setCollapsed] = useState(false);
  const [mobileOpen, setMobileOpen] = useState(false);
  const [notifOpen, setNotifOpen] = useState(false);
  const [profileOpen, setProfileOpen] = useState(false);
  const [searchVal, setSearchVal] = useState('');

  const searchRef = useRef(null);
  const notifRef = useRef(null);
  const profileRef = useRef(null);

  const role = portalRole || (user?.role || 'user').toLowerCase();
  const displayName = user?.name || (role === 'company_admin' ? 'Admin' : role === 'technician' ? 'Technician' : 'User');
  const badgeLabel =
    role === 'company_admin' || role === 'admin'
      ? 'Company Admin'
      : role === 'technician'
      ? 'Agent Desk'
      : 'Support Portal';

  const brandHref =
    role === 'company_admin' || role === 'admin'
      ? '/admin/dashboard'
      : role === 'technician'
      ? '/technician/dashboard'
      : '/user/dashboard';

  useEffect(() => {
    setMobileOpen(false);
    setNotifOpen(false);
    setProfileOpen(false);
  }, [location.pathname, location.search]);

  useEffect(() => {
    const onDocClick = (e) => {
      if (notifRef.current && !notifRef.current.contains(e.target)) setNotifOpen(false);
      if (profileRef.current && !profileRef.current.contains(e.target)) setProfileOpen(false);
    };
    const onKeyDown = (e) => {
      if (e.key === '/' && document.activeElement?.tagName !== 'INPUT' && document.activeElement?.tagName !== 'TEXTAREA') {
        if (searchRef.current) {
          e.preventDefault();
          searchRef.current.focus();
        }
      }
    };
    document.addEventListener('click', onDocClick);
    document.addEventListener('keydown', onKeyDown);
    return () => {
      document.removeEventListener('click', onDocClick);
      document.removeEventListener('keydown', onKeyDown);
    };
  }, []);

  const handleGlobalSearch = (e) => {
    e.preventDefault();
    const target = role === 'company_admin' || role === 'admin' ? '/admin/ticket-management' : '/technician/ticket-management';
    navigate(`${target}?q=${encodeURIComponent(searchVal.trim())}`);
  };

  const handleLogout = async () => {
    await logout();
    navigate('/login', { replace: true });
  };

  const isActive = (path, exactSearch = null) => {
    if (location.pathname !== path) return false;
    if (exactSearch !== null) return location.search === exactSearch;
    return true;
  };

  return (
    <>
      <ImpersonationBanner />
      <div className="app-shell">
        <header className="top-header">
          <div className="header-left">
            <button
              type="button"
              className="icon-btn mobile-menu-btn"
              onClick={() => setMobileOpen((v) => !v)}
              aria-label="Open menu"
              aria-expanded={mobileOpen}
            >
              <Menu size={18} />
            </button>
            <button
              type="button"
              className="icon-btn desktop-collapse-btn"
              onClick={() => setCollapsed((v) => !v)}
              aria-label="Collapse sidebar"
              title="Toggle Sidebar"
            >
              <PanelLeft size={17} />
            </button>
            <Link to={brandHref} className="brand-mark">
              <span className="brand-icon"><LifeBuoy size={17} /></span>
              <span>Smart Helpdesk</span>
            </Link>
            <span className="brand-badge">{badgeLabel}</span>
          </div>

          {role !== 'user' && (
            <form onSubmit={handleGlobalSearch} className="global-search-form" role="search">
              <Search size={15} className="search-icon" />
              <input
                ref={searchRef}
                type="text"
                value={searchVal}
                onChange={(e) => setSearchVal(e.target.value)}
                className="global-search-input"
                placeholder={role === 'technician' ? 'Search all tickets...' : 'Search tickets, IDs, or categories...'}
                aria-label="Global ticket search"
              />
              <span className="search-kbd">/</span>
            </form>
          )}

          <div className="header-right">
            <button
              type="button"
              className="icon-btn theme-toggle"
              onClick={toggleTheme}
              aria-label={theme === 'dark' ? 'Switch to light mode' : 'Switch to dark mode'}
              title="Switch theme"
            >
              {theme === 'dark' ? <Sun size={16} /> : <Moon size={16} />}
            </button>

            {role === 'user' && hasFeature('ticket_management') && hasPerm('tickets.core', 'create') && (
              <Link to="/ticket/create" className="btn btn-primary btn-sm">
                <Plus size={14} /> <span>Create Ticket</span>
              </Link>
            )}

            <Link
              to={
                role === 'company_admin' || role === 'admin'
                  ? '/admin/knowledge-base'
                  : role === 'technician'
                  ? '/technician/knowledge-base'
                  : '/knowledge-base'
              }
              className="icon-btn"
              title="Help Center"
              aria-label="Knowledge Base"
            >
              <HelpCircle size={17} />
            </Link>

            <div className="notif-wrap" ref={notifRef}>
              <button
                type="button"
                className="icon-btn"
                onClick={(e) => {
                  e.stopPropagation();
                  setNotifOpen((v) => !v);
                  setProfileOpen(false);
                }}
                aria-label="Notifications"
                aria-expanded={notifOpen}
              >
                <Bell size={17} />
                {(navUnreadCount + unreadAnnouncementCount) > 0 && (
                  <span className="notif-badge">{navUnreadCount + unreadAnnouncementCount}</span>
                )}
              </button>
              <div className={`popover-menu notif-popover ${notifOpen ? 'open' : ''}`} role="region" aria-label="Notifications">
                <div className="notif-header">
                  <span>Alerts &amp; Announcements</span>
                  <span className="stat-meta">{navUnreadCount + unreadAnnouncementCount} active</span>
                </div>
                <div className="notif-list">
                  {announcements.map((a) => (
                    <div key={`ann-${a.id}`} className="notif-item" style={{ alignItems: 'flex-start', justifyContent: 'space-between', gap: 8 }}>
                      <div style={{ display: 'flex', gap: 8, alignItems: 'flex-start', minWidth: 0 }}>
                        <span className={`notif-dot ${a.priority === 'Critical' || a.priority === 'High' ? 'danger' : 'warning'}`} />
                        <div>
                          <div className="notif-item-title">
                            [{a.category}] {a.title}
                          </div>
                          <div className="notif-item-meta">
                            {a.priority} &bull; {(a.plain_message || '').slice(0, 70)}
                          </div>
                        </div>
                      </div>
                      {!a.is_read && (
                        <button
                          type="button"
                          className="btn btn-secondary btn-sm"
                          style={{ padding: '2px 7px', fontSize: 11, flexShrink: 0 }}
                          onClick={(e) => {
                            e.stopPropagation();
                            markAnnouncementRead(a.id);
                          }}
                        >
                          Read
                        </button>
                      )}
                    </div>
                  ))}
                  {navNotifications.length > 0 ? (
                    navNotifications.map((n) => (
                      <Link
                        key={n.id}
                        to={
                          role === 'user'
                            ? `/ticket/detail/${n.id}`
                            : role === 'technician'
                            ? `/technician/ticket/${n.id}`
                            : `/admin/ticket/${n.id}`
                        }
                        className="notif-item"
                      >
                        <span className={`notif-dot ${n.level}`} />
                        <div>
                          <div className="notif-item-title">{n.ticket_number} — {n.title}</div>
                          <div className="notif-item-meta">{n.status}</div>
                        </div>
                      </Link>
                    ))
                  ) : announcements.length === 0 ? (
                    <div style={{ padding: 20, textAlign: 'center', fontSize: 12.5, color: 'var(--text-secondary)' }}>
                      No active SLA alerts or announcements.
                    </div>
                  ) : null}
                </div>
              </div>
            </div>

            <div
              ref={profileRef}
              className="user-profile"
              role="button"
              tabIndex={0}
              aria-haspopup="true"
              aria-expanded={profileOpen}
              onClick={(e) => {
                e.stopPropagation();
                setProfileOpen((v) => !v);
                setNotifOpen(false);
              }}
              onKeyDown={(e) => {
                if (e.key === 'Enter' || e.key === ' ') {
                  e.preventDefault();
                  setProfileOpen((v) => !v);
                }
              }}
            >
              <span className="avatar-circle">{displayName.slice(0, 1).toUpperCase()}</span>
              <div className="user-info">
                <strong>{displayName}</strong>
                <small>{role === 'company_admin' || role === 'admin' ? 'Company Admin' : role}</small>
              </div>
              <ChevronDown size={15} />

              <div className={`dropdown-menu ${profileOpen ? 'open' : ''}`} role="menu">
                <Link to="/profile" role="menuitem"><User size={15} /> My Profile</Link>
                {role === 'company_admin' || role === 'admin' ? (
                  <Link to="/admin/settings" role="menuitem"><Settings size={15} /> Settings</Link>
                ) : role === 'technician' ? (
                  <Link to="/technician/dashboard" role="menuitem"><ListChecks size={15} /> Assigned to Me</Link>
                ) : (
                  <Link to="/user/dashboard" role="menuitem"><Ticket size={15} /> My Tickets</Link>
                )}
                <div className="dropdown-divider" />
                <button
                  type="button"
                  className="dropdown-danger"
                  role="menuitem"
                  style={{ width: '100%', textAlign: 'left', background: 'none', border: 0, cursor: 'pointer', display: 'flex', alignItems: 'center', gap: 9, padding: '8px 12px' }}
                  onClick={handleLogout}
                >
                  <LogOut size={15} /> Logout
                </button>
              </div>
            </div>
          </div>
        </header>

        {mobileOpen && (
          <div className="sidebar-backdrop show" onClick={() => setMobileOpen(false)} />
        )}

        <div className="main-container">
          <aside className={`sidebar ${collapsed ? 'collapsed' : ''} ${mobileOpen ? 'open' : ''}`} aria-label="Workspace navigation">
            {role === 'user' && (
              <>
                <div className="sidebar-section-label">Support</div>
                <nav>
                  {hasPerm('tickets.core', 'view') && (
                    <Link
                      to="/user/dashboard"
                      className={isActive('/user/dashboard') || isActive('/ticket/dashboard') || location.pathname.startsWith('/ticket/detail/') ? 'active' : ''}
                    >
                      <LayoutDashboard size={17} /><span>My Tickets</span>
                    </Link>
                  )}
                  {hasFeature('ticket_management') && hasPerm('tickets.core', 'create') && (
                    <Link to="/ticket/create" className={isActive('/ticket/create') ? 'active' : ''}>
                      <PlusCircle size={17} /><span>Create Ticket</span>
                    </Link>
                  )}
                  {hasFeature('chatbot') && hasPerm('chatbot.assistant', 'view') && (
                    <Link to="/chatbot" className={isActive('/chatbot') ? 'active' : ''}>
                      <Bot size={17} /><span>IT Assistant</span>
                    </Link>
                  )}
                  {hasFeature('knowledge_base') && hasPerm('kb.articles', 'view') && (
                    <Link
                      to="/knowledge-base"
                      className={location.pathname.startsWith('/knowledge-base') ? 'active' : ''}
                    >
                      <BookOpen size={17} /><span>Knowledge Base</span>
                    </Link>
                  )}
                </nav>
                <div className="sidebar-section-label">Account</div>
                <nav>
                  <Link to="/profile" className={isActive('/profile') ? 'active' : ''}>
                    <UserCircle size={17} /><span>My Profile</span>
                  </Link>
                </nav>
              </>
            )}

            {role === 'technician' && (
              <>
                <div className="sidebar-section-label">Support Queue</div>
                <nav>
                  {hasPerm('tickets.core', 'view') && (
                    <>
                      <Link
                        to="/technician/dashboard"
                        className={isActive('/technician/dashboard') || location.pathname.startsWith('/technician/ticket/') ? 'active' : ''}
                      >
                        <LayoutDashboard size={17} /><span>Assigned to Me</span>
                      </Link>
                      <Link
                        to="/technician/ticket-management"
                        className={isActive('/technician/ticket-management') && !location.search.includes('filter=unassigned') ? 'active' : ''}
                      >
                        <Ticket size={17} /><span>All Tickets</span>
                      </Link>
                      <Link
                        to="/technician/ticket-management?filter=unassigned"
                        className={isActive('/technician/ticket-management') && location.search.includes('filter=unassigned') ? 'active' : ''}
                      >
                        <Inbox size={17} /><span>Unassigned Tickets</span>
                      </Link>
                    </>
                  )}
                  {hasFeature('knowledge_base') && hasPerm('kb.articles', 'view') && (
                    <Link to="/technician/knowledge-base" className={isActive('/technician/knowledge-base') ? 'active' : ''}>
                      <BookOpen size={17} /><span>Knowledge Base</span>
                    </Link>
                  )}
                </nav>
                <div className="sidebar-section-label">Intelligence</div>
                <nav>
                  {hasFeature('ai_triage') && hasPerm('tickets.ai', 'view') && (
                    <Link to="/technician/ai-insights" className={isActive('/technician/ai-insights') ? 'active' : ''}>
                      <Sparkles size={17} /><span>AI Insights</span>
                    </Link>
                  )}
                  {hasFeature('reports_export') && hasPerm('reports.analytics', 'view') && (
                    <Link to="/technician/reports" className={isActive('/technician/reports') ? 'active' : ''}>
                      <BarChart3 size={17} /><span>Reports &amp; Analytics</span>
                    </Link>
                  )}
                </nav>
                <div className="sidebar-section-label">Account</div>
                <nav>
                  <Link to="/profile" className={isActive('/profile') ? 'active' : ''}>
                    <UserCircle size={17} /><span>My Profile</span>
                  </Link>
                </nav>
              </>
            )}

            {(role === 'company_admin' || role === 'admin') && (
              <>
                <div className="sidebar-section-label">Service Desk</div>
                <nav>
                  <Link to="/admin/dashboard" className={isActive('/admin/dashboard') ? 'active' : ''}>
                    <LayoutDashboard size={17} /><span>Dashboard</span>
                  </Link>
                  {hasFeature('ticket_management') && hasPerm('tickets.core', 'view') && (
                    <>
                      <Link
                        to="/admin/ticket-management"
                        className={(isActive('/admin/ticket-management') || location.pathname.startsWith('/admin/ticket/')) && !location.search.includes('filter=unassigned') ? 'active' : ''}
                      >
                        <Ticket size={17} /><span>All Tickets</span>
                      </Link>
                      <Link
                        to="/admin/ticket-management?filter=unassigned"
                        className={isActive('/admin/ticket-management') && location.search.includes('filter=unassigned') ? 'active' : ''}
                      >
                        <Inbox size={17} /><span>Unassigned Tickets</span>
                      </Link>
                    </>
                  )}
                  {hasFeature('knowledge_base') && hasPerm('kb.articles', 'view') && (
                    <Link to="/admin/knowledge-base" className={isActive('/admin/knowledge-base') ? 'active' : ''}>
                      <BookOpen size={17} /><span>Knowledge Base</span>
                    </Link>
                  )}
                </nav>

                <div className="sidebar-section-label">Intelligence &amp; Operations</div>
                <nav>
                  {hasFeature('ai_triage') && hasPerm('tickets.ai', 'view') && (
                    <Link to="/admin/ai-insights" className={isActive('/admin/ai-insights') ? 'active' : ''}>
                      <Sparkles size={17} /><span>AI Insights</span>
                    </Link>
                  )}
                  {hasFeature('reports_export') && hasPerm('reports.analytics', 'view') && (
                    <Link to="/admin/reports" className={isActive('/admin/reports') ? 'active' : ''}>
                      <BarChart3 size={17} /><span>Reports &amp; Analytics</span>
                    </Link>
                  )}
                  {hasFeature('automation_rules') && hasPerm('automation.workflows', 'view') && (
                    <Link to="/admin/automation" className={isActive('/admin/automation') ? 'active' : ''}>
                      <Workflow size={17} /><span>Automation Rules</span>
                    </Link>
                  )}
                </nav>

                <div className="sidebar-section-label">Administration</div>
                <nav>
                  <Link to="/admin/company" className={isActive('/admin/company') ? 'active' : ''}>
                    <Building2 size={17} /><span>Company Settings</span>
                  </Link>
                  {hasFeature('sla_escalation') && (
                    <Link to="/admin/settings?tab=sla" className={isActive('/admin/settings') && location.search.includes('tab=sla') ? 'active' : ''}>
                      <Clock size={17} /><span>SLA Management</span>
                    </Link>
                  )}
                  {hasPerm('users.directory', 'view') && (
                    <Link to="/admin/settings?tab=users" className={isActive('/admin/settings') && location.search.includes('tab=users') ? 'active' : ''}>
                      <Users size={17} /><span>User Management</span>
                    </Link>
                  )}
                  <Link to="/admin/settings" className={isActive('/admin/settings') && !location.search ? 'active' : ''}>
                    <Settings size={17} /><span>Settings</span>
                  </Link>
                </nav>
              </>
            )}
          </aside>

          <div className="portal-main-column">
            <main className="content-area">
              {children}
            </main>

            <footer className="portal-page-footer">
              <span>&copy; 2026 SmartDesk AI &middot; Enterprise ITSM Platform</span>
            </footer>
          </div>
        </div>
      </div>
    </>
  );
}

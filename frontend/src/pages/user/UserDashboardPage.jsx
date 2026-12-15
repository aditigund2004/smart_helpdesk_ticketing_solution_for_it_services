import React, { useCallback, useEffect, useMemo, useState } from 'react';
import { Link } from 'react-router-dom';
import {
  AlertTriangle,
  Bot,
  CheckCircle2,
  Clock,
  FolderOpen,
  Inbox,
  Plus,
  Search,
  Ticket,
  Trash2,
} from 'lucide-react';
import { apiDelete, apiGet } from '../../api/client';
import { useAuth } from '../../context/AuthContext';
import PortalLayout from '../../components/PortalLayout';
import AnnouncementAlerts from '../../components/AnnouncementAlerts';
import ConfirmModal from '../../components/ConfirmModal';
import { PriorityBadge, SlaBadge, StatusBadge } from '../../components/StatusBadge';
import { formatDateTime } from '../../utils/format';

export default function UserDashboardPage() {
  const { user, announcements, markAnnouncementRead, hasPerm, hasFeature, addToast } = useAuth();
  const [tickets, setTickets] = useState([]);
  const [stats, setStats] = useState({ total: 0, open: 0, in_progress: 0, resolved: 0 });
  const [loading, setLoading] = useState(true);
  const [search, setSearch] = useState('');
  const [statusFilter, setStatusFilter] = useState('all');
  const [deleteTarget, setDeleteTarget] = useState(null);
  const [deleting, setDeleting] = useState(false);

  const loadTickets = useCallback(async () => {
    setLoading(true);
    try {
      const res = await apiGet('/api/user/dashboard');
      setTickets(res.tickets || []);
      setStats(res.stats || { total: 0, open: 0, in_progress: 0, resolved: 0 });
    } catch (err) {
      addToast(err.message || 'Failed to load your tickets.', 'error');
    } finally {
      setLoading(false);
    }
  }, [addToast]);

  useEffect(() => {
    loadTickets();
  }, [loadTickets]);

  const filtered = useMemo(() => {
    const q = search.trim().toLowerCase();
    return tickets.filter((t) => {
      if (statusFilter !== 'all' && (t.status || '').toLowerCase() !== statusFilter) return false;
      if (!q) return true;
      return (
        String(t.ticket_number || t.id).toLowerCase().includes(q) ||
        (t.title || '').toLowerCase().includes(q) ||
        (t.category || '').toLowerCase().includes(q)
      );
    });
  }, [tickets, search, statusFilter]);

  const handleConfirmDelete = async () => {
    if (!deleteTarget) return;
    setDeleting(true);
    try {
      await apiDelete(`/api/tickets/${deleteTarget.id}`);
      addToast('Ticket deleted successfully.', 'success');
      setDeleteTarget(null);
      loadTickets();
    } catch (err) {
      addToast(err.message || 'Could not delete ticket.', 'error');
    } finally {
      setDeleting(false);
    }
  };

  return (
    <PortalLayout portalRole="user">
      <div className="page-header">
        <div>
          <div className="breadcrumb">
            <span>Support Portal</span> &rsaquo; <span>My Tickets</span>
          </div>
          <h1 className="page-title">Welcome back, {user?.name || 'User'}</h1>
          <p className="page-subtitle">Track active IT support requests, live SLA status, and resolutions.</p>
        </div>
        <div className="page-actions">
          {hasFeature('chatbot') && hasPerm('chatbot.assistant', 'view') && (
            <Link to="/chatbot" className="btn btn-secondary">
              <Bot size={15} /> Ask IT Assistant
            </Link>
          )}
          {hasFeature('ticket_management') && hasPerm('tickets.core', 'create') && (
            <Link to="/ticket/create" className="btn btn-primary">
              <Plus size={15} /> Create Ticket
            </Link>
          )}
        </div>
      </div>

      <AnnouncementAlerts announcements={announcements} onMarkRead={markAnnouncementRead} />

      <div className="kpi-grid">
        <div className="kpi-card">
          <div className="kpi-top">
            <span className="kpi-label">Total Requests</span>
            <span className="kpi-icon blue"><Ticket size={17} /></span>
          </div>
          <div className="kpi-value">{stats.total}</div>
          <div className="kpi-foot">Submitted by you</div>
        </div>
        <div className="kpi-card">
          <div className="kpi-top">
            <span className="kpi-label">Open</span>
            <span className="kpi-icon red"><FolderOpen size={17} /></span>
          </div>
          <div className="kpi-value">{stats.open}</div>
          <div className="kpi-foot">Awaiting assignment / triage</div>
        </div>
        <div className="kpi-card">
          <div className="kpi-top">
            <span className="kpi-label">In Progress</span>
            <span className="kpi-icon amber"><Clock size={17} /></span>
          </div>
          <div className="kpi-value">{stats.in_progress}</div>
          <div className="kpi-foot">Active investigation</div>
        </div>
        <div className="kpi-card">
          <div className="kpi-top">
            <span className="kpi-label">Resolved</span>
            <span className="kpi-icon green"><CheckCircle2 size={17} /></span>
          </div>
          <div className="kpi-value">{stats.resolved}</div>
          <div className="kpi-foot">Completed support cases</div>
        </div>
      </div>

      <section className="card">
        <div className="card-header" style={{ flexWrap: 'wrap', gap: 12 }}>
          <h2 className="card-title">My Support Tickets</h2>
          <div className="filter-group" style={{ display: 'flex', gap: 8, flexWrap: 'wrap' }}>
            <div style={{ position: 'relative' }}>
              <Search size={14} style={{ position: 'absolute', left: 10, top: '50%', transform: 'translateY(-50%)', color: 'var(--text-secondary)' }} />
              <input
                type="search"
                className="form-control"
                style={{ paddingLeft: 30, minWidth: 210 }}
                placeholder="Search ID, title, category..."
                value={search}
                onChange={(e) => setSearch(e.target.value)}
              />
            </div>
            <select className="form-control" value={statusFilter} onChange={(e) => setStatusFilter(e.target.value)} style={{ width: 'auto' }}>
              <option value="all">All Statuses</option>
              <option value="open">Open</option>
              <option value="in progress">In Progress</option>
              <option value="pending">Pending</option>
              <option value="resolved">Resolved</option>
              <option value="closed">Closed</option>
            </select>
          </div>
        </div>

        <div className="card-body">
          {loading ? (
            <div className="empty-state">Loading your tickets...</div>
          ) : filtered.length === 0 ? (
            <div className="empty-state" style={{ padding: '36px 16px' }}>
              <Inbox size={32} style={{ margin: '0 auto 10px', opacity: 0.5 }} />
              <p style={{ marginBottom: 12 }}>No support tickets match your current filter.</p>
              {hasFeature('ticket_management') && hasPerm('tickets.core', 'create') && (
                <Link to="/ticket/create" className="btn btn-primary btn-sm">Create Your First Ticket</Link>
              )}
            </div>
          ) : (
            <div className="ticket-list">
              {filtered.map((t) => (
                <div key={t.id} className={`ticket-row-card ${t.sla_breached ? 'sla-breach' : ''}`}>
                  <div className="ticket-row-main">
                    <div style={{ display: 'flex', alignItems: 'center', gap: 8, flexWrap: 'wrap', marginBottom: 4 }}>
                      <span className="ticket-id">{t.ticket_number || `TCK-${t.id}`}</span>
                      <PriorityBadge priority={t.priority} />
                      <StatusBadge status={t.status} />
                      <SlaBadge sla={t.sla_info} />
                      {t.sla_breached && (
                        <span className="sla-warning-text" style={{ marginTop: 0 }}>
                          <AlertTriangle size={13} /> SLA Overdue
                        </span>
                      )}
                    </div>
                    <Link to={`/ticket/detail/${t.id}`} style={{ fontWeight: 600, fontSize: 14.5, display: 'block', marginBottom: 4 }}>
                      {t.title}
                    </Link>
                    <div style={{ fontSize: 12, color: 'var(--text-secondary)', display: 'flex', gap: 14, flexWrap: 'wrap' }}>
                      <span>Category: <strong>{t.category || 'General'}</strong></span>
                      <span>Created: {formatDateTime(t.created_at)}</span>
                    </div>
                  </div>
                  <div style={{ display: 'flex', alignItems: 'center', gap: 8 }}>
                    <Link to={`/ticket/detail/${t.id}`} className="btn btn-secondary btn-sm">View Details</Link>
                    {hasPerm('tickets.core', 'delete') && (
                      <button
                        type="button"
                        className="btn btn-danger btn-sm"
                        title="Delete ticket"
                        onClick={() => setDeleteTarget(t)}
                      >
                        <Trash2 size={13} />
                      </button>
                    )}
                  </div>
                </div>
              ))}
            </div>
          )}
        </div>
      </section>

      <ConfirmModal
        open={Boolean(deleteTarget)}
        title="Delete Support Ticket"
        message={`Are you sure you want to permanently delete ${deleteTarget?.ticket_number || `#${deleteTarget?.id}`}? This cannot be undone.`}
        confirmLabel="Delete Ticket"
        busy={deleting}
        onCancel={() => setDeleteTarget(null)}
        onConfirm={handleConfirmDelete}
      />
    </PortalLayout>
  );
}

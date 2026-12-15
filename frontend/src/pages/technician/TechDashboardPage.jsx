import React, { useCallback, useEffect, useState } from 'react';
import { Link } from 'react-router-dom';
import { CheckCircle2, Clock, FolderOpen, Sparkles, Ticket } from 'lucide-react';
import { apiGet, apiPost } from '../../api/client';
import { useAuth } from '../../context/AuthContext';
import PortalLayout from '../../components/PortalLayout';
import AnnouncementAlerts from '../../components/AnnouncementAlerts';
import { PriorityBadge, SlaBadge, StatusBadge } from '../../components/StatusBadge';
import { formatDateTime } from '../../utils/format';

export default function TechDashboardPage() {
  const { user, announcements, markAnnouncementRead, addToast, hasPerm } = useAuth();
  const [data, setData] = useState({ tickets: [], total: 0, open_tickets: 0, in_progress: 0, resolved: 0 });
  const [loading, setLoading] = useState(true);

  const loadData = useCallback(async () => {
    setLoading(true);
    try {
      const res = await apiGet('/api/technician/dashboard');
      setData(res);
    } catch (err) {
      addToast(err.message || 'Failed to load assigned tickets.', 'error');
    } finally {
      setLoading(false);
    }
  }, [addToast]);

  useEffect(() => {
    loadData();
  }, [loadData]);

  const handleResolve = async (ticketId) => {
    try {
      await apiPost(`/api/technician/ticket/${ticketId}/resolve`, {});
      addToast(`Ticket #${ticketId} marked Resolved.`, 'success');
      loadData();
    } catch (err) {
      addToast(err.message || 'Could not resolve ticket.', 'error');
    }
  };

  return (
    <PortalLayout portalRole="technician">
      <div className="page-header">
        <div>
          <div className="breadcrumb"><span>Agent Desk</span> &rsaquo; <span>Assigned to Me</span></div>
          <h1 className="page-title">Assigned Queue — {user?.name || 'Technician'}</h1>
          <p className="page-subtitle">Manage your assigned team incidents, updates, and SLA deadlines.</p>
        </div>
        <div className="page-actions">
          <Link to="/technician/ai-insights" className="btn btn-secondary"><Sparkles size={15} /> AI Insights</Link>
          <Link to="/technician/ticket-management" className="btn btn-primary">All Organization Tickets</Link>
        </div>
      </div>

      <AnnouncementAlerts announcements={announcements} onMarkRead={markAnnouncementRead} />

      <div className="kpi-grid">
        <div className="kpi-card">
          <div className="kpi-top"><span className="kpi-label">Assigned Total</span><span className="kpi-icon blue"><Ticket size={17} /></span></div>
          <div className="kpi-value">{data.total || 0}</div>
        </div>
        <div className="kpi-card">
          <div className="kpi-top"><span className="kpi-label">Open</span><span className="kpi-icon red"><FolderOpen size={17} /></span></div>
          <div className="kpi-value">{data.open_tickets || 0}</div>
        </div>
        <div className="kpi-card">
          <div className="kpi-top"><span className="kpi-label">In Progress</span><span className="kpi-icon amber"><Clock size={17} /></span></div>
          <div className="kpi-value">{data.in_progress || 0}</div>
        </div>
        <div className="kpi-card">
          <div className="kpi-top"><span className="kpi-label">Resolved</span><span className="kpi-icon green"><CheckCircle2 size={17} /></span></div>
          <div className="kpi-value">{data.resolved || 0}</div>
        </div>
      </div>

      <section className="card">
        <div className="card-header">
          <h2 className="card-title">My Assigned Tickets</h2>
        </div>
        <div className="table-responsive">
          <table className="data-table">
            <thead>
              <tr>
                <th>Ticket</th>
                <th>Requester</th>
                <th>Category</th>
                <th>Priority</th>
                <th>Status</th>
                <th>SLA</th>
                <th>Created</th>
                <th>Actions</th>
              </tr>
            </thead>
            <tbody>
              {loading ? (
                <tr><td colSpan={8} className="empty-state">Loading assigned queue...</td></tr>
              ) : (data.tickets || []).length === 0 ? (
                <tr><td colSpan={8} className="empty-state">No tickets assigned to your queue right now.</td></tr>
              ) : (
                data.tickets.map((t) => (
                  <tr key={t.id} className={t.sla_breached ? 'sla-breach-row' : ''}>
                    <td>
                      <Link to={`/technician/ticket/${t.id}`} className="ticket-id">{t.ticket_number || `TCK-${t.id}`}</Link>
                      <div style={{ fontWeight: 600 }}>{t.title}</div>
                    </td>
                    <td>{t.user_name}</td>
                    <td>{t.category}</td>
                    <td><PriorityBadge priority={t.priority} /></td>
                    <td><StatusBadge status={t.status} /></td>
                    <td><SlaBadge sla={t.sla_info} /></td>
                    <td style={{ fontSize: 12, whiteSpace: 'nowrap' }}>{formatDateTime(t.created_at)}</td>
                    <td className="action-cell">
                      <Link to={`/technician/ticket/${t.id}`} className="btn btn-secondary btn-sm">Open</Link>
                      {hasPerm('tickets.core', 'edit') && t.status !== 'Resolved' && (
                        <button type="button" className="btn btn-success btn-sm" onClick={() => handleResolve(t.id)}>
                          Resolve
                        </button>
                      )}
                    </td>
                  </tr>
                ))
              )}
            </tbody>
          </table>
        </div>
      </section>
    </PortalLayout>
  );
}

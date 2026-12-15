import React, { useEffect, useMemo, useState } from 'react';
import { Link } from 'react-router-dom';
import { AlertTriangle, CheckCircle2, Clock, FolderOpen, Ticket, Users } from 'lucide-react';
import { apiGet } from '../../api/client';
import { useAuth } from '../../context/AuthContext';
import PortalLayout from '../../components/PortalLayout';
import AnnouncementAlerts from '../../components/AnnouncementAlerts';
import ChartBox from '../../components/ChartBox';
import { PriorityBadge, SlaBadge, StatusBadge } from '../../components/StatusBadge';
import { formatDateTime } from '../../utils/format';

export default function AdminDashboardPage() {
  const { announcements, markAnnouncementRead, addToast } = useAuth();
  const [data, setData] = useState({ tickets: [], metrics: {}, total: 0, open_tickets: 0, resolved: 0, sla_breach: 0, total_tech: 0, available_tech: 0 });
  const [loading, setLoading] = useState(true);

  useEffect(() => {
    apiGet('/api/admin/dashboard')
      .then((res) => setData(res))
      .catch((err) => addToast(err.message || 'Failed to load dashboard.', 'error'))
      .finally(() => setLoading(false));
  }, [addToast]);

  const metrics = data.metrics || {};

  const trendChart = useMemo(
    () => ({
      labels: metrics.trend_labels || [],
      datasets: [
        {
          label: 'Tickets Created',
          data: metrics.trend_values || [],
          borderColor: '#2563eb',
          backgroundColor: 'rgba(37, 99, 235, 0.12)',
          fill: true,
          tension: 0.3,
        },
      ],
    }),
    [metrics.trend_labels, metrics.trend_values]
  );

  const catChart = useMemo(
    () => ({
      labels: Object.keys(metrics.category_count || {}),
      datasets: [
        {
          label: 'Tickets',
          data: Object.values(metrics.category_count || {}),
          backgroundColor: ['#2563eb', '#16a34a', '#d97706', '#7c3aed', '#0891b2'],
          borderRadius: 6,
        },
      ],
    }),
    [metrics.category_count]
  );

  return (
    <PortalLayout portalRole="company_admin">
      <div className="page-header">
        <div>
          <div className="breadcrumb"><span>Service Desk</span> &rsaquo; <span>Dashboard</span></div>
          <h1 className="page-title">ITSM Operations Dashboard</h1>
          <p className="page-subtitle">Organization-wide ticket queue, SLA compliance, and team availability.</p>
        </div>
        <div className="page-actions">
          <Link to="/admin/ticket-management?filter=unassigned" className="btn btn-secondary">Unassigned Queue</Link>
          <Link to="/admin/ticket-management" className="btn btn-primary">Manage All Tickets</Link>
        </div>
      </div>

      <AnnouncementAlerts announcements={announcements} onMarkRead={markAnnouncementRead} />

      <div className="kpi-grid">
        <div className="kpi-card">
          <div className="kpi-top"><span className="kpi-label">Total Tickets</span><span className="kpi-icon blue"><Ticket size={17} /></span></div>
          <div className="kpi-value">{data.total || 0}</div>
          <div className="kpi-foot">{metrics.avg_resolution_hours ?? 0}h avg resolution</div>
        </div>
        <div className="kpi-card">
          <div className="kpi-top"><span className="kpi-label">Open Queue</span><span className="kpi-icon amber"><FolderOpen size={17} /></span></div>
          <div className="kpi-value">{data.open_tickets || 0}</div>
          <div className="kpi-foot">{metrics.in_progress || 0} in progress</div>
        </div>
        <div className="kpi-card">
          <div className="kpi-top"><span className="kpi-label">Resolved</span><span className="kpi-icon green"><CheckCircle2 size={17} /></span></div>
          <div className="kpi-value">{data.resolved || 0}</div>
          <div className="kpi-foot">{metrics.sla_compliance_pct ?? 100}% SLA compliance</div>
        </div>
        <div className="kpi-card">
          <div className="kpi-top"><span className="kpi-label">SLA Overdue</span><span className="kpi-icon red"><AlertTriangle size={17} /></span></div>
          <div className="kpi-value">{data.sla_breach || 0}</div>
          <div className="kpi-foot">Active escalation risk</div>
        </div>
        <div className="kpi-card">
          <div className="kpi-top"><span className="kpi-label">Specialists Ready</span><span className="kpi-icon blue"><Users size={17} /></span></div>
          <div className="kpi-value">{data.available_tech || 0}/{data.total_tech || 0}</div>
          <div className="kpi-foot">Available capacity</div>
        </div>
      </div>

      <div style={{ display: 'grid', gridTemplateColumns: 'minmax(0, 1.3fr) minmax(0, 0.9fr)', gap: 18, marginBottom: 18 }}>
        <section className="card">
          <div className="card-header"><h2 className="card-title"><Clock size={15} style={{ marginRight: 6 }} />Ticket Volume Trend</h2></div>
          <div className="card-body"><ChartBox type="line" data={trendChart} height={220} /></div>
        </section>
        <section className="card">
          <div className="card-header"><h2 className="card-title">Tickets by Category</h2></div>
          <div className="card-body"><ChartBox type="bar" data={catChart} height={220} /></div>
        </section>
      </div>

      <section className="card">
        <div className="card-header">
          <h2 className="card-title">Recent Organization Tickets</h2>
          <Link to="/admin/ticket-management" className="btn btn-secondary btn-sm">View Full Table</Link>
        </div>
        <div className="table-responsive">
          <table className="data-table">
            <thead>
              <tr>
                <th>Ticket</th>
                <th>Requester</th>
                <th>Assigned Agent</th>
                <th>Category</th>
                <th>Priority</th>
                <th>Status</th>
                <th>SLA</th>
                <th>Created</th>
              </tr>
            </thead>
            <tbody>
              {loading ? (
                <tr><td colSpan={8} className="empty-state">Loading tickets...</td></tr>
              ) : (data.tickets || []).length === 0 ? (
                <tr><td colSpan={8} className="empty-state">No organization tickets recorded yet.</td></tr>
              ) : (
                (data.tickets || []).slice(0, 12).map((t) => (
                  <tr key={t.id}>
                    <td>
                      <Link to={`/admin/ticket/${t.id}`} className="ticket-id">{t.ticket_number || `TCK-${t.id}`}</Link>
                      <div style={{ fontWeight: 600 }}>{t.title}</div>
                    </td>
                    <td>{t.user_name}</td>
                    <td>{t.technician_name || <span style={{ color: 'var(--text-secondary)' }}>Unassigned</span>}</td>
                    <td>{t.category}</td>
                    <td><PriorityBadge priority={t.priority} /></td>
                    <td><StatusBadge status={t.status} /></td>
                    <td><SlaBadge sla={t.sla_info} /></td>
                    <td style={{ fontSize: 12, whiteSpace: 'nowrap' }}>{formatDateTime(t.created_at)}</td>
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

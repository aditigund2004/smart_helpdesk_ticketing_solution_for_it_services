import React, { useEffect, useMemo, useState } from 'react';
import { Link } from 'react-router-dom';
import { Activity, Banknote, Building2, HeartPulse, Plus, Ticket, UsersRound } from 'lucide-react';
import { apiGet } from '../../api/client';
import { useAuth } from '../../context/AuthContext';
import SaasLayout from '../../components/SaasLayout';
import ChartBox from '../../components/ChartBox';
import { formatDateTime, formatINR } from '../../utils/format';

export default function SaasDashboardPage() {
  const { addToast } = useAuth();
  const [data, setData] = useState(null);
  const [loading, setLoading] = useState(true);

  useEffect(() => {
    apiGet('/api/saas/dashboard')
      .then(setData)
      .catch((err) => addToast(err.message || 'Unable to load Super Admin overview.', 'error'))
      .finally(() => setLoading(false));
  }, [addToast]);

  const metrics = data?.metrics || {};
  const rev = data?.rev || {};
  const cross = data?.cross || {};
  const health = data?.health || {};
  const activity = data?.activity || [];

  const revChart = useMemo(() => {
    const months = rev.monthly_labels || rev.labels || [];
    const vals = rev.monthly_values || rev.values || [];
    return {
      labels: months.length ? months : ['No Data'],
      datasets: [
        {
          label: 'Monthly Revenue (INR)',
          data: vals.length ? vals : [rev.collected_revenue || 0],
          borderColor: '#5268e8',
          backgroundColor: 'rgba(82, 104, 232, 0.14)',
          tension: 0.3,
          fill: true,
        },
      ],
    };
  }, [rev]);

  const planEntries = useMemo(() => {
    const map = {};
    (data?.companies || []).forEach((c) => {
      const p = c.plan_name || 'Starter';
      map[p] = (map[p] || 0) + 1;
    });
    const total = Math.max(1, (data?.companies || []).length);
    return Object.entries(map).map(([name, count], idx) => ({
      name,
      count,
      pct: Math.round((count / total) * 100),
      colorClass: idx === 1 ? 'c2' : idx === 2 ? 'c3' : '',
    }));
  }, [data?.companies]);

  return (
    <SaasLayout breadcrumb="Overview">
      <div className="page-header">
        <div>
          <p className="eyebrow">Platform Administration</p>
          <h1 className="page-title">Executive Overview</h1>
          <p className="page-subtitle">Real-time organization metrics, subscription revenue in INR, ticket activity, and database health.</p>
        </div>
        <div className="page-actions">
          <Link to="/saas/companies" className="btn btn-secondary">All Organizations</Link>
          <Link to="/saas/companies/new" className="btn btn-primary"><Plus size={14} /> New organization</Link>
        </div>
      </div>

      {loading ? (
        <div className="panel">Loading platform metrics...</div>
      ) : (
        <>
          <div className="stats-grid">
            <div className="stat-card">
              <div className="stat-top"><span className="stat-label">Registered Organizations</span><span className="stat-icon blue"><Building2 size={14} /></span></div>
              <span className="stat-value">{metrics.total_companies ?? (data?.companies || []).length}</span>
              <span className="stat-meta">{metrics.active_companies ?? 0} active workspaces</span>
            </div>
            <div className="stat-card">
              <div className="stat-top"><span className="stat-label">Platform Users</span><span className="stat-icon violet"><UsersRound size={14} /></span></div>
              <span className="stat-value">{metrics.total_users ?? 0}</span>
              <span className="stat-meta">Across all registered companies</span>
            </div>
            <div className="stat-card">
              <div className="stat-top"><span className="stat-label">Collected Revenue</span><span className="stat-icon green"><Banknote size={14} /></span></div>
              <span className="stat-value">{formatINR(rev.collected_revenue ?? metrics.total_revenue ?? 0)}</span>
              <span className="stat-meta">{formatINR(rev.pending_revenue ?? 0)} pending invoices</span>
            </div>
            <div className="stat-card">
              <div className="stat-top"><span className="stat-label">Total Platform Tickets</span><span className="stat-icon amber"><Ticket size={14} /></span></div>
              <span className="stat-value">{cross.total_tickets ?? metrics.total_tickets ?? 0}</span>
              <span className="stat-meta">{cross.open_tickets ?? 0} open &bull; {cross.resolved_tickets ?? 0} resolved</span>
            </div>
          </div>

          <div className="overview-grid">
            <section className="card panel">
              <div className="panel-heading">
                <div>
                  <h2 className="panel-title">Subscription Revenue Trend (INR)</h2>
                  <p className="panel-caption">Collected billing amounts across active tenants</p>
                </div>
                <span className="badge-pill">INR</span>
              </div>
              <div style={{ marginTop: 14 }}>
                <ChartBox type="line" data={revChart} height={220} />
              </div>
            </section>

            <section className="card panel">
              <div className="panel-heading">
                <div>
                  <h2 className="panel-title">Plan Distribution</h2>
                  <p className="panel-caption">Organizations by subscription tier</p>
                </div>
              </div>
              <div className="plan-breakdown">
                {planEntries.map((p) => (
                  <div className="plan-stat" key={p.name}>
                    <span className="plan-stat-label"><span className={`plan-dot ${p.colorClass}`} />{p.name}</span>
                    <span className="plan-count">{p.count} orgs ({p.pct}%)</span>
                    <div className="plan-track"><div className={`plan-fill ${p.colorClass}`} style={{ width: `${p.pct}%` }} /></div>
                  </div>
                ))}
              </div>
            </section>
          </div>

          <div className="overview-lower">
            <section className="card panel">
              <div className="panel-heading">
                <div>
                  <h2 className="panel-title">Recent Platform Activity</h2>
                  <p className="panel-caption">Latest audited actions and events</p>
                </div>
                <Link to="/saas/activity-logs" className="btn-secondary btn-sm">View Logs</Link>
              </div>
              <div className="activity-list">
                {activity.length === 0 ? (
                  <div className="empty-state">No recent platform events logged yet.</div>
                ) : (
                  activity.map((ev, i) => (
                    <div className="activity-row" key={ev.id || i}>
                      <span className="activity-icon"><Activity size={13} /></span>
                      <div className="activity-copy">
                        <strong>{ev.action || ev.title}</strong>
                        <small>{ev.actor_name || 'System'} &bull; {ev.details || ev.category || 'platform'}</small>
                      </div>
                      <span className="activity-time">{formatDateTime(ev.created_at)}</span>
                    </div>
                  ))
                )}
              </div>
            </section>

            <section className="card panel">
              <div className="panel-heading">
                <div>
                  <h2 className="panel-title">System Health</h2>
                  <p className="panel-caption">Infrastructure &amp; database telemetry</p>
                </div>
                <Link to="/saas/system-health" className="btn-secondary btn-sm">Details</Link>
              </div>
              <div className="health-card" style={{ marginTop: 14 }}>
                <span className="health-icon"><HeartPulse size={16} /></span>
                <div className="health-copy">
                  <strong>{health.db_ok ? 'MySQL Database Connected' : 'Database Check Needed'}</strong>
                  <small>Latency: {health.db_latency_ms ?? '—'} ms &bull; Python {health.python_version || ''}</small>
                </div>
              </div>
              <div style={{ marginTop: 14, display: 'flex', flexDirection: 'column', gap: 8 }}>
                <Link to="/saas/ai-monitoring" className="btn-secondary">Inspect AI/ML Model Performance</Link>
                <Link to="/saas/impersonation" className="btn-secondary">Start Controlled User Impersonation</Link>
              </div>
            </section>
          </div>
        </>
      )}
    </SaasLayout>
  );
}

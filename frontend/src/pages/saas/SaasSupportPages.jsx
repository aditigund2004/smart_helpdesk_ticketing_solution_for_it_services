import React, { useCallback, useEffect, useMemo, useState } from 'react';
import { Link, useParams } from 'react-router-dom';
import { ArrowLeft, BellRing, Check, Cpu, HeartPulse, Send, Trash2 } from 'lucide-react';
import { apiDelete, apiGet, apiPost } from '../../api/client';
import { useAuth } from '../../context/AuthContext';
import SaasLayout from '../../components/SaasLayout';
import { formatDateTime } from '../../utils/format';

export function SaasTicketsPage() {
  const { addToast } = useAuth();
  const [tickets, setTickets] = useState([]);
  const [search, setSearch] = useState('');

  useEffect(() => {
    apiGet('/api/saas/tickets').then((r) => setTickets(r.tickets || [])).catch((e) => addToast(e.message, 'error'));
  }, [addToast]);

  const filtered = useMemo(() => {
    const q = search.trim().toLowerCase();
    return tickets.filter((t) => !q || String(t.ticket_number || t.id).toLowerCase().includes(q) || (t.title || '').toLowerCase().includes(q) || (t.company_name || '').toLowerCase().includes(q));
  }, [tickets, search]);

  return (
    <SaasLayout breadcrumb="Support Tickets" searchQuery={search} onSearchChange={setSearch}>
      <div className="page-header">
        <div><p className="eyebrow">Cross-Org Support</p><h1 className="page-title">Platform Support Tickets</h1></div>
      </div>
      <section className="card saas-table-card">
        <div className="table-responsive">
          <table className="data-table">
            <thead><tr><th>Ticket</th><th>Organization</th><th>Category</th><th>Priority</th><th>Status</th><th>Created</th><th>Action</th></tr></thead>
            <tbody>
              {filtered.map((t) => (
                <tr key={t.id}>
                  <td><strong>{t.ticket_number || `TCK-${t.id}`}</strong><div className="muted-cell">{t.title}</div></td>
                  <td>{t.company_name || '—'}</td>
                  <td>{t.category}</td>
                  <td>{t.priority}</td>
                  <td><span className={`badge-pill ${t.status === 'Resolved' ? 'status-resolved' : 'status-open'}`}>{t.status}</span></td>
                  <td>{formatDateTime(t.created_at)}</td>
                  <td><Link to={`/saas/tickets/${t.id}`} className="btn-secondary btn-sm">Inspect</Link></td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      </section>
    </SaasLayout>
  );
}

export function SaasTicketDetailPage() {
  const { id } = useParams();
  const { addToast } = useAuth();
  const [data, setData] = useState(null);
  const [status, setStatus] = useState('Open');
  const [priority, setPriority] = useState('Medium');
  const [assignedTo, setAssignedTo] = useState('');
  const [message, setMessage] = useState('');

  const loadDetail = useCallback(() => {
    apiGet(`/api/saas/tickets/${id}`).then((r) => {
      setData(r);
      setStatus(r.ticket?.status || 'Open');
      setPriority(r.ticket?.priority || 'Medium');
      setAssignedTo(r.ticket?.assigned_to ? String(r.ticket.assigned_to) : '');
    }).catch((e) => addToast(e.message, 'error'));
  }, [id, addToast]);

  useEffect(() => { loadDetail(); }, [loadDetail]);

  const ticket = data?.ticket;
  return (
    <SaasLayout breadcrumb={`Ticket #${id}`}>
      <div className="page-header">
        <div><p className="eyebrow">Cross-Org Escalation</p><h1 className="page-title">{ticket?.title || `Ticket #${id}`}</h1></div>
        <Link to="/saas/tickets" className="btn-secondary"><ArrowLeft size={14} /> All Support Tickets</Link>
      </div>
      {ticket && (
        <div className="saas-two-col">
          <section className="card panel">
            <h2 className="panel-title">Update Ticket</h2>
            <form
              onSubmit={async (e) => {
                e.preventDefault();
                await apiPost(`/api/saas/tickets/${id}`, { action: 'update', status, priority, assigned_to: assignedTo || null });
                addToast('Ticket updated.', 'success');
                loadDetail();
              }}
            >
              <div className="form-group">
                <label className="form-label">Status</label>
                <select className="form-control" value={status} onChange={(e) => setStatus(e.target.value)}>
                  <option value="Open">Open</option><option value="In Progress">In Progress</option><option value="Pending">Pending</option><option value="Resolved">Resolved</option><option value="Closed">Closed</option>
                </select>
              </div>
              <div className="form-group">
                <label className="form-label">Priority</label>
                <select className="form-control" value={priority} onChange={(e) => setPriority(e.target.value)}>
                  <option value="Low">Low</option><option value="Medium">Medium</option><option value="High">High</option><option value="Critical">Critical</option>
                </select>
              </div>
              <div className="form-group">
                <label className="form-label">Assigned Technician</label>
                <select className="form-control" value={assignedTo} onChange={(e) => setAssignedTo(e.target.value)}>
                  <option value="">Unassigned</option>
                  {(data.technicians || []).map((t) => <option key={t.id} value={t.id}>{t.name} ({t.company_name || t.team})</option>)}
                </select>
              </div>
              <button type="submit" className="btn-primary"><Check size={14} /> Update Ticket</button>
            </form>
          </section>

          <section className="card panel">
            <h2 className="panel-title" style={{ marginBottom: 8 }}>Description &amp; Notes</h2>
            <p style={{ marginBottom: 14, fontSize: 13 }}>{ticket.description}</p>
            <div style={{ display: 'flex', flexDirection: 'column', gap: 8, marginBottom: 14 }}>
              {(data.comments || []).map((c) => (
                <div key={c.id} style={{ padding: 10, borderRadius: 8, background: 'var(--saas-canvas)', fontSize: 12 }}>
                  <strong>{c.user}</strong> &bull; <span className="muted-cell">{formatDateTime(c.created_at)}</span>
                  <div style={{ marginTop: 4 }}>{c.message}</div>
                </div>
              ))}
            </div>
            <form
              onSubmit={async (e) => {
                e.preventDefault();
                await apiPost(`/api/saas/tickets/${id}`, { action: 'comment', message });
                setMessage('');
                addToast('Reply posted.', 'success');
                loadDetail();
              }}
            >
              <div className="form-group"><textarea className="form-control" rows={3} value={message} onChange={(e) => setMessage(e.target.value)} required placeholder="Post Super Admin support note..." /></div>
              <button type="submit" className="btn-primary"><Send size={13} /> Post Reply</button>
            </form>
          </section>
        </div>
      )}
    </SaasLayout>
  );
}

export function SaasSystemHealthPage() {
  const { addToast } = useAuth();
  const [health, setHealth] = useState(null);
  useEffect(() => {
    apiGet('/api/saas/system-health').then((r) => setHealth(r.health)).catch((e) => addToast(e.message, 'error'));
  }, [addToast]);

  return (
    <SaasLayout breadcrumb="System Health">
      <div className="page-header"><div><p className="eyebrow">Operations</p><h1 className="page-title">System Health &amp; Telemetry</h1></div></div>
      {health && (
        <>
          <div className="health-card" style={{ marginBottom: 16 }}>
            <span className="health-icon"><HeartPulse size={16} /></span>
            <div className="health-copy">
              <strong>{health.db_ok ? 'Database Operational' : 'Database Unavailable'}</strong>
              <small>Latency: {health.db_latency_ms} ms &bull; Platform: {health.platform} &bull; Python: {health.python_version}</small>
            </div>
          </div>
          <section className="card saas-table-card">
            <h2 className="panel-title" style={{ marginBottom: 10 }}>Database Table Counts</h2>
            <div className="table-responsive">
              <table className="data-table">
                <thead><tr><th>Table</th><th>Records</th></tr></thead>
                <tbody>
                  {Object.entries(health.table_counts || {}).map(([tbl, cnt]) => (
                    <tr key={tbl}><td><code>{tbl}</code></td><td><strong>{cnt}</strong></td></tr>
                  ))}
                </tbody>
              </table>
            </div>
          </section>
        </>
      )}
    </SaasLayout>
  );
}

export function SaasAiMonitoringPage() {
  const { addToast } = useAuth();
  const [report, setReport] = useState(null);
  useEffect(() => {
    apiGet('/api/saas/ai-monitoring').then((r) => setReport(r.report)).catch((e) => addToast(e.message, 'error'));
  }, [addToast]);

  return (
    <SaasLayout breadcrumb="AI/ML Monitoring">
      <div className="page-header"><div><p className="eyebrow">Operations</p><h1 className="page-title">AI &amp; ML Model Monitoring</h1></div></div>
      {report && (
        <>
          <div className="stats-grid" style={{ marginBottom: 16 }}>
            <div className="stat-card"><span className="stat-label">Category Model</span><span className="stat-value"><Cpu size={18} /> {report.category_model_loaded ? 'Loaded' : 'Fallback'}</span></div>
            <div className="stat-card"><span className="stat-label">Priority Model</span><span className="stat-value">{report.priority_model_loaded ? 'Loaded' : 'Heuristic'}</span></div>
            <div className="stat-card"><span className="stat-label">Classified Tickets</span><span className="stat-value">{report.total_classified ?? 0}</span></div>
            <div className="stat-card"><span className="stat-label">KB Articles Indexed</span><span className="stat-value">{report.kb_count ?? 0}</span></div>
          </div>
          <section className="card panel">
            <h2 className="panel-title" style={{ marginBottom: 10 }}>Predicted Category Coverage</h2>
            <pre style={{ fontSize: 12, margin: 0, overflow: 'auto' }}>{JSON.stringify(report.category_breakdown || {}, null, 2)}</pre>
          </section>
        </>
      )}
    </SaasLayout>
  );
}

export function SaasAuditLogsPage() {
  const { addToast } = useAuth();
  const [logs, setLogs] = useState([]);
  const [cat, setCat] = useState('');

  useEffect(() => {
    apiGet(`/api/saas/audit-logs${cat ? `?category=${encodeURIComponent(cat)}` : ''}`)
      .then((r) => setLogs(r.logs || []))
      .catch((e) => addToast(e.message, 'error'));
  }, [cat, addToast]);

  return (
    <SaasLayout breadcrumb="Audit Logs">
      <div className="page-header"><div><p className="eyebrow">Compliance</p><h1 className="page-title">Administrative Audit Logs</h1></div></div>
      <div className="saas-toolbar">
        <select className="form-control" value={cat} onChange={(e) => setCat(e.target.value)}>
          <option value="">All Categories</option>
          <option value="organization">Organization</option>
          <option value="billing">Billing</option>
          <option value="security">Security</option>
          <option value="platform">Platform / Features</option>
          <option value="rbac">Roles &amp; Permissions</option>
          <option value="config">Configuration</option>
        </select>
      </div>
      <section className="card saas-table-card">
        <div className="table-responsive">
          <table className="data-table">
            <thead><tr><th>Actor</th><th>Category</th><th>Action</th><th>Details</th><th>IP</th><th>Timestamp</th></tr></thead>
            <tbody>
              {logs.map((l) => (
                <tr key={l.id}>
                  <td><strong>{l.actor_name}</strong></td>
                  <td><span className="badge-pill">{l.category}</span></td>
                  <td>{l.action}</td>
                  <td>{l.details || '—'}</td>
                  <td><code>{l.ip_address || '—'}</code></td>
                  <td>{formatDateTime(l.created_at)}</td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      </section>
    </SaasLayout>
  );
}

export function SaasNotificationsPage() {
  const { addToast } = useAuth();
  const [notifications, setNotifications] = useState([]);
  const [companies, setCompanies] = useState([]);
  const [title, setTitle] = useState('');
  const [message, setMessage] = useState('');
  const [category, setCategory] = useState('update');
  const [companyId, setCompanyId] = useState('');

  const loadData = useCallback(() => {
    apiGet('/api/saas/notifications').then((r) => {
      setNotifications(r.notifications || []);
      setCompanies(r.companies || []);
    }).catch((e) => addToast(e.message, 'error'));
  }, [addToast]);

  useEffect(() => { loadData(); }, [loadData]);

  return (
    <SaasLayout breadcrumb="Notifications">
      <div className="page-header"><div><p className="eyebrow">Operations</p><h1 className="page-title">Platform Notifications</h1></div></div>
      <div className="saas-two-col">
        <section className="card panel">
          <h2 className="panel-title" style={{ marginBottom: 12 }}><BellRing size={14} style={{ marginRight: 6 }} />Send Alert</h2>
          <form
            onSubmit={async (e) => {
              e.preventDefault();
              const res = await apiPost('/api/saas/notifications', { title, message, category, company_id: companyId || null });
              addToast(res.message || 'Notification sent.', 'success');
              setTitle(''); setMessage('');
              setNotifications(res.notifications || []);
            }}
          >
            <div className="form-group"><label className="form-label">Title</label><input className="form-control" value={title} onChange={(e) => setTitle(e.target.value)} required /></div>
            <div className="form-group"><label className="form-label">Message</label><textarea className="form-control" rows={3} value={message} onChange={(e) => setMessage(e.target.value)} required /></div>
            <div className="form-group">
              <label className="form-label">Target Organization</label>
              <select className="form-control" value={companyId} onChange={(e) => setCompanyId(e.target.value)}>
                <option value="">All Organizations</option>
                {companies.map((c) => <option key={c.id} value={c.id}>{c.name}</option>)}
              </select>
            </div>
            <div className="form-group">
              <label className="form-label">Category</label>
              <select className="form-control" value={category} onChange={(e) => setCategory(e.target.value)}>
                <option value="update">Platform Update</option>
                <option value="billing">Billing / Payment</option>
                <option value="maintenance">Maintenance</option>
              </select>
            </div>
            <button type="submit" className="btn-primary"><Send size={13} /> Send Notification</button>
          </form>
        </section>

        <section className="card panel">
          <h2 className="panel-title" style={{ marginBottom: 12 }}>Sent Alerts</h2>
          {notifications.map((n) => (
            <div className="organization-row" key={n.id} style={{ justifyContent: 'space-between' }}>
              <div>
                <strong>{n.title}</strong>
                <div className="muted-cell">{n.message}</div>
              </div>
              <button
                type="button"
                className="btn-danger-sm"
                onClick={async () => {
                  await apiDelete(`/api/saas/notifications/${n.id}`);
                  addToast('Notification deleted.', 'success');
                  loadData();
                }}
              >
                <Trash2 size={12} />
              </button>
            </div>
          ))}
        </section>
      </div>
    </SaasLayout>
  );
}

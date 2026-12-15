import React, { useEffect, useMemo, useState } from 'react';
import { apiGet } from '../../api/client';
import { useAuth } from '../../context/AuthContext';
import SaasLayout from '../../components/SaasLayout';
import { formatDateTime } from '../../utils/format';

export default function SaasActivityLogsPage() {
  const { addToast } = useAuth();
  const [events, setEvents] = useState([]);
  const [loginLogs, setLoginLogs] = useState([]);
  const [search, setSearch] = useState('');
  const [loading, setLoading] = useState(true);

  useEffect(() => {
    apiGet('/api/saas/activity-logs')
      .then((res) => {
        setEvents(res.events || []);
        setLoginLogs(res.login_logs || []);
      })
      .catch((err) => addToast(err.message || 'Unable to load activity logs.', 'error'))
      .finally(() => setLoading(false));
  }, [addToast]);

  const q = search.trim().toLowerCase();
  const filteredLogins = useMemo(
    () =>
      loginLogs.filter(
        (l) =>
          !q ||
          (l.user_name || '').toLowerCase().includes(q) ||
          (l.user_email || '').toLowerCase().includes(q) ||
          (l.ip_address || '').toLowerCase().includes(q)
      ),
    [loginLogs, q]
  );

  const filteredEvents = useMemo(
    () =>
      events.filter(
        (e) =>
          !q ||
          (e.action || '').toLowerCase().includes(q) ||
          (e.actor_name || '').toLowerCase().includes(q) ||
          (e.details || '').toLowerCase().includes(q)
      ),
    [events, q]
  );

  return (
    <SaasLayout breadcrumb="Global Activity Logs" searchQuery={search} onSearchChange={setSearch}>
      <div className="page-header">
        <div>
          <p className="eyebrow">Telemetry &amp; Access</p>
          <h1 className="page-title">Global Activity &amp; User Login History</h1>
          <p className="page-subtitle">Real-time record of authenticated user logins, client IP addresses, active session state, and platform events.</p>
        </div>
      </div>

      <section className="card saas-table-card" style={{ marginBottom: 18 }}>
        <div className="panel-header">
          <div>
            <h2 className="panel-title">User Login Activity ({filteredLogins.length})</h2>
            <p className="panel-caption">Tracks Name, IP Address, Login/Logout timestamps, and Active status</p>
          </div>
        </div>
        <div className="table-responsive">
          <table className="data-table">
            <thead>
              <tr>
                <th>User</th>
                <th>Role</th>
                <th>IP Address</th>
                <th>Login Time</th>
                <th>Logout Time</th>
                <th>Active Status</th>
              </tr>
            </thead>
            <tbody>
              {loading ? (
                <tr><td colSpan={6} className="empty-state">Loading login logs...</td></tr>
              ) : filteredLogins.length === 0 ? (
                <tr><td colSpan={6} className="empty-state">No login sessions recorded.</td></tr>
              ) : (
                filteredLogins.map((log) => (
                  <tr key={log.id}>
                    <td>
                      <strong>{log.user_name}</strong>
                      <div className="muted-cell">{log.user_email}</div>
                    </td>
                    <td><span className="badge-pill">{(log.role || '').replace('_', ' ')}</span></td>
                    <td><code>{log.ip_address || '127.0.0.1'}</code></td>
                    <td>{formatDateTime(log.logged_in_at)}</td>
                    <td>{log.logged_out_at ? formatDateTime(log.logged_out_at) : '—'}</td>
                    <td>
                      <span className={`badge-pill ${log.is_active && !log.logged_out_at ? 'status-resolved' : 'status-closed'}`}>
                        {log.is_active && !log.logged_out_at ? 'Active' : 'Signed Out'}
                      </span>
                    </td>
                  </tr>
                ))
              )}
            </tbody>
          </table>
        </div>
      </section>

      <section className="card saas-table-card">
        <div className="panel-header">
          <div>
            <h2 className="panel-title">Global Platform Event Stream ({filteredEvents.length})</h2>
          </div>
        </div>
        <div className="table-responsive">
          <table className="data-table">
            <thead>
              <tr>
                <th>Actor</th>
                <th>Category</th>
                <th>Event</th>
                <th>Details</th>
                <th>Time</th>
              </tr>
            </thead>
            <tbody>
              {filteredEvents.map((ev, idx) => (
                <tr key={ev.id || idx}>
                  <td><strong>{ev.actor_name || 'System'}</strong></td>
                  <td><span className="badge-pill">{ev.category || 'system'}</span></td>
                  <td>{ev.action}</td>
                  <td>{ev.details || '—'}</td>
                  <td>{formatDateTime(ev.created_at)}</td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      </section>
    </SaasLayout>
  );
}

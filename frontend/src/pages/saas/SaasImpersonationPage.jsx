import React, { useCallback, useEffect, useState } from 'react';
import { Link, useNavigate } from 'react-router-dom';
import { Building2, Clock3, FileClock, Filter, LockKeyhole, Settings2, ShieldAlert, UserRoundCog } from 'lucide-react';
import { apiGet, apiPost } from '../../api/client';
import { useAuth } from '../../context/AuthContext';
import SaasLayout from '../../components/SaasLayout';
import ConfirmModal from '../../components/ConfirmModal';
import { homeRouteForRole } from '../../components/ProtectedRoute';
import { formatDateTime, formatDuration } from '../../utils/format';

export default function SaasImpersonationPage() {
  const { applySessionPayload, addToast } = useAuth();
  const navigate = useNavigate();

  const [companies, setCompanies] = useState([]);
  const [users, setUsers] = useState([]);
  const [history, setHistory] = useState([]);
  const [csrfToken, setCsrfToken] = useState('');

  const [selectedCid, setSelectedCid] = useState('');
  const [userSearch, setUserSearch] = useState('');
  const [targetUserId, setTargetUserId] = useState('');
  const [reason, setReason] = useState('');

  const [historyQ, setHistoryQ] = useState('');
  const [historyCid, setHistoryCid] = useState('');
  const [historyRole, setHistoryRole] = useState('');

  const [confirmOpen, setConfirmOpen] = useState(false);
  const [starting, setStarting] = useState(false);

  const loadData = useCallback(async () => {
    const params = new URLSearchParams();
    if (selectedCid) params.set('company_id', selectedCid);
    if (userSearch) params.set('user_q', userSearch);
    if (historyQ) params.set('q', historyQ);
    if (historyCid) params.set('history_company_id', historyCid);
    if (historyRole) params.set('role', historyRole);

    try {
      const res = await apiGet(`/api/saas/impersonation?${params.toString()}`);
      setCompanies(res.companies || []);
      setUsers(res.users || []);
      setHistory(res.history || []);
      setCsrfToken(res.csrf_token || '');
    } catch (err) {
      addToast(err.message || 'Failed to load impersonation console.', 'error');
    }
  }, [selectedCid, userSearch, historyQ, historyCid, historyRole, addToast]);

  useEffect(() => {
    loadData();
  }, [loadData]);

  const handleStart = async () => {
    setStarting(true);
    try {
      const data = await apiPost('/api/saas/impersonation/start', {
        csrf_token: csrfToken,
        company_id: selectedCid,
        user_id: targetUserId,
        reason,
      });
      applySessionPayload(data);
      setConfirmOpen(false);
      addToast('Impersonation started. Actions are being recorded.', 'info');
      navigate(homeRouteForRole(data.user?.role), { replace: true });
    } catch (err) {
      addToast(err.message || 'Unable to start impersonation session.', 'error');
    } finally {
      setStarting(false);
    }
  };

  return (
    <SaasLayout breadcrumb="User Impersonation">
      <div className="page-header">
        <div>
          <p className="eyebrow">Controlled support access</p>
          <h1 className="page-title">Start an impersonation session</h1>
          <p className="page-subtitle">Choose an active organization account, provide a support reason, and confirm access.</p>
        </div>
      </div>

      <div className="impersonation-grid">
        <section className="panel card impersonation-start-card">
          <div className="panel-header">
            <div>
              <h2 className="panel-title">Select an account</h2>
              <p className="panel-caption">Super Admin accounts are never eligible.</p>
            </div>
            <span className="badge-pill">Expiry configured in Security Settings</span>
          </div>

          <div className="impersonation-select-form">
            <div className="form-group">
              <label className="form-label" htmlFor="impCompany">Organization</label>
              <select
                className="form-control"
                id="impCompany"
                value={selectedCid}
                onChange={(e) => {
                  setSelectedCid(e.target.value);
                  setTargetUserId('');
                }}
              >
                <option value="">Choose an organization</option>
                {companies.map((c) => {
                  const dis = c.status !== 'active' || ['suspended', 'canceled', 'expired'].includes(c.subscription_status);
                  return (
                    <option key={c.id} value={c.id} disabled={dis}>
                      {c.name}{dis ? ` · ${c.status !== 'active' ? c.status : c.subscription_status}` : ''}
                    </option>
                  );
                })}
              </select>
            </div>

            <div className="form-group">
              <label className="form-label" htmlFor="impUserSearch">Find a user</label>
              <div className="impersonation-search">
                <input
                  className="form-control"
                  id="impUserSearch"
                  type="search"
                  value={userSearch}
                  onChange={(e) => setUserSearch(e.target.value)}
                  placeholder="Search name, email, or role"
                />
              </div>
            </div>
          </div>

          {selectedCid ? (
            <form
              className="impersonation-start-form"
              onSubmit={(e) => {
                e.preventDefault();
                if (!targetUserId || reason.trim().length < 10) {
                  addToast('Select a target user and enter a reason (10–1000 chars).', 'error');
                  return;
                }
                setConfirmOpen(true);
              }}
            >
              <div className="form-group">
                <label className="form-label" htmlFor="impTargetUser">User account</label>
                <select
                  className="form-control"
                  id="impTargetUser"
                  value={targetUserId}
                  onChange={(e) => setTargetUserId(e.target.value)}
                  required
                >
                  <option value="">Choose a user</option>
                  {users.map((u) => (
                    <option key={u.id} value={u.id}>
                      {u.name} · {(u.effective_role_key || u.role).replace('_', ' ')} · {u.email}
                    </option>
                  ))}
                </select>
                {users.length === 0 && <small className="muted-cell">No active eligible users found.</small>}
              </div>

              <div className="form-group">
                <label className="form-label" htmlFor="impReason">Support reason <span className="required-mark">Required</span></label>
                <textarea
                  className="form-control impersonation-reason-input"
                  id="impReason"
                  rows={4}
                  minLength={10}
                  maxLength={1000}
                  required
                  value={reason}
                  onChange={(e) => setReason(e.target.value)}
                  placeholder="Describe the support issue and why access is needed (10–1000 characters)."
                />
                <small className="muted-cell">This reason is included in the permanent session history.</small>
              </div>

              <div className="impersonation-notice">
                <ShieldAlert size={16} />
                <p>
                  Access automatically expires based on the limit configured in <Link to="/saas/security-settings">Security Settings</Link>.
                  Account, permission, billing, and security changes are blocked.
                </p>
              </div>

              <button className="btn-primary" type="submit">
                <UserRoundCog size={14} /><span>Review &amp; start session</span>
              </button>
            </form>
          ) : (
            <div className="empty-state">Choose an organization to view its eligible users.</div>
          )}
        </section>

        <section className="panel card impersonation-guidance">
          <div className="panel-header">
            <div>
              <h2 className="panel-title">Secure support access</h2>
              <p className="panel-caption">The original administrator identity remains attached to every audited action.</p>
            </div>
          </div>
          <ul className="impersonation-checklist">
            <li><Building2 size={16} /><span>Tenant-scoped access to one organization</span></li>
            <li><Clock3 size={16} /><span>Automatic expiration with manual exit at any time</span></li>
            <li><FileClock size={16} /><span>Session and request-level audit history</span></li>
            <li><LockKeyhole size={16} /><span>No password access or sensitive account changes</span></li>
          </ul>
          <Link className="btn-secondary" to="/saas/security-settings">
            <Settings2 size={14} /> Configure session limit
          </Link>
        </section>
      </div>

      <section className="panel card impersonation-history-card">
        <div className="panel-header">
          <div>
            <h2 className="panel-title">Impersonation history</h2>
            <p className="panel-caption">Search previous sessions by user, organization, reason, or administrator.</p>
          </div>
          <span className="badge-pill">{history.length} records</span>
        </div>

        <div className="saas-toolbar impersonation-history-filters" style={{ marginBottom: 14 }}>
          <input className="form-control" type="search" value={historyQ} onChange={(e) => setHistoryQ(e.target.value)} placeholder="Search history" />
          <select className="form-control" value={historyCid} onChange={(e) => setHistoryCid(e.target.value)}>
            <option value="">All organizations</option>
            {companies.map((c) => <option key={c.id} value={c.id}>{c.name}</option>)}
          </select>
          <select className="form-control" value={historyRole} onChange={(e) => setHistoryRole(e.target.value)}>
            <option value="">All roles</option>
            <option value="company_admin">Company Admin</option>
            <option value="technician">Technician</option>
            <option value="user">User</option>
          </select>
          <button
            type="button"
            className="btn-secondary"
            onClick={() => { setHistoryQ(''); setHistoryCid(''); setHistoryRole(''); }}
          >
            <Filter size={13} /> Clear
          </button>
        </div>

        <div className="table-responsive">
          <table className="data-table impersonation-history-table">
            <thead>
              <tr>
                <th>Target user</th>
                <th>Organization</th>
                <th>Reason</th>
                <th>Started</th>
                <th>Ended</th>
                <th>Duration</th>
                <th>State</th>
              </tr>
            </thead>
            <tbody>
              {history.length === 0 ? (
                <tr><td colSpan={7} className="empty-state">No impersonation sessions match these filters.</td></tr>
              ) : (
                history.map((row) => (
                  <tr key={row.id}>
                    <td>
                      <strong>{row.target_user_name}</strong>
                      <div className="muted-cell">{row.target_user_email} &middot; {(row.target_role || '').replace('_', ' ')}</div>
                      <div className="muted-cell">By {row.super_admin_name}</div>
                    </td>
                    <td>{row.company_name}</td>
                    <td className="reason-cell">{row.reason}</td>
                    <td>{formatDateTime(row.started_at)}</td>
                    <td>{row.ended_at ? formatDateTime(row.ended_at) : '—'}</td>
                    <td>{formatDuration(row.duration_seconds)}</td>
                    <td>
                      <span className={`badge-pill ${row.ended_at ? 'status-resolved' : 'status-pending'}`}>
                        {row.ended_at ? (row.end_reason || 'Ended') : 'Active'}
                      </span>
                    </td>
                  </tr>
                ))
              )}
            </tbody>
          </table>
        </div>
      </section>

      <ConfirmModal
        open={confirmOpen}
        title="Confirm impersonation"
        message="Start a temporary support session as this user? Your actions will be recorded and sensitive settings will be unavailable."
        confirmLabel="Start Impersonation"
        danger={false}
        busy={starting}
        onCancel={() => setConfirmOpen(false)}
        onConfirm={handleStart}
      />
    </SaasLayout>
  );
}

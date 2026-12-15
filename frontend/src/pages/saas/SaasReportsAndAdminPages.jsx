import React, { useCallback, useEffect, useMemo, useState } from 'react';
import { Check, DatabaseBackup, Download, HelpCircle, Lock, Mail, Plus, Settings2, Trash2 } from 'lucide-react';
import { apiDelete, apiGet, apiPost } from '../../api/client';
import { useAuth } from '../../context/AuthContext';
import SaasLayout from '../../components/SaasLayout';
import ChartBox from '../../components/ChartBox';
import { formatDateTime, formatINR } from '../../utils/format';

export function SaasReportsPage({ mode = 'analytics' }) {
  const { addToast } = useAuth();
  const [data, setData] = useState(null);

  useEffect(() => {
    apiGet('/api/saas/analytics').then(setData).catch((e) => addToast(e.message, 'error'));
  }, [addToast]);

  const cross = data?.cross || {};
  const rev = data?.rev || {};
  const users = data?.users || [];
  const ai = data?.ai_report || {};
  const orgRows = cross.org_rows || cross.organizations || [];

  const titleMap = {
    analytics: 'Platform Analytics',
    'org-reports': 'Organization Reports',
    'user-reports': 'User Activity Reports',
    'ticket-reports': 'Ticket Analytics',
    'ai-reports': 'AI Performance Reports',
  };

  const chartData = useMemo(() => {
    const labels = orgRows.map((o) => o.name || o.company_name).slice(0, 8);
    const values = orgRows.map((o) => o.tickets_total ?? o.ticket_count ?? 0).slice(0, 8);
    return {
      labels: labels.length ? labels : ['Platform'],
      datasets: [{ label: 'Tickets per Organization', data: values.length ? values : [cross.total_tickets || 0], backgroundColor: '#5268e8', borderRadius: 6 }],
    };
  }, [orgRows, cross.total_tickets]);

  return (
    <SaasLayout breadcrumb={titleMap[mode] || 'Analytics'}>
      <div className="page-header">
        <div>
          <p className="eyebrow">Analytics &amp; Reports</p>
          <h1 className="page-title">{titleMap[mode] || 'Platform Analytics'}</h1>
        </div>
      </div>

      {data && (
        <>
          <div className="stats-grid" style={{ marginBottom: 16 }}>
            <div className="stat-card"><span className="stat-label">Platform Tickets</span><span className="stat-value">{cross.total_tickets ?? 0}</span></div>
            <div className="stat-card"><span className="stat-label">Open / Resolved</span><span className="stat-value">{cross.open_tickets ?? 0} / {cross.resolved_tickets ?? 0}</span></div>
            <div className="stat-card"><span className="stat-label">Collected Revenue</span><span className="stat-value">{formatINR(rev.collected_revenue || 0)}</span></div>
            <div className="stat-card"><span className="stat-label">Total Accounts</span><span className="stat-value">{users.length}</span></div>
          </div>

          <section className="card panel" style={{ marginBottom: 16 }}>
            <h2 className="panel-title" style={{ marginBottom: 12 }}>Organization Comparison</h2>
            <ChartBox type="bar" data={chartData} height={240} />
          </section>

          {mode === 'user-reports' && (
            <section className="card saas-table-card">
              <h2 className="panel-title" style={{ marginBottom: 10 }}>Registered User Summary ({users.length})</h2>
              <div className="table-responsive">
                <table className="data-table">
                  <thead><tr><th>Name</th><th>Email</th><th>Organization</th><th>Role</th><th>Status</th></tr></thead>
                  <tbody>
                    {users.map((u) => (
                      <tr key={u.id}>
                        <td><strong>{u.name}</strong></td><td>{u.email}</td><td>{u.company_name || 'Platform'}</td><td>{u.role}</td><td>{u.status || 'active'}</td>
                      </tr>
                    ))}
                  </tbody>
                </table>
              </div>
            </section>
          )}

          {mode === 'ai-reports' && (
            <section className="card panel">
              <h2 className="panel-title" style={{ marginBottom: 10 }}>ML Classification &amp; Chatbot Metrics</h2>
              <pre style={{ fontSize: 12, margin: 0 }}>{JSON.stringify(ai, null, 2)}</pre>
            </section>
          )}

          {mode !== 'user-reports' && mode !== 'ai-reports' && orgRows.length > 0 && (
            <section className="card saas-table-card">
              <h2 className="panel-title" style={{ marginBottom: 10 }}>Organization Usage Matrix</h2>
              <div className="table-responsive">
                <table className="data-table">
                  <thead><tr><th>Organization</th><th>Users</th><th>Tickets</th><th>Plan</th><th>Status</th></tr></thead>
                  <tbody>
                    {orgRows.map((o, idx) => (
                      <tr key={o.id || idx}>
                        <td><strong>{o.name || o.company_name}</strong></td>
                        <td>{o.users_count ?? o.user_count ?? 0}</td>
                        <td>{o.tickets_total ?? o.ticket_count ?? 0}</td>
                        <td>{o.plan_name || 'Starter'}</td>
                        <td>{o.status || 'active'}</td>
                      </tr>
                    ))}
                  </tbody>
                </table>
              </div>
            </section>
          )}
        </>
      )}
    </SaasLayout>
  );
}

export function SaasSettingsPage() {
  const { addToast } = useAuth();
  const [form, setForm] = useState({ platform_name: 'SmartDesk AI', support_email: '', default_currency: 'INR', timezone: 'Asia/Kolkata', logo_url: '', maintenance_mode: false });

  useEffect(() => {
    apiGet('/api/saas/settings').then((r) => r.settings && setForm(r.settings)).catch((e) => addToast(e.message, 'error'));
  }, [addToast]);

  const handleSave = async (e) => {
    e.preventDefault();
    const res = await apiPost('/api/saas/settings', form);
    addToast(res.message || 'Settings saved.', 'success');
  };

  return (
    <SaasLayout breadcrumb="General Settings">
      <div className="page-header"><div><p className="eyebrow">Administration</p><h1 className="page-title">General Settings</h1></div></div>
      <section className="card saas-form-card" style={{ maxWidth: 640 }}>
        <form onSubmit={handleSave}>
          <div className="form-group"><label className="form-label">Platform Name</label><input className="form-control" value={form.platform_name} onChange={(e) => setForm((p) => ({ ...p, platform_name: e.target.value }))} /></div>
          <div className="form-group"><label className="form-label">Support Email</label><input type="email" className="form-control" value={form.support_email} onChange={(e) => setForm((p) => ({ ...p, support_email: e.target.value }))} /></div>
          <div className="form-grid">
            <div className="form-group"><label className="form-label">Default Currency</label><input className="form-control" value="INR (₹)" readOnly disabled /></div>
            <div className="form-group"><label className="form-label">Timezone</label><input className="form-control" value={form.timezone} onChange={(e) => setForm((p) => ({ ...p, timezone: e.target.value }))} /></div>
          </div>
          <div className="form-group"><label className="form-label">Logo URL (Optional)</label><input className="form-control" value={form.logo_url} onChange={(e) => setForm((p) => ({ ...p, logo_url: e.target.value }))} /></div>
          <label className="check-row"><input type="checkbox" checked={Boolean(form.maintenance_mode)} onChange={(e) => setForm((p) => ({ ...p, maintenance_mode: e.target.checked }))} /> Enable Platform Maintenance Banner</label>
          <button type="submit" className="btn-primary"><Settings2 size={14} /> Save General Settings</button>
        </form>
      </section>
    </SaasLayout>
  );
}

export function SaasEmailSettingsPage() {
  const { addToast } = useAuth();
  const [cfg, setCfg] = useState(null);

  useEffect(() => {
    apiGet('/api/saas/email-settings').then((r) => setCfg(r.email_cfg)).catch((e) => addToast(e.message, 'error'));
  }, [addToast]);

  const handleSave = async (e) => {
    e.preventDefault();
    const res = await apiPost('/api/saas/email-settings', cfg);
    addToast(res.message || 'Email configuration saved.', 'success');
  };

  return (
    <SaasLayout breadcrumb="Email Configuration">
      <div className="page-header"><div><p className="eyebrow">Administration</p><h1 className="page-title">Email Templates &amp; Configuration</h1></div></div>
      {cfg && (
        <section className="card saas-form-card" style={{ maxWidth: 720 }}>
          <form onSubmit={handleSave}>
            {Object.entries(cfg).map(([k, v]) => (
              <div className="form-group" key={k}>
                <label className="form-label">{k.replace(/_/g, ' ')}</label>
                {k.endsWith('_body') ? (
                  <textarea className="form-control" rows={2} value={v || ''} onChange={(e) => setCfg((p) => ({ ...p, [k]: e.target.value }))} />
                ) : (
                  <input className="form-control" value={v || ''} onChange={(e) => setCfg((p) => ({ ...p, [k]: e.target.value }))} />
                )}
              </div>
            ))}
            <button type="submit" className="btn-primary"><Mail size={14} /> Save Email Templates</button>
          </form>
        </section>
      )}
    </SaasLayout>
  );
}

export function SaasSecuritySettingsPage() {
  const { addToast } = useAuth();
  const [policy, setPolicy] = useState(null);

  useEffect(() => {
    apiGet('/api/saas/security-settings').then((r) => setPolicy(r.policy)).catch((e) => addToast(e.message, 'error'));
  }, [addToast]);

  const handleSave = async (e) => {
    e.preventDefault();
    const res = await apiPost('/api/saas/security-settings', policy);
    addToast(res.message || 'Security settings saved.', 'success');
  };

  return (
    <SaasLayout breadcrumb="Security Settings">
      <div className="page-header"><div><p className="eyebrow">Administration</p><h1 className="page-title">Security &amp; Session Policy</h1></div></div>
      {policy && (
        <section className="card saas-form-card" style={{ maxWidth: 680 }}>
          <form onSubmit={handleSave}>
            <div className="form-grid">
              <div className="form-group"><label className="form-label">Min Password Length</label><input type="number" min={6} max={32} className="form-control" value={policy.min_password_length} onChange={(e) => setPolicy((p) => ({ ...p, min_password_length: Number(e.target.value) }))} /></div>
              <div className="form-group"><label className="form-label">Session Timeout (mins)</label><input type="number" min={15} className="form-control" value={policy.session_timeout_minutes} onChange={(e) => setPolicy((p) => ({ ...p, session_timeout_minutes: Number(e.target.value) }))} /></div>
              <div className="form-group"><label className="form-label">Impersonation Timeout (mins)</label><input type="number" min={5} max={240} className="form-control" value={policy.impersonation_timeout_minutes} onChange={(e) => setPolicy((p) => ({ ...p, impersonation_timeout_minutes: Number(e.target.value) }))} /></div>
              <div className="form-group"><label className="form-label">Max Login Attempts</label><input type="number" min={3} className="form-control" value={policy.max_login_attempts} onChange={(e) => setPolicy((p) => ({ ...p, max_login_attempts: Number(e.target.value) }))} /></div>
            </div>
            <label className="check-row"><input type="checkbox" checked={Boolean(policy.require_number)} onChange={(e) => setPolicy((p) => ({ ...p, require_number: e.target.checked }))} /> Require Number in Passwords</label>
            <label className="check-row"><input type="checkbox" checked={Boolean(policy.require_special)} onChange={(e) => setPolicy((p) => ({ ...p, require_special: e.target.checked }))} /> Require Special Character</label>
            <label className="check-row"><input type="checkbox" checked={Boolean(policy.enforce_domain_signup)} onChange={(e) => setPolicy((p) => ({ ...p, enforce_domain_signup: e.target.checked }))} /> Enforce Company Domain on Public Signup</label>
            <label className="check-row"><input type="checkbox" checked={Boolean(policy.maintenance_mode)} onChange={(e) => setPolicy((p) => ({ ...p, maintenance_mode: e.target.checked }))} /> Platform Maintenance Mode</label>
            <button type="submit" className="btn-primary"><Lock size={14} /> Save Security Policy</button>
          </form>
        </section>
      )}
    </SaasLayout>
  );
}

export function SaasBackupsPage() {
  const { addToast } = useAuth();
  const [backups, setBackups] = useState([]);
  const [retentionDays, setRetentionDays] = useState('30');

  const loadBackups = useCallback(() => {
    apiGet('/api/saas/backups').then((r) => {
      setBackups(r.backups || []);
      setRetentionDays(String(r.retention_days || '30'));
    }).catch((e) => addToast(e.message, 'error'));
  }, [addToast]);

  useEffect(() => { loadBackups(); }, [loadBackups]);

  return (
    <SaasLayout breadcrumb="Backup & Data">
      <div className="page-header">
        <div><p className="eyebrow">Administration</p><h1 className="page-title">Backup &amp; Data Export</h1></div>
        <button
          type="button"
          className="btn-primary"
          onClick={async () => {
            const res = await apiPost('/api/saas/backups', {});
            addToast(res.message || 'Snapshot created.', 'success');
            setBackups(res.backups || []);
          }}
        >
          <DatabaseBackup size={14} /> Create Backup Snapshot
        </button>
      </div>

      <div className="saas-two-col">
        <div style={{ display: 'flex', flexDirection: 'column', gap: 14 }}>
          <section className="card panel">
            <h2 className="panel-title" style={{ marginBottom: 10 }}>Retention Policy</h2>
            <form
              onSubmit={async (e) => {
                e.preventDefault();
                const res = await apiPost('/api/saas/backups', { action: 'retention', retention_days: retentionDays });
                addToast(res.message || 'Retention policy updated.', 'success');
              }}
            >
              <div className="form-group">
                <label className="form-label">Retention Window (Days)</label>
                <input type="number" min={1} className="form-control" value={retentionDays} onChange={(e) => setRetentionDays(e.target.value)} />
              </div>
              <button type="submit" className="btn-secondary"><Check size={13} /> Save Retention</button>
            </form>
          </section>

          <section className="card panel">
            <h2 className="panel-title" style={{ marginBottom: 10 }}>Export Datasets (CSV)</h2>
            <div style={{ display: 'flex', flexDirection: 'column', gap: 8 }}>
              {['companies', 'users', 'tickets', 'billing', 'audit_logs'].map((ds) => (
                <a key={ds} href={`/saas/export/${ds}`} className="btn-secondary">
                  <Download size={13} /> Export {ds.replace('_', ' ')} CSV
                </a>
              ))}
            </div>
          </section>
        </div>

        <section className="card saas-table-card">
          <h2 className="panel-title" style={{ marginBottom: 10 }}>Database Snapshots ({backups.length})</h2>
          <div className="table-responsive">
            <table className="data-table">
              <thead><tr><th>Filename</th><th>Size</th><th>Created</th><th>Actions</th></tr></thead>
              <tbody>
                {backups.length === 0 ? (
                  <tr><td colSpan={4} className="empty-state">No backup snapshots generated yet.</td></tr>
                ) : (
                  backups.map((b) => (
                    <tr key={b.name}>
                      <td><strong>{b.name}</strong></td>
                      <td>{b.size_kb} KB</td>
                      <td>{formatDateTime(b.created_at)}</td>
                      <td>
                        <div className="action-inline">
                          <a href={`/saas/backups/download/${encodeURIComponent(b.name)}`} className="btn-secondary btn-sm"><Download size={12} /> Download</a>
                          <button
                            type="button"
                            className="btn-danger-sm"
                            onClick={async () => {
                              await apiDelete(`/api/saas/backups/${encodeURIComponent(b.name)}`);
                              addToast('Backup deleted.', 'success');
                              loadBackups();
                            }}
                          >
                            <Trash2 size={12} />
                          </button>
                        </div>
                      </td>
                    </tr>
                  ))
                )}
              </tbody>
            </table>
          </div>
        </section>
      </div>
    </SaasLayout>
  );
}

export function SaasHelpSupportPage() {
  const { addToast } = useAuth();
  const [cfg, setCfg] = useState({ support_phone: '', support_hours: '', docs_url: '', faqs: [] });
  const [q, setQ] = useState('');
  const [a, setA] = useState('');

  useEffect(() => {
    apiGet('/api/saas/help-support').then((r) => r.help_cfg && setCfg(r.help_cfg)).catch((e) => addToast(e.message, 'error'));
  }, [addToast]);

  return (
    <SaasLayout breadcrumb="Help & Support">
      <div className="page-header"><div><p className="eyebrow">Administration</p><h1 className="page-title">Help &amp; Support Settings</h1></div></div>
      <div className="saas-two-col">
        <section className="card panel">
          <h2 className="panel-title" style={{ marginBottom: 10 }}><HelpCircle size={14} style={{ marginRight: 6 }} />Support Desk Info</h2>
          <form
            onSubmit={async (e) => {
              e.preventDefault();
              const res = await apiPost('/api/saas/help-support', { action: 'contact', support_phone: cfg.support_phone, support_hours: cfg.support_hours, docs_url: cfg.docs_url });
              addToast(res.message || 'Saved.', 'success');
            }}
          >
            <div className="form-group"><label className="form-label">Support Phone</label><input className="form-control" value={cfg.support_phone || ''} onChange={(e) => setCfg((p) => ({ ...p, support_phone: e.target.value }))} /></div>
            <div className="form-group"><label className="form-label">Support Hours</label><input className="form-control" value={cfg.support_hours || ''} onChange={(e) => setCfg((p) => ({ ...p, support_hours: e.target.value }))} /></div>
            <div className="form-group"><label className="form-label">Docs URL</label><input className="form-control" value={cfg.docs_url || ''} onChange={(e) => setCfg((p) => ({ ...p, docs_url: e.target.value }))} /></div>
            <button type="submit" className="btn-primary">Save Contact Info</button>
          </form>

          <hr className="form-divider" />
          <h3 className="section-subtitle">Add FAQ Entry</h3>
          <form
            onSubmit={async (e) => {
              e.preventDefault();
              const res = await apiPost('/api/saas/help-support', { action: 'add_faq', question: q, answer: a });
              setCfg(res.help_cfg);
              setQ(''); setA('');
              addToast('FAQ added.', 'success');
            }}
          >
            <div className="form-group"><label className="form-label">Question</label><input className="form-control" value={q} onChange={(e) => setQ(e.target.value)} required /></div>
            <div className="form-group"><label className="form-label">Answer</label><textarea className="form-control" rows={2} value={a} onChange={(e) => setA(e.target.value)} required /></div>
            <button type="submit" className="btn-secondary"><Plus size={13} /> Add FAQ</button>
          </form>
        </section>

        <section className="card panel">
          <h2 className="panel-title" style={{ marginBottom: 10 }}>Published FAQs</h2>
          {(cfg.faqs || []).map((f, idx) => (
            <div className="organization-row" key={idx} style={{ justifyContent: 'space-between' }}>
              <div><strong>{f.q}</strong><div className="muted-cell">{f.a}</div></div>
              <button
                type="button"
                className="btn-danger-sm"
                onClick={async () => {
                  const res = await apiPost('/api/saas/help-support', { action: 'delete_faq', faq_index: idx });
                  setCfg(res.help_cfg);
                  addToast('FAQ removed.', 'success');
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

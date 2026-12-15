import React, { useCallback, useEffect, useMemo, useState } from 'react';
import { Link, useParams } from 'react-router-dom';
import { ArrowLeft, Check, Plus, SlidersHorizontal } from 'lucide-react';
import { apiGet, apiPost } from '../../api/client';
import { useAuth } from '../../context/AuthContext';
import SaasLayout from '../../components/SaasLayout';

const CONFIG_SECTIONS = [
  { key: 'ticket_management', label: 'Ticket Management' },
  { key: 'ai_chatbot', label: 'AI & Chatbot' },
  { key: 'technician_team', label: 'Technician & Teams' },
  { key: 'sla_escalation', label: 'SLA & Escalation' },
  { key: 'email_notifications', label: 'Email & Alerts' },
  { key: 'file_attachments', label: 'File Attachments' },
  { key: 'security_organization', label: 'Security & Organization' },
];

export function SaasPlatformConfigPage() {
  const { addToast } = useAuth();
  const [data, setData] = useState(null);
  const [selectedCid, setSelectedCid] = useState('');
  const [tab, setTab] = useState('catalogue');
  const [section, setSection] = useState('ticket_management');
  const [search, setSearch] = useState('');
  const [catFilter, setCatFilter] = useState('all');
  const [orgToggles, setOrgToggles] = useState({});
  const [cfgState, setCfgState] = useState({});
  const [newFeat, setNewFeat] = useState({ feature_key: '', name: '', category: 'Ticketing', description: '', is_enabled: true });

  const loadConfig = useCallback(async (cidOverride) => {
    const cidParam = cidOverride ?? selectedCid;
    const qs = cidParam ? `?company_id=${cidParam}` : '';
    try {
      const res = await apiGet(`/api/saas/platform-config${qs}`);
      setData(res);
      if (!selectedCid && res.selected_org?.id) setSelectedCid(String(res.selected_org.id));
      const tMap = {};
      Object.entries(res.selected_org_matrix || {}).forEach(([k, v]) => {
        tMap[k] = Boolean(v.override_enabled);
      });
      setOrgToggles(tMap);
      setCfgState(res.cfg || {});
    } catch (err) {
      addToast(err.message || 'Unable to load feature configuration.', 'error');
    }
  }, [selectedCid, addToast]);

  useEffect(() => {
    loadConfig();
  }, [loadConfig]);

  const filteredFeatures = useMemo(() => {
    const q = search.trim().toLowerCase();
    return (data?.features || []).filter((f) => {
      if (catFilter !== 'all' && f.category !== catFilter) return false;
      if (!q) return true;
      return (f.name || '').toLowerCase().includes(q) || (f.feature_key || '').toLowerCase().includes(q);
    });
  }, [data?.features, search, catFilter]);

  const toggleFeature = async (fkey, mode) => {
    try {
      const res = await apiPost(`/api/saas/features/${fkey}/toggle`, { mode });
      addToast(res.message || 'Feature updated.', 'success');
      loadConfig();
    } catch (err) {
      addToast(err.message || 'Could not toggle feature.', 'error');
    }
  };

  const handleSaveOrgMatrix = async (e) => {
    e.preventDefault();
    try {
      const res = await apiPost('/api/saas/platform-config', {
        action: 'org_features',
        company_id: selectedCid,
        features: orgToggles,
      });
      addToast(res.message || 'Organization feature access updated.', 'success');
      loadConfig(selectedCid);
    } catch (err) {
      addToast(err.message || 'Failed to save org feature matrix.', 'error');
    }
  };

  const handleSaveSection = async (e) => {
    e.preventDefault();
    try {
      const res = await apiPost('/api/saas/platform-config', {
        action: 'config_section',
        section,
        config: cfgState[section] || {},
      });
      addToast(res.message || 'Configuration saved.', 'success');
      loadConfig();
    } catch (err) {
      addToast(err.message || 'Could not save section configuration.', 'error');
    }
  };

  const handleCreateFeature = async (e) => {
    e.preventDefault();
    try {
      const res = await apiPost('/api/saas/platform-config', { action: 'create_feature', ...newFeat });
      addToast(res.message || 'Feature saved.', 'success');
      setNewFeat({ feature_key: '', name: '', category: 'Ticketing', description: '', is_enabled: true });
      loadConfig();
    } catch (err) {
      addToast(err.message || 'Could not add feature.', 'error');
    }
  };

  const updateCfgField = (secKey, field, val) => {
    setCfgState((prev) => ({
      ...prev,
      [secKey]: { ...(prev[secKey] || {}), [field]: val },
    }));
  };

  const summary = data?.summary || {};
  const currentSecCfg = cfgState[section] || {};

  return (
    <SaasLayout breadcrumb="Features & Config" searchQuery={search} onSearchChange={setSearch}>
      <div className="page-header">
        <div>
          <p className="eyebrow">Platform Governance</p>
          <h1 className="page-title">Feature Management &amp; Configuration</h1>
          <p className="page-subtitle">Control feature rollouts, maintenance locks, plan gating, and global operational defaults.</p>
        </div>
      </div>

      <div className="stats-grid" style={{ marginBottom: 16 }}>
        <div className="stat-card"><span className="stat-label">Total Features</span><span className="stat-value">{summary.total ?? 0}</span></div>
        <div className="stat-card"><span className="stat-label">Enabled</span><span className="stat-value">{summary.enabled ?? 0}</span></div>
        <div className="stat-card"><span className="stat-label">Maintenance Mode</span><span className="stat-value">{summary.maintenance ?? 0}</span></div>
        <div className="stat-card"><span className="stat-label">Total Feature Calls</span><span className="stat-value">{summary.total_usage ?? 0}</span></div>
      </div>

      <div className="saas-toolbar">
        <button type="button" className={tab === 'catalogue' ? 'btn-primary' : 'btn-secondary'} onClick={() => setTab('catalogue')}>Feature Catalogue</button>
        <button type="button" className={tab === 'org-access' ? 'btn-primary' : 'btn-secondary'} onClick={() => setTab('org-access')}>Organization Feature Access</button>
        <button type="button" className={tab === 'configuration' ? 'btn-primary' : 'btn-secondary'} onClick={() => setTab('configuration')}><SlidersHorizontal size={13} /> Configuration Domains</button>
      </div>

      {tab === 'catalogue' && (
        <div style={{ display: 'flex', flexDirection: 'column', gap: 16 }}>
          <div className="saas-toolbar">
            <input type="search" className="form-control search-flex" placeholder="Search feature name or key..." value={search} onChange={(e) => setSearch(e.target.value)} />
            <select className="form-control" value={catFilter} onChange={(e) => setCatFilter(e.target.value)}>
              <option value="all">All Categories</option>
              {(data?.categories || []).map((c) => <option key={c} value={c}>{c}</option>)}
            </select>
          </div>

          <section className="card saas-table-card">
            <div className="table-responsive">
              <table className="data-table">
                <thead>
                  <tr><th>Feature</th><th>Category</th><th>Plan / Rollout</th><th>Usage</th><th>Status</th><th>Controls</th></tr>
                </thead>
                <tbody>
                  {filteredFeatures.map((f) => (
                    <tr key={f.feature_key}>
                      <td>
                        <strong>{f.name}</strong>
                        <div className="muted-cell"><code>{f.feature_key}</code> &bull; {f.description}</div>
                      </td>
                      <td><span className="badge-pill">{f.category}</span></td>
                      <td>{f.allowed_plans || 'All Plans'} ({f.rollout_mode || 'all'})</td>
                      <td><strong>{f.usage_count || 0}</strong></td>
                      <td>
                        {f.maintenance_mode ? (
                          <span className="badge-pill status-pending">Maintenance</span>
                        ) : f.is_enabled ? (
                          <span className="badge-pill status-resolved">Enabled</span>
                        ) : (
                          <span className="badge-pill status-open">Disabled</span>
                        )}
                      </td>
                      <td>
                        <div className="action-inline">
                          <button type="button" className="btn-secondary btn-sm" onClick={() => toggleFeature(f.feature_key, 'global')}>
                            {f.is_enabled ? 'Disable' : 'Enable'}
                          </button>
                          <button type="button" className="btn-secondary btn-sm" onClick={() => toggleFeature(f.feature_key, 'maintenance')}>
                            {f.maintenance_mode ? 'End Maint' : 'Maintenance'}
                          </button>
                          <Link to={`/saas/features/${f.feature_key}`} className="btn-secondary btn-sm">Configure</Link>
                        </div>
                      </td>
                    </tr>
                  ))}
                </tbody>
              </table>
            </div>
          </section>

          <section className="card saas-form-card">
            <h2 className="panel-title" style={{ marginBottom: 12 }}>Register Custom Feature Flag</h2>
            <form onSubmit={handleCreateFeature} className="form-grid">
              <div className="form-group">
                <label className="form-label">Feature Key</label>
                <input className="form-control" value={newFeat.feature_key} onChange={(e) => setNewFeat((p) => ({ ...p, feature_key: e.target.value }))} required placeholder="e.g., custom_sla_alerts" />
              </div>
              <div className="form-group">
                <label className="form-label">Display Name</label>
                <input className="form-control" value={newFeat.name} onChange={(e) => setNewFeat((p) => ({ ...p, name: e.target.value }))} required />
              </div>
              <div className="form-group">
                <label className="form-label">Category</label>
                <select className="form-control" value={newFeat.category} onChange={(e) => setNewFeat((p) => ({ ...p, category: e.target.value }))}>
                  {(data?.categories || ['Ticketing']).map((c) => <option key={c} value={c}>{c}</option>)}
                </select>
              </div>
              <div className="form-group">
                <label className="form-label">Description</label>
                <input className="form-control" value={newFeat.description} onChange={(e) => setNewFeat((p) => ({ ...p, description: e.target.value }))} />
              </div>
              <div>
                <button type="submit" className="btn-primary"><Plus size={14} /> Add Feature Flag</button>
              </div>
            </form>
          </section>
        </div>
      )}

      {tab === 'org-access' && (
        <section className="card saas-table-card">
          <div className="panel-header" style={{ flexWrap: 'wrap' }}>
            <div>
              <h2 className="panel-title">Organization Feature Overrides</h2>
              <p className="panel-caption">Enable or restrict features for a specific tenant workspace.</p>
            </div>
            <select
              className="form-control"
              style={{ maxWidth: 260 }}
              value={selectedCid}
              onChange={(e) => {
                setSelectedCid(e.target.value);
                loadConfig(e.target.value);
              }}
            >
              {(data?.companies || []).map((c) => <option key={c.id} value={c.id}>{c.name} ({c.plan_name})</option>)}
            </select>
          </div>
          <form onSubmit={handleSaveOrgMatrix}>
            <div className="table-responsive">
              <table className="data-table">
                <thead><tr><th>Feature</th><th>Override Allowed</th><th>Effective Status</th><th>Usage</th></tr></thead>
                <tbody>
                  {(data?.features || []).map((f) => {
                    const st = data?.selected_org_matrix?.[f.feature_key] || {};
                    return (
                      <tr key={f.feature_key}>
                        <td><strong>{f.name}</strong><div className="muted-cell">{f.category}</div></td>
                        <td>
                          <input
                            type="checkbox"
                            checked={Boolean(orgToggles[f.feature_key])}
                            onChange={(e) => setOrgToggles((prev) => ({ ...prev, [f.feature_key]: e.target.checked }))}
                          />
                        </td>
                        <td>
                          <span className={`badge-pill ${st.effective_allowed ? 'status-resolved' : 'status-open'}`}>
                            {st.effective_allowed ? 'Allowed' : st.reason || 'Blocked'}
                          </span>
                        </td>
                        <td>{st.usage_count || 0}</td>
                      </tr>
                    );
                  })}
                </tbody>
              </table>
            </div>
            <div style={{ marginTop: 14 }}>
              <button type="submit" className="btn-primary"><Check size={14} /> Save Organization Features</button>
            </div>
          </form>
        </section>
      )}

      {tab === 'configuration' && (
        <div className="saas-two-col">
          <section className="card panel">
            <h2 className="panel-title" style={{ marginBottom: 10 }}>Configuration Domains</h2>
            <div style={{ display: 'flex', flexDirection: 'column', gap: 6 }}>
              {CONFIG_SECTIONS.map((s) => (
                <button
                  key={s.key}
                  type="button"
                  className={section === s.key ? 'btn-primary' : 'btn-secondary'}
                  style={{ justifyContent: 'flex-start' }}
                  onClick={() => setSection(s.key)}
                >
                  {s.label}
                </button>
              ))}
            </div>
          </section>

          <section className="card panel">
            <h2 className="panel-title" style={{ marginBottom: 12 }}>
              {CONFIG_SECTIONS.find((s) => s.key === section)?.label} Settings
            </h2>
            <form onSubmit={handleSaveSection}>
              {Object.entries(currentSecCfg).map(([field, val]) => (
                <div className="form-group" key={field}>
                  {typeof val === 'boolean' ? (
                    <label className="check-row" style={{ marginBottom: 0 }}>
                      <input
                        type="checkbox"
                        checked={val}
                        onChange={(e) => updateCfgField(section, field, e.target.checked)}
                      />
                      <span>{field.replace(/_/g, ' ')}</span>
                    </label>
                  ) : (
                    <>
                      <label className="form-label">{field.replace(/_/g, ' ')}</label>
                      <input
                        className="form-control"
                        type={typeof val === 'number' ? 'number' : 'text'}
                        step="any"
                        value={val ?? ''}
                        onChange={(e) => updateCfgField(section, field, typeof val === 'number' ? Number(e.target.value) : e.target.value)}
                      />
                    </>
                  )}
                </div>
              ))}
              <button type="submit" className="btn-primary"><Check size={14} /> Save Section</button>
            </form>
          </section>
        </div>
      )}
    </SaasLayout>
  );
}

export function SaasFeatureDetailPage() {
  const { featureKey } = useParams();
  const { addToast } = useAuth();
  const [data, setData] = useState(null);
  const [name, setName] = useState('');
  const [category, setCategory] = useState('Ticketing');
  const [description, setDescription] = useState('');
  const [isEnabled, setIsEnabled] = useState(true);
  const [maintMode, setMaintMode] = useState(false);
  const [maintMsg, setMaintMsg] = useState('');
  const [rolloutMode, setRolloutMode] = useState('all');
  const [selectedPlans, setSelectedPlans] = useState([]);
  const [selectedOrgs, setSelectedOrgs] = useState([]);

  const loadDetail = useCallback(async () => {
    try {
      const res = await apiGet(`/api/saas/features/${featureKey}`);
      setData(res);
      setName(res.feature.name || '');
      setCategory(res.feature.category || 'Ticketing');
      setDescription(res.feature.description || '');
      setIsEnabled(Boolean(res.feature.is_enabled));
      setMaintMode(Boolean(res.feature.maintenance_mode));
      setMaintMsg(res.feature.maintenance_message || '');
      setRolloutMode(res.feature.rollout_mode || 'all');
      setSelectedPlans(res.selected_plans || []);
      setSelectedOrgs(res.selected_rollout_orgs || []);
    } catch (err) {
      addToast(err.message || 'Unable to load feature.', 'error');
    }
  }, [featureKey, addToast]);

  useEffect(() => {
    loadDetail();
  }, [loadDetail]);

  const handleSave = async (e) => {
    e.preventDefault();
    try {
      const res = await apiPost(`/api/saas/features/${featureKey}`, {
        action: 'update_feature',
        name,
        category,
        description,
        is_enabled: isEnabled,
        maintenance_mode: maintMode,
        maintenance_message: maintMsg,
        rollout_mode: rolloutMode,
        allowed_plans: selectedPlans,
        rollout_orgs: selectedOrgs,
      });
      addToast(res.message || 'Feature settings updated.', 'success');
      loadDetail();
    } catch (err) {
      addToast(err.message || 'Save failed.', 'error');
    }
  };

  const toggleOrgOverride = async (cid, nextEnabled) => {
    try {
      const res = await apiPost(`/api/saas/features/${featureKey}`, {
        action: 'org_override',
        company_id: cid,
        is_enabled: nextEnabled,
      });
      addToast(res.message || 'Override saved.', 'success');
      loadDetail();
    } catch (err) {
      addToast(err.message || 'Could not update override.', 'error');
    }
  };

  return (
    <SaasLayout breadcrumb={`Feature · ${featureKey}`}>
      <div className="page-header">
        <div>
          <p className="eyebrow">Feature Governance</p>
          <h1 className="page-title">{name || featureKey}</h1>
        </div>
        <Link to="/saas/platform-config" className="btn-secondary"><ArrowLeft size={14} /> Back to Features</Link>
      </div>

      {data && (
        <div className="saas-two-col">
          <section className="card panel">
            <h2 className="panel-title" style={{ marginBottom: 12 }}>Rollout &amp; Plan Policy</h2>
            <form onSubmit={handleSave}>
              <div className="form-group"><label className="form-label">Name</label><input className="form-control" value={name} onChange={(e) => setName(e.target.value)} required /></div>
              <div className="form-group">
                <label className="form-label">Category</label>
                <select className="form-control" value={category} onChange={(e) => setCategory(e.target.value)}>
                  {(data.categories || []).map((c) => <option key={c} value={c}>{c}</option>)}
                </select>
              </div>
              <div className="form-group"><label className="form-label">Description</label><textarea className="form-control" rows={2} value={description} onChange={(e) => setDescription(e.target.value)} /></div>
              <label className="check-row"><input type="checkbox" checked={isEnabled} onChange={(e) => setIsEnabled(e.target.checked)} /> Feature Globally Enabled</label>
              <label className="check-row"><input type="checkbox" checked={maintMode} onChange={(e) => setMaintMode(e.target.checked)} /> Maintenance Lock Active</label>
              <div className="form-group"><label className="form-label">Maintenance Message</label><input className="form-control" value={maintMsg} onChange={(e) => setMaintMsg(e.target.value)} /></div>
              <div className="form-group">
                <label className="form-label">Rollout Mode</label>
                <select className="form-control" value={rolloutMode} onChange={(e) => setRolloutMode(e.target.value)}>
                  <option value="all">All Eligible Organizations</option>
                  <option value="selected">Selected Organizations Only</option>
                </select>
              </div>
              <div className="form-group">
                <label className="form-label">Allowed Subscription Plans (Leave empty for all)</label>
                <div style={{ display: 'flex', flexWrap: 'wrap', gap: 10 }}>
                  {(data.plans || []).map((p) => {
                    const code = (p.code || '').toLowerCase();
                    const checked = selectedPlans.includes(code);
                    return (
                      <label key={p.id} style={{ display: 'inline-flex', alignItems: 'center', gap: 5, fontSize: 12 }}>
                        <input
                          type="checkbox"
                          checked={checked}
                          onChange={() =>
                            setSelectedPlans((prev) => (checked ? prev.filter((x) => x !== code) : [...prev, code]))
                          }
                        />
                        {p.name}
                      </label>
                    );
                  })}
                </div>
              </div>
              {rolloutMode === 'selected' && (
                <div className="form-group">
                  <label className="form-label">Target Rollout Organizations</label>
                  <div style={{ display: 'flex', flexWrap: 'wrap', gap: 10 }}>
                    {(data.companies || []).map((c) => {
                      const cidStr = String(c.id);
                      const checked = selectedOrgs.includes(cidStr);
                      return (
                        <label key={c.id} style={{ display: 'inline-flex', alignItems: 'center', gap: 5, fontSize: 12 }}>
                          <input
                            type="checkbox"
                            checked={checked}
                            onChange={() =>
                              setSelectedOrgs((prev) => (checked ? prev.filter((x) => x !== cidStr) : [...prev, cidStr]))
                            }
                          />
                          {c.name}
                        </label>
                      );
                    })}
                  </div>
                </div>
              )}
              <button type="submit" className="btn-primary"><Check size={14} /> Save Feature Policy</button>
            </form>
          </section>

          <section className="card panel">
            <h2 className="panel-title" style={{ marginBottom: 12 }}>Organization Access Matrix</h2>
            <div className="table-responsive">
              <table className="data-table">
                <thead><tr><th>Organization</th><th>Plan</th><th>Usage</th><th>Effective Status</th><th>Override</th></tr></thead>
                <tbody>
                  {(data.org_statuses || []).map((row) => (
                    <tr key={row.company.id}>
                      <td><strong>{row.company.name}</strong></td>
                      <td>{row.company.plan_name}</td>
                      <td>{row.usage_count}</td>
                      <td><span className={`badge-pill ${row.effective_allowed ? 'status-resolved' : 'status-open'}`}>{row.effective_allowed ? 'Allowed' : row.reason}</span></td>
                      <td>
                        <button
                          type="button"
                          className="btn-secondary btn-sm"
                          onClick={() => toggleOrgOverride(row.company.id, !row.override_enabled)}
                        >
                          {row.override_enabled ? 'Revoke' : 'Grant'}
                        </button>
                      </td>
                    </tr>
                  ))}
                </tbody>
              </table>
            </div>
          </section>
        </div>
      )}
    </SaasLayout>
  );
}

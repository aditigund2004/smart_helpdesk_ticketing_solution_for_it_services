import React, { useCallback, useEffect, useMemo, useState } from 'react';
import { Link, useNavigate, useParams } from 'react-router-dom';
import { ArrowLeft, Check, Copy, Plus, Trash2 } from 'lucide-react';
import { apiDelete, apiGet, apiPost, apiPut } from '../../api/client';
import { useAuth } from '../../context/AuthContext';
import SaasLayout from '../../components/SaasLayout';
import ConfirmModal from '../../components/ConfirmModal';
import { formatDateTime } from '../../utils/format';

export function SaasRolesPage() {
  const { addToast } = useAuth();
  const navigate = useNavigate();
  const [data, setData] = useState(null);
  const [search, setSearch] = useState('');
  const [name, setName] = useState('');
  const [baseRole, setBaseRole] = useState('technician');
  const [companyId, setCompanyId] = useState('');
  const [description, setDescription] = useState('');
  const [assignUid, setAssignUid] = useState('');
  const [assignRoleKey, setAssignRoleKey] = useState('');
  const [delRole, setDelRole] = useState(null);

  const loadRoles = useCallback(() => {
    apiGet('/api/saas/roles')
      .then(setData)
      .catch((err) => addToast(err.message || 'Unable to load roles.', 'error'));
  }, [addToast]);

  useEffect(() => {
    loadRoles();
  }, [loadRoles]);

  const filteredRoles = useMemo(() => {
    const q = search.trim().toLowerCase();
    return (data?.roles || []).filter(
      (r) => !q || (r.name || '').toLowerCase().includes(q) || (r.role_key || '').toLowerCase().includes(q)
    );
  }, [data?.roles, search]);

  const handleCreate = async (e) => {
    e.preventDefault();
    try {
      const res = await apiPost('/api/saas/roles', {
        action: 'create_role',
        name,
        base_role: baseRole,
        company_id: companyId || null,
        description,
      });
      addToast(res.message || 'Custom role created.', 'success');
      navigate(`/saas/roles/${res.role_key}`);
    } catch (err) {
      addToast(err.message || 'Could not create role.', 'error');
    }
  };

  const handleAssignUser = async (e) => {
    e.preventDefault();
    try {
      const res = await apiPost('/api/saas/roles', {
        action: 'assign_user_role',
        user_id: assignUid,
        role_key: assignRoleKey,
      });
      addToast(res.message || 'User role updated.', 'success');
      loadRoles();
    } catch (err) {
      addToast(err.message || 'Could not reassign user role.', 'error');
    }
  };

  const handleDuplicate = async (roleKey) => {
    try {
      const res = await apiPost(`/api/saas/roles/${roleKey}/duplicate`, {});
      addToast(res.message || 'Role duplicated.', 'success');
      navigate(`/saas/roles/${res.role_key}`);
    } catch (err) {
      addToast(err.message || 'Could not duplicate role.', 'error');
    }
  };

  const summary = data?.summary || {};

  return (
    <SaasLayout breadcrumb="Roles & Permissions" searchQuery={search} onSearchChange={setSearch}>
      <div className="page-header">
        <div>
          <p className="eyebrow">RBAC Governance</p>
          <h1 className="page-title">Roles &amp; Granular Permissions</h1>
          <p className="page-subtitle">Manage system baseline roles, custom organization roles, and user role assignments.</p>
        </div>
      </div>

      <div className="stats-grid" style={{ marginBottom: 16 }}>
        <div className="stat-card"><span className="stat-label">Total Roles</span><span className="stat-value">{summary.total ?? 0}</span></div>
        <div className="stat-card"><span className="stat-label">System Roles</span><span className="stat-value">{summary.system ?? 0}</span></div>
        <div className="stat-card"><span className="stat-label">Custom Roles</span><span className="stat-value">{summary.custom ?? 0}</span></div>
        <div className="stat-card"><span className="stat-label">Assigned Users</span><span className="stat-value">{summary.assigned_users ?? 0}</span></div>
      </div>

      <div className="saas-two-col" style={{ marginBottom: 18 }}>
        <div style={{ display: 'flex', flexDirection: 'column', gap: 14 }}>
          <section className="card panel">
            <h2 className="panel-title" style={{ marginBottom: 12 }}>Create Custom Role</h2>
            <form onSubmit={handleCreate}>
              <div className="form-group"><label className="form-label">Role Name *</label><input className="form-control" value={name} onChange={(e) => setName(e.target.value)} required placeholder="e.g., SLA Auditor" /></div>
              <div className="form-group">
                <label className="form-label">Portal Baseline</label>
                <select className="form-control" value={baseRole} onChange={(e) => setBaseRole(e.target.value)}>
                  <option value="company_admin">Company Admin</option>
                  <option value="technician">Technician</option>
                  <option value="user">Employee / End User</option>
                </select>
              </div>
              <div className="form-group">
                <label className="form-label">Scope to Organization (Optional)</label>
                <select className="form-control" value={companyId} onChange={(e) => setCompanyId(e.target.value)}>
                  <option value="">Global Template</option>
                  {(data?.companies || []).map((c) => <option key={c.id} value={c.id}>{c.name}</option>)}
                </select>
              </div>
              <div className="form-group"><label className="form-label">Description</label><input className="form-control" value={description} onChange={(e) => setDescription(e.target.value)} /></div>
              <button type="submit" className="btn-primary"><Plus size={14} /> Create Role</button>
            </form>
          </section>

          <section className="card panel">
            <h2 className="panel-title" style={{ marginBottom: 12 }}>Assign User Role</h2>
            <form onSubmit={handleAssignUser}>
              <div className="form-group">
                <label className="form-label">Select User</label>
                <select className="form-control" value={assignUid} onChange={(e) => setAssignUid(e.target.value)} required>
                  <option value="">Choose user account</option>
                  {(data?.users || []).filter((u) => u.role !== 'super_admin').map((u) => (
                    <option key={u.id} value={u.id}>{u.name} ({u.email})</option>
                  ))}
                </select>
              </div>
              <div className="form-group">
                <label className="form-label">Target Role</label>
                <select className="form-control" value={assignRoleKey} onChange={(e) => setAssignRoleKey(e.target.value)} required>
                  <option value="">Choose role</option>
                  {(data?.roles || []).filter((r) => r.role_key !== 'super_admin').map((r) => (
                    <option key={r.role_key} value={r.role_key}>{r.name}</option>
                  ))}
                </select>
              </div>
              <button type="submit" className="btn-secondary"><Check size={14} /> Reassign Role</button>
            </form>
          </section>
        </div>

        <section className="card saas-table-card">
          <div className="panel-header">
            <h2 className="panel-title">All Defined Roles ({filteredRoles.length})</h2>
          </div>
          <div className="table-responsive">
            <table className="data-table">
              <thead><tr><th>Role</th><th>Baseline</th><th>Users</th><th>Permissions</th><th>Actions</th></tr></thead>
              <tbody>
                {filteredRoles.map((r) => {
                  const st = data?.role_perm_stats?.[r.role_key] || {};
                  const uCount = data?.role_counts?.[r.role_key] || 0;
                  return (
                    <tr key={r.role_key}>
                      <td>
                        <strong>{r.name}</strong>
                        <div className="muted-cell"><code>{r.role_key}</code> {r.is_system ? '· System Protected' : '· Custom'}</div>
                      </td>
                      <td><span className="badge-pill">{r.base_role}</span></td>
                      <td>{uCount}</td>
                      <td>{st.granted || 0} grants ({st.modules || 0} modules)</td>
                      <td>
                        <div className="action-inline">
                          <Link to={`/saas/roles/${r.role_key}`} className="btn-secondary btn-sm">Matrix</Link>
                          <button type="button" className="btn-secondary btn-sm" onClick={() => handleDuplicate(r.role_key)} title="Duplicate Role">
                            <Copy size={12} />
                          </button>
                          {!r.is_system && (
                            <button type="button" className="btn-danger-sm" onClick={() => setDelRole(r)}>
                              <Trash2 size={12} />
                            </button>
                          )}
                        </div>
                      </td>
                    </tr>
                  );
                })}
              </tbody>
            </table>
          </div>
        </section>
      </div>

      <ConfirmModal
        open={Boolean(delRole)}
        title="Delete Custom Role"
        message={`Delete role "${delRole?.name}"? Assigned users will revert safely to baseline permissions.`}
        confirmLabel="Delete Role"
        onCancel={() => setDelRole(null)}
        onConfirm={async () => {
          try {
            await apiDelete(`/api/saas/roles/${delRole.role_key}`);
            addToast('Role deleted.', 'success');
            setDelRole(null);
            loadRoles();
          } catch (err) {
            addToast(err.message || 'Delete failed.', 'error');
          }
        }}
      />
    </SaasLayout>
  );
}

export function SaasRoleDetailPage() {
  const { roleKey } = useParams();
  const { addToast } = useAuth();
  const [data, setData] = useState(null);
  const [name, setName] = useState('');
  const [desc, setDesc] = useState('');
  const [isActive, setIsActive] = useState(true);
  const [matrix, setMatrix] = useState({});

  const loadDetail = useCallback(() => {
    apiGet(`/api/saas/roles/${roleKey}`)
      .then((res) => {
        setData(res);
        setName(res.role.name || '');
        setDesc(res.role.description || '');
        setIsActive(Boolean(res.role.is_active));
        setMatrix(res.matrix || {});
      })
      .catch((err) => addToast(err.message || 'Role not found.', 'error'));
  }, [roleKey, addToast]);

  useEffect(() => {
    loadDetail();
  }, [loadDetail]);

  const togglePerm = (mKey, act) => {
    setMatrix((prev) => ({
      ...prev,
      [mKey]: { ...(prev[mKey] || {}), [act]: !(prev[mKey]?.[act]) },
    }));
  };

  const handleSave = async (e) => {
    e.preventDefault();
    try {
      const res = await apiPut(`/api/saas/roles/${roleKey}`, { name, description: desc, is_active: isActive, matrix });
      addToast(res.message || 'Role permissions updated.', 'success');
      loadDetail();
    } catch (err) {
      addToast(err.message || 'Could not update role.', 'error');
    }
  };

  return (
    <SaasLayout breadcrumb={`Role · ${roleKey}`}>
      <div className="page-header">
        <div>
          <p className="eyebrow">Permission Matrix</p>
          <h1 className="page-title">{name || roleKey}</h1>
        </div>
        <Link to="/saas/roles" className="btn-secondary"><ArrowLeft size={14} /> Back to Roles</Link>
      </div>

      {data && (
        <form onSubmit={handleSave} style={{ display: 'flex', flexDirection: 'column', gap: 16 }}>
          <section className="card panel">
            <div className="form-grid">
              <div className="form-group"><label className="form-label">Role Name</label><input className="form-control" value={name} onChange={(e) => setName(e.target.value)} required /></div>
              <div className="form-group"><label className="form-label">Description</label><input className="form-control" value={desc} onChange={(e) => setDesc(e.target.value)} /></div>
            </div>
            {roleKey !== 'super_admin' && (
              <label className="check-row"><input type="checkbox" checked={isActive} onChange={(e) => setIsActive(e.target.checked)} /> Role Active</label>
            )}
            <div className="table-responsive">
              <table className="data-table">
                <thead>
                  <tr>
                    <th>Module</th>
                    {(data.actions || []).map((a) => <th key={a}>{a}</th>)}
                  </tr>
                </thead>
                <tbody>
                  {(data.modules || []).map((m) => (
                    <tr key={m.key}>
                      <td><strong>{m.label}</strong><div className="muted-cell"><code>{m.key}</code></div></td>
                      {(data.actions || []).map((a) => (
                        <td key={a}>
                          <input
                            type="checkbox"
                            checked={Boolean(matrix[m.key]?.[a])}
                            onChange={() => togglePerm(m.key, a)}
                          />
                        </td>
                      ))}
                    </tr>
                  ))}
                </tbody>
              </table>
            </div>
            <div style={{ marginTop: 14 }}>
              <button type="submit" className="btn-primary"><Check size={14} /> Save Role &amp; Permission Matrix</button>
            </div>
          </section>

          <section className="card panel">
            <h2 className="panel-title" style={{ marginBottom: 10 }}>Assigned Users ({(data.assigned_users || []).length})</h2>
            <div className="table-responsive">
              <table className="data-table">
                <thead><tr><th>Name</th><th>Email</th><th>Organization</th><th>Last Updated</th></tr></thead>
                <tbody>
                  {(data.assigned_users || []).length === 0 ? (
                    <tr><td colSpan={4} className="empty-state">No users currently assigned to this role.</td></tr>
                  ) : (
                    data.assigned_users.map((u) => (
                      <tr key={u.id}>
                        <td><strong>{u.name}</strong></td>
                        <td>{u.email}</td>
                        <td>{u.company_name || 'Platform'}</td>
                        <td>{formatDateTime(u.created_at)}</td>
                      </tr>
                    ))
                  )}
                </tbody>
              </table>
            </div>
          </section>
        </form>
      )}
    </SaasLayout>
  );
}

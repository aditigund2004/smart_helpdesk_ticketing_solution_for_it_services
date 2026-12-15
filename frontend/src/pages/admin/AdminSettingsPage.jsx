import React, { useCallback, useEffect, useState } from 'react';
import { useSearchParams } from 'react-router-dom';
import { Building2, Check, Copy, Link2, Plus, Shield, Trash2, UserCheck, Users, X } from 'lucide-react';
import { apiDelete, apiGet, apiPost, apiPut } from '../../api/client';
import { useAuth } from '../../context/AuthContext';
import PortalLayout from '../../components/PortalLayout';
import ConfirmModal from '../../components/ConfirmModal';

export default function AdminSettingsPage() {
  const [searchParams, setSearchParams] = useSearchParams();
  const { addToast, hasPerm, hasFeature } = useAuth();
  const [activeTab, setActiveTab] = useState(searchParams.get('tab') || 'users');
  const [data, setData] = useState({
    users: [],
    sla_rules: [],
    categories: [],
    departments: [],
    invitations: [],
    org_roles: [],
    org_perm_modules: [],
    role_matrices: {},
    actions: ['view', 'create', 'edit', 'delete', 'approve', 'export', 'manage'],
  });
  const [loading, setLoading] = useState(true);

  // Add user state
  const [uName, setUName] = useState('');
  const [uEmail, setUEmail] = useState('');
  const [uPassword, setUPassword] = useState('');
  const [uRole, setURole] = useState('technician');
  const [uTeam, setUTeam] = useState('Software');
  const [uDepartment, setUDepartment] = useState('');

  // Invitation state
  const [invEmail, setInvEmail] = useState('');
  const [invRole, setInvRole] = useState('user');
  const [invDept, setInvDept] = useState('');

  // Department state
  const [deptName, setDeptName] = useState('');
  const [deptDesc, setDeptDesc] = useState('');

  // Role creation & editing
  const [newRoleName, setNewRoleName] = useState('');
  const [newRoleBase, setNewRoleBase] = useState('technician');
  const [newRoleDesc, setNewRoleDesc] = useState('');
  const [selectedRoleKey, setSelectedRoleKey] = useState('');
  const [editMatrix, setEditMatrix] = useState({});

  // SLA state
  const [slaEdits, setSlaEdits] = useState({});

  // Category state
  const [catName, setCatName] = useState('');
  const [catTeam, setCatTeam] = useState('Software');
  const [catDesc, setCatDesc] = useState('');

  const [confirmState, setConfirmState] = useState(null);

  useEffect(() => {
    const tab = searchParams.get('tab');
    if (tab && ['users', 'departments', 'sla', 'categories', 'roles'].includes(tab)) {
      setActiveTab(tab);
    }
  }, [searchParams]);

  const loadSettings = useCallback(async () => {
    setLoading(true);
    try {
      const res = await apiGet('/api/admin/settings');
      setData(res);
      const slaMap = {};
      (res.sla_rules || []).forEach((r) => {
        slaMap[r.id] = {
          first_response_minutes: r.first_response_minutes,
          resolution_hours: r.resolution_hours,
        };
      });
      setSlaEdits(slaMap);
      const customRoles = (res.org_roles || []).filter((r) => !r.is_system);
      if (!selectedRoleKey && customRoles.length > 0) {
        setSelectedRoleKey(customRoles[0].role_key);
        setEditMatrix(res.role_matrices?.[customRoles[0].role_key] || {});
      } else if (selectedRoleKey && res.role_matrices?.[selectedRoleKey]) {
        setEditMatrix(res.role_matrices[selectedRoleKey]);
      }
    } catch (err) {
      addToast(err.message || 'Unable to load settings.', 'error');
    } finally {
      setLoading(false);
    }
  }, [addToast, selectedRoleKey]);

  useEffect(() => {
    loadSettings();
  }, [loadSettings]);

  const switchTab = (tab) => {
    setActiveTab(tab);
    setSearchParams({ tab });
  };

  const handleAddUser = async (e) => {
    e.preventDefault();
    try {
      const res = await apiPost('/api/admin/users', {
        name: uName,
        email: uEmail,
        password: uPassword,
        role: uRole,
        team: uRole === 'technician' ? uTeam : null,
        department: uDepartment || null,
      });
      addToast(res.message || 'User added.', 'success');
      setUName(''); setUEmail(''); setUPassword(''); setUDepartment('');
      loadSettings();
    } catch (err) {
      addToast(err.message || 'Could not add user.', 'error');
    }
  };

  const handleUserApproval = async (userId, action) => {
    try {
      const res = await apiPost(`/api/admin/users/${userId}/${action}`, {});
      addToast(res.message || 'User updated.', 'success');
      loadSettings();
    } catch (err) {
      addToast(err.message || 'Action failed.', 'error');
    }
  };

  const handleToggleUserStatus = async (userRow) => {
    const next = (userRow.status || 'active') === 'active' ? 'suspended' : 'active';
    try {
      const res = await apiPost(`/api/admin/users/${userRow.id}/status`, { status: next });
      addToast(res.message || `User marked ${next}.`, 'success');
      loadSettings();
    } catch (err) {
      addToast(err.message || 'Could not update user access.', 'error');
    }
  };

  const handleCreateInvitation = async (e) => {
    e.preventDefault();
    try {
      const res = await apiPost('/api/admin/invitations', {
        email: invEmail.trim() || null,
        role: invRole,
        department: invDept || null,
      });
      addToast(res.message || 'Invitation created.', 'success');
      setInvEmail(''); setInvDept('');
      loadSettings();
    } catch (err) {
      addToast(err.message || 'Could not create invitation.', 'error');
    }
  };

  const handleAddDepartment = async (e) => {
    e.preventDefault();
    try {
      const res = await apiPost('/api/admin/departments', { name: deptName, description: deptDesc });
      addToast(res.message || 'Department added.', 'success');
      setDeptName(''); setDeptDesc('');
      loadSettings();
    } catch (err) {
      addToast(err.message || 'Could not add department.', 'error');
    }
  };

  const handleAssignRole = async (userId, roleKey) => {
    try {
      const res = await apiPost(`/api/admin/users/${userId}/assign-role`, { role_key: roleKey });
      addToast(res.message || 'Role updated.', 'success');
      loadSettings();
    } catch (err) {
      addToast(err.message || 'Could not assign role.', 'error');
    }
  };

  const handleSaveSla = async (e) => {
    e.preventDefault();
    const rules = Object.entries(slaEdits).map(([id, vals]) => ({
      id: Number(id),
      first_response_minutes: Number(vals.first_response_minutes),
      resolution_hours: Number(vals.resolution_hours),
    }));
    try {
      const res = await apiPost('/api/admin/sla', { rules });
      addToast(res.message || 'SLA rules updated.', 'success');
      loadSettings();
    } catch (err) {
      addToast(err.message || 'Failed to update SLA.', 'error');
    }
  };

  const handleAddCategory = async (e) => {
    e.preventDefault();
    try {
      const res = await apiPost('/api/admin/categories', { name: catName, team: catTeam, description: catDesc });
      addToast(res.message || 'Category added.', 'success');
      setCatName(''); setCatDesc('');
      loadSettings();
    } catch (err) {
      addToast(err.message || 'Could not add category.', 'error');
    }
  };

  const handleCreateRole = async (e) => {
    e.preventDefault();
    try {
      const res = await apiPost('/api/admin/roles', {
        name: newRoleName,
        base_role: newRoleBase,
        description: newRoleDesc,
      });
      addToast(res.message || 'Custom role created.', 'success');
      setNewRoleName(''); setNewRoleDesc('');
      setSelectedRoleKey(res.role_key);
      loadSettings();
    } catch (err) {
      addToast(err.message || 'Could not create role.', 'error');
    }
  };

  const handleSaveRoleMatrix = async () => {
    if (!selectedRoleKey) return;
    try {
      const res = await apiPut(`/api/admin/roles/${selectedRoleKey}`, { matrix: editMatrix });
      addToast(res.message || 'Permissions saved.', 'success');
      loadSettings();
    } catch (err) {
      addToast(err.message || 'Could not save permissions.', 'error');
    }
  };

  const togglePermCell = (mKey, act) => {
    setEditMatrix((prev) => ({
      ...prev,
      [mKey]: { ...(prev[mKey] || {}), [act]: !(prev[mKey]?.[act]) },
    }));
  };

  const customRoles = (data.org_roles || []).filter((r) => !r.is_system);
  const pendingUsers = (data.users || []).filter((u) => (u.status || 'active').toLowerCase() === 'pending');
  const activeDepts = (data.departments || []).filter((d) => d.is_active);

  return (
    <PortalLayout portalRole="company_admin">
      <div className="page-header">
        <div>
          <div className="breadcrumb"><span>Administration</span> &rsaquo; <span>Settings</span></div>
          <h1 className="page-title">Workspace Settings</h1>
          <p className="page-subtitle">Manage employees, pending approvals, invitations, departments, SLA targets, and RBAC permissions.</p>
        </div>
      </div>

      <div className="tabs" style={{ display: 'flex', gap: 8, marginBottom: 16, flexWrap: 'wrap' }}>
        <button type="button" className={`btn ${activeTab === 'users' ? 'btn-primary' : 'btn-secondary'}`} onClick={() => switchTab('users')}>
          <Users size={15} /> Users &amp; Team {pendingUsers.length > 0 ? `(${pendingUsers.length} Pending)` : ''}
        </button>
        <button type="button" className={`btn ${activeTab === 'departments' ? 'btn-primary' : 'btn-secondary'}`} onClick={() => switchTab('departments')}>
          <Building2 size={15} /> Departments
        </button>
        {hasFeature('sla_escalation') && (
          <button type="button" className={`btn ${activeTab === 'sla' ? 'btn-primary' : 'btn-secondary'}`} onClick={() => switchTab('sla')}>
            SLA Rules
          </button>
        )}
        <button type="button" className={`btn ${activeTab === 'categories' ? 'btn-primary' : 'btn-secondary'}`} onClick={() => switchTab('categories')}>
          Ticket Categories
        </button>
        {hasPerm('roles.access', 'view') && (
          <button type="button" className={`btn ${activeTab === 'roles' ? 'btn-primary' : 'btn-secondary'}`} onClick={() => switchTab('roles')}>
            <Shield size={15} /> Roles &amp; Permissions
          </button>
        )}
      </div>

      {loading ? (
        <div className="card"><div className="card-body">Loading workspace configuration...</div></div>
      ) : (
        <>
          {activeTab === 'users' && (
            <div style={{ display: 'flex', flexDirection: 'column', gap: 18 }}>
              {pendingUsers.length > 0 && (
                <section className="card" style={{ borderColor: '#f59e0b' }}>
                  <div className="card-header">
                    <h2 className="card-title"><UserCheck size={16} style={{ verticalAlign: '-2px', marginRight: 6 }} />Pending Join Requests ({pendingUsers.length})</h2>
                  </div>
                  <div className="table-responsive">
                    <table className="data-table">
                      <thead>
                        <tr><th>Name</th><th>Email</th><th>Department</th><th>Requested Role</th><th>Approval</th></tr>
                      </thead>
                      <tbody>
                        {pendingUsers.map((u) => (
                          <tr key={u.id}>
                            <td><strong>{u.name}</strong></td>
                            <td>{u.email}</td>
                            <td>{u.department || '—'}</td>
                            <td><span className="badge status-pending">{u.role}</span></td>
                            <td>
                              <div style={{ display: 'flex', gap: 8 }}>
                                <button type="button" className="btn btn-primary btn-sm" onClick={() => handleUserApproval(u.id, 'approve')}>
                                  <Check size={13} /> Approve
                                </button>
                                <button type="button" className="btn btn-danger btn-sm" onClick={() => handleUserApproval(u.id, 'reject')}>
                                  <X size={13} /> Decline
                                </button>
                              </div>
                            </td>
                          </tr>
                        ))}
                      </tbody>
                    </table>
                  </div>
                </section>
              )}

              <div style={{ display: 'grid', gridTemplateColumns: 'minmax(280px, 0.85fr) minmax(0, 1.5fr)', gap: 18, alignItems: 'start' }}>
                <div style={{ display: 'flex', flexDirection: 'column', gap: 18 }}>
                  {hasPerm('users.directory', 'create') && (
                    <section className="card">
                      <div className="card-header"><h2 className="card-title">Add Organization Member</h2></div>
                      <div className="card-body">
                        <form onSubmit={handleAddUser}>
                          <div className="form-group">
                            <label className="form-label">Full Name</label>
                            <input className="form-control" value={uName} onChange={(e) => setUName(e.target.value)} required />
                          </div>
                          <div className="form-group">
                            <label className="form-label">Email</label>
                            <input type="email" className="form-control" value={uEmail} onChange={(e) => setUEmail(e.target.value)} required />
                          </div>
                          <div className="form-group">
                            <label className="form-label">Password</label>
                            <input type="password" minLength={6} className="form-control" value={uPassword} onChange={(e) => setUPassword(e.target.value)} required />
                          </div>
                          <div className="form-group">
                            <label className="form-label">Role</label>
                            <select className="form-control" value={uRole} onChange={(e) => setURole(e.target.value)}>
                              <option value="user">Employee / End User</option>
                              <option value="technician">Technician</option>
                              <option value="company_admin">Company Admin</option>
                            </select>
                          </div>
                          {uRole === 'technician' && (
                            <div className="form-group">
                              <label className="form-label">Specialist Team</label>
                              <select className="form-control" value={uTeam} onChange={(e) => setUTeam(e.target.value)}>
                                <option value="Hardware">Hardware</option>
                                <option value="Software">Software</option>
                                <option value="Networking">Networking</option>
                              </select>
                            </div>
                          )}
                          <div className="form-group">
                            <label className="form-label">Department</label>
                            <select className="form-control" value={uDepartment} onChange={(e) => setUDepartment(e.target.value)}>
                              <option value="">General / Unassigned</option>
                              {activeDepts.map((d) => (
                                <option key={d.id} value={d.name}>{d.name}</option>
                              ))}
                            </select>
                          </div>
                          <button type="submit" className="btn btn-primary" style={{ width: '100%' }}>
                            <Plus size={15} /> Create Member
                          </button>
                        </form>
                      </div>
                    </section>
                  )}

                  {hasPerm('users.directory', 'create') && (
                    <section className="card">
                      <div className="card-header"><h2 className="card-title"><Link2 size={15} style={{ verticalAlign: '-2px', marginRight: 6 }} />Invite Employee / Technician</h2></div>
                      <div className="card-body">
                        <form onSubmit={handleCreateInvitation}>
                          <div className="form-group">
                            <label className="form-label">Target Email (Optional)</label>
                            <input type="email" className="form-control" value={invEmail} onChange={(e) => setInvEmail(e.target.value)} placeholder="Leave blank for open org invite" />
                          </div>
                          <div className="form-group">
                            <label className="form-label">Invited Role</label>
                            <select className="form-control" value={invRole} onChange={(e) => setInvRole(e.target.value)}>
                              <option value="user">Employee / End User</option>
                              <option value="technician">Technician</option>
                            </select>
                          </div>
                          <div className="form-group">
                            <label className="form-label">Department</label>
                            <select className="form-control" value={invDept} onChange={(e) => setInvDept(e.target.value)}>
                              <option value="">Default</option>
                              {activeDepts.map((d) => (
                                <option key={d.id} value={d.name}>{d.name}</option>
                              ))}
                            </select>
                          </div>
                          <button type="submit" className="btn btn-secondary" style={{ width: '100%' }}>
                            <Plus size={15} /> Generate Invitation Link
                          </button>
                        </form>
                      </div>
                    </section>
                  )}
                </div>

                <div style={{ display: 'flex', flexDirection: 'column', gap: 18 }}>
                  <section className="card">
                    <div className="card-header"><h2 className="card-title">Organization Directory ({data.users.length})</h2></div>
                    <div className="table-responsive">
                      <table className="data-table">
                        <thead>
                          <tr>
                            <th>Name</th>
                            <th>Email</th>
                            <th>Status</th>
                            <th>Department</th>
                            <th>Effective Role</th>
                            <th>Actions</th>
                          </tr>
                        </thead>
                        <tbody>
                          {data.users.map((u) => {
                            const st = (u.status || 'active').toLowerCase();
                            return (
                              <tr key={u.id}>
                                <td><strong>{u.name}</strong><div style={{ fontSize: 12, color: 'var(--text-secondary)' }}>{u.role}{u.team ? ` (${u.team})` : ''}</div></td>
                                <td>{u.email}</td>
                                <td>
                                  <span className={`badge ${st === 'active' ? 'status-resolved' : st === 'pending' ? 'status-pending' : 'status-closed'}`}>
                                    {st}
                                  </span>
                                </td>
                                <td>{u.department || '—'}</td>
                                <td>
                                  {hasPerm('roles.access', 'edit') ? (
                                    <select
                                      className="form-control"
                                      style={{ minWidth: 150 }}
                                      value={u.custom_role_key || (u.role === 'admin' ? 'company_admin' : u.role)}
                                      onChange={(e) => handleAssignRole(u.id, e.target.value)}
                                    >
                                      {(data.org_roles || []).map((r) => (
                                        <option key={r.role_key} value={r.role_key}>{r.name}</option>
                                      ))}
                                    </select>
                                  ) : (
                                    u.custom_role_key || u.role
                                  )}
                                </td>
                                <td>
                                  <div style={{ display: 'flex', gap: 6 }}>
                                    {hasPerm('users.directory', 'edit') && st === 'pending' && (
                                      <button type="button" className="btn btn-primary btn-sm" onClick={() => handleUserApproval(u.id, 'approve')}>
                                        Approve
                                      </button>
                                    )}
                                    {hasPerm('users.directory', 'edit') && (st === 'active' || st === 'suspended') && (
                                      <button type="button" className="btn btn-secondary btn-sm" onClick={() => handleToggleUserStatus(u)}>
                                        {st === 'active' ? 'Suspend' : 'Activate'}
                                      </button>
                                    )}
                                    {hasPerm('users.directory', 'delete') && (
                                      <button
                                        type="button"
                                        className="btn btn-danger btn-sm"
                                        onClick={() => setConfirmState({ type: 'user', target: u })}
                                      >
                                        <Trash2 size={13} />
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

                  <section className="card">
                    <div className="card-header"><h2 className="card-title">Organization Invitations ({(data.invitations || []).length})</h2></div>
                    <div className="table-responsive">
                      <table className="data-table">
                        <thead>
                          <tr><th>Email / Scope</th><th>Role</th><th>Token / Link</th><th>Status</th><th>Action</th></tr>
                        </thead>
                        <tbody>
                          {(data.invitations || []).length === 0 ? (
                            <tr><td colSpan={5} className="empty-state">No invitations generated yet.</td></tr>
                          ) : (data.invitations || []).map((inv) => {
                            const inviteUrl = `${window.location.origin}/register?invite=${inv.token}`;
                            return (
                              <tr key={inv.id}>
                                <td>{inv.email || 'Any employee'}{inv.department ? ` · ${inv.department}` : ''}</td>
                                <td>{inv.role}</td>
                                <td>
                                  <code style={{ fontSize: 11.5 }}>{inv.token.slice(0, 14)}...</code>
                                  <button
                                    type="button"
                                    className="btn btn-secondary btn-sm"
                                    style={{ marginLeft: 8 }}
                                    onClick={() => {
                                      navigator.clipboard?.writeText(inviteUrl);
                                      addToast('Invitation link copied to clipboard.', 'success');
                                    }}
                                  >
                                    <Copy size={12} /> Copy Link
                                  </button>
                                </td>
                                <td><span className={`badge ${inv.status === 'pending' ? 'status-pending' : inv.status === 'accepted' ? 'status-resolved' : 'status-closed'}`}>{inv.status}</span></td>
                                <td>
                                  {inv.status === 'pending' && (
                                    <button
                                      type="button"
                                      className="btn btn-danger btn-sm"
                                      onClick={async () => {
                                        await apiDelete(`/api/admin/invitations/${inv.id}`);
                                        addToast('Invitation revoked.', 'success');
                                        loadSettings();
                                      }}
                                    >
                                      Revoke
                                    </button>
                                  )}
                                </td>
                              </tr>
                            );
                          })}
                        </tbody>
                      </table>
                    </div>
                  </section>
                </div>
              </div>
            </div>
          )}

          {activeTab === 'departments' && (
            <div style={{ display: 'grid', gridTemplateColumns: 'minmax(260px, 0.8fr) minmax(0, 1.4fr)', gap: 18, alignItems: 'start' }}>
              <section className="card">
                <div className="card-header"><h2 className="card-title">Add Organization Department</h2></div>
                <div className="card-body">
                  <form onSubmit={handleAddDepartment}>
                    <div className="form-group">
                      <label className="form-label">Department Name</label>
                      <input className="form-control" value={deptName} onChange={(e) => setDeptName(e.target.value)} required placeholder="e.g., Security Operations" />
                    </div>
                    <div className="form-group">
                      <label className="form-label">Description</label>
                      <input className="form-control" value={deptDesc} onChange={(e) => setDeptDesc(e.target.value)} placeholder="Department scope and responsibilities" />
                    </div>
                    <button type="submit" className="btn btn-primary">Add Department</button>
                  </form>
                </div>
              </section>

              <section className="card">
                <div className="card-header"><h2 className="card-title">Organization Departments ({(data.departments || []).length})</h2></div>
                <div className="table-responsive">
                  <table className="data-table">
                    <thead><tr><th>Name</th><th>Description</th><th>Status</th><th>Action</th></tr></thead>
                    <tbody>
                      {(data.departments || []).map((d) => (
                        <tr key={d.id}>
                          <td><strong>{d.name}</strong></td>
                          <td>{d.description || '—'}</td>
                          <td><span className={`badge ${d.is_active ? 'status-resolved' : 'status-closed'}`}>{d.is_active ? 'Active' : 'Inactive'}</span></td>
                          <td>
                            {d.is_active && (
                              <button
                                type="button"
                                className="btn btn-danger btn-sm"
                                onClick={async () => {
                                  await apiPost(`/api/admin/departments/${d.id}/deactivate`, {});
                                  addToast('Department deactivated.', 'success');
                                  loadSettings();
                                }}
                              >
                                Deactivate
                              </button>
                            )}
                          </td>
                        </tr>
                      ))}
                    </tbody>
                  </table>
                </div>
              </section>
            </div>
          )}

          {activeTab === 'sla' && (
            <section className="card" style={{ maxWidth: 780 }}>
              <div className="card-header"><h2 className="card-title">SLA Response &amp; Resolution Targets</h2></div>
              <div className="card-body">
                <form onSubmit={handleSaveSla}>
                  <table className="data-table" style={{ marginBottom: 16 }}>
                    <thead>
                      <tr>
                        <th>Priority Level</th>
                        <th>First Response (minutes)</th>
                        <th>Resolution Target (hours)</th>
                      </tr>
                    </thead>
                    <tbody>
                      {(data.sla_rules || []).map((rule) => (
                        <tr key={rule.id}>
                          <td><strong>{rule.priority}</strong></td>
                          <td>
                            <input
                              type="number"
                              min={1}
                              className="form-control"
                              value={slaEdits[rule.id]?.first_response_minutes ?? rule.first_response_minutes}
                              onChange={(e) =>
                                setSlaEdits((prev) => ({
                                  ...prev,
                                  [rule.id]: { ...prev[rule.id], first_response_minutes: e.target.value },
                                }))
                              }
                            />
                          </td>
                          <td>
                            <input
                              type="number"
                              min={1}
                              className="form-control"
                              value={slaEdits[rule.id]?.resolution_hours ?? rule.resolution_hours}
                              onChange={(e) =>
                                setSlaEdits((prev) => ({
                                  ...prev,
                                  [rule.id]: { ...prev[rule.id], resolution_hours: e.target.value },
                                }))
                              }
                            />
                          </td>
                        </tr>
                      ))}
                    </tbody>
                  </table>
                  <button type="submit" className="btn btn-primary">Save SLA Rules</button>
                </form>
              </div>
            </section>
          )}

          {activeTab === 'categories' && (
            <div style={{ display: 'grid', gridTemplateColumns: 'minmax(260px, 0.8fr) minmax(0, 1.4fr)', gap: 18, alignItems: 'start' }}>
              <section className="card">
                <div className="card-header"><h2 className="card-title">Add Ticket Category</h2></div>
                <div className="card-body">
                  <form onSubmit={handleAddCategory}>
                    <div className="form-group">
                      <label className="form-label">Category Name</label>
                      <input className="form-control" value={catName} onChange={(e) => setCatName(e.target.value)} required placeholder="e.g., VPN / Remote Access" />
                    </div>
                    <div className="form-group">
                      <label className="form-label">Routing Team</label>
                      <select className="form-control" value={catTeam} onChange={(e) => setCatTeam(e.target.value)}>
                        <option value="Hardware">Hardware</option>
                        <option value="Software">Software</option>
                        <option value="Networking">Networking</option>
                      </select>
                    </div>
                    <div className="form-group">
                      <label className="form-label">Description</label>
                      <input className="form-control" value={catDesc} onChange={(e) => setCatDesc(e.target.value)} placeholder="Optional routing notes" />
                    </div>
                    <button type="submit" className="btn btn-primary">Add Category</button>
                  </form>
                </div>
              </section>

              <section className="card">
                <div className="card-header"><h2 className="card-title">Configured Categories</h2></div>
                <div className="table-responsive">
                  <table className="data-table">
                    <thead><tr><th>Name</th><th>Team</th><th>Status</th><th>Action</th></tr></thead>
                    <tbody>
                      {(data.categories || []).map((c) => (
                        <tr key={c.id}>
                          <td><strong>{c.name}</strong><div style={{ fontSize: 12, color: 'var(--text-secondary)' }}>{c.description}</div></td>
                          <td>{c.team}</td>
                          <td><span className={`badge ${c.is_active ? 'status-resolved' : 'status-closed'}`}>{c.is_active ? 'Active' : 'Inactive'}</span></td>
                          <td>
                            {c.is_active && (
                              <button
                                type="button"
                                className="btn btn-danger btn-sm"
                                onClick={async () => {
                                  await apiPost(`/api/admin/categories/${c.id}/deactivate`, {});
                                  addToast('Category deactivated.', 'success');
                                  loadSettings();
                                }}
                              >
                                Deactivate
                              </button>
                            )}
                          </td>
                        </tr>
                      ))}
                    </tbody>
                  </table>
                </div>
              </section>
            </div>
          )}

          {activeTab === 'roles' && (
            <div style={{ display: 'flex', flexDirection: 'column', gap: 18 }}>
              <div style={{ display: 'grid', gridTemplateColumns: 'minmax(260px, 0.8fr) minmax(0, 1.4fr)', gap: 18, alignItems: 'start' }}>
                <section className="card">
                  <div className="card-header"><h2 className="card-title">Create Custom Organization Role</h2></div>
                  <div className="card-body">
                    <form onSubmit={handleCreateRole}>
                      <div className="form-group">
                        <label className="form-label">Role Name</label>
                        <input className="form-control" value={newRoleName} onChange={(e) => setNewRoleName(e.target.value)} required placeholder="e.g., Senior L2 Analyst" />
                      </div>
                      <div className="form-group">
                        <label className="form-label">Portal Baseline</label>
                        <select className="form-control" value={newRoleBase} onChange={(e) => setNewRoleBase(e.target.value)}>
                          <option value="technician">Technician Portal</option>
                          <option value="user">Employee Portal</option>
                        </select>
                      </div>
                      <div className="form-group">
                        <label className="form-label">Description</label>
                        <input className="form-control" value={newRoleDesc} onChange={(e) => setNewRoleDesc(e.target.value)} placeholder="Scoped role responsibilities" />
                      </div>
                      <button type="submit" className="btn btn-primary">Create Role</button>
                    </form>
                  </div>
                </section>

                <section className="card">
                  <div className="card-header">
                    <h2 className="card-title">Custom Organization Roles ({customRoles.length})</h2>
                  </div>
                  <div className="card-body">
                    {customRoles.length === 0 ? (
                      <div className="empty-state">No custom organization roles created yet. Create one on the left to configure granular permissions.</div>
                    ) : (
                      <div style={{ display: 'flex', gap: 8, flexWrap: 'wrap', marginBottom: 14 }}>
                        {customRoles.map((r) => (
                          <div key={r.role_key} style={{ display: 'inline-flex', alignItems: 'center', gap: 6 }}>
                            <button
                              type="button"
                              className={`btn btn-sm ${selectedRoleKey === r.role_key ? 'btn-primary' : 'btn-secondary'}`}
                              onClick={() => {
                                setSelectedRoleKey(r.role_key);
                                setEditMatrix(data.role_matrices?.[r.role_key] || {});
                              }}
                            >
                              {r.name} ({r.base_role})
                            </button>
                            <button
                              type="button"
                              className="btn btn-danger btn-sm"
                              onClick={() => setConfirmState({ type: 'role', target: r })}
                            >
                              <Trash2 size={12} />
                            </button>
                          </div>
                        ))}
                      </div>
                    )}

                    {selectedRoleKey && (
                      <>
                        <div className="table-responsive">
                          <table className="data-table">
                            <thead>
                              <tr>
                                <th>Module</th>
                                {data.actions.map((a) => <th key={a}>{a}</th>)}
                              </tr>
                            </thead>
                            <tbody>
                              {data.org_perm_modules.map((m) => (
                                <tr key={m.key}>
                                  <td><strong>{m.label}</strong></td>
                                  {data.actions.map((a) => (
                                    <td key={a}>
                                      <input
                                        type="checkbox"
                                        checked={Boolean(editMatrix[m.key]?.[a])}
                                        onChange={() => togglePermCell(m.key, a)}
                                      />
                                    </td>
                                  ))}
                                </tr>
                              ))}
                            </tbody>
                          </table>
                        </div>
                        <div style={{ marginTop: 12 }}>
                          <button type="button" className="btn btn-primary" onClick={handleSaveRoleMatrix}>
                            Save Role Matrix
                          </button>
                        </div>
                      </>
                    )}
                  </div>
                </section>
              </div>
            </div>
          )}
        </>
      )}

      <ConfirmModal
        open={Boolean(confirmState)}
        title={confirmState?.type === 'role' ? 'Delete Custom Role' : 'Remove User'}
        message={
          confirmState?.type === 'role'
            ? `Delete custom role "${confirmState.target?.name}"?`
            : `Delete user "${confirmState?.target?.name}" from your organization?`
        }
        confirmLabel="Confirm Delete"
        onCancel={() => setConfirmState(null)}
        onConfirm={async () => {
          try {
            if (confirmState.type === 'role') {
              await apiDelete(`/api/admin/roles/${confirmState.target.role_key}`);
              if (selectedRoleKey === confirmState.target.role_key) setSelectedRoleKey('');
              addToast('Custom role deleted.', 'success');
            } else {
              await apiDelete(`/api/admin/users/${confirmState.target.id}`);
              addToast('User removed.', 'success');
            }
            setConfirmState(null);
            loadSettings();
          } catch (err) {
            addToast(err.message || 'Delete failed.', 'error');
          }
        }}
      />
    </PortalLayout>
  );
}

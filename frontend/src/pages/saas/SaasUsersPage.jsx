import React, { useCallback, useEffect, useMemo, useState } from 'react';
import { Ban, CheckCircle2, Trash2 } from 'lucide-react';
import { apiDelete, apiGet, apiPost } from '../../api/client';
import { useAuth } from '../../context/AuthContext';
import SaasLayout from '../../components/SaasLayout';
import ConfirmModal from '../../components/ConfirmModal';

export default function SaasUsersPage() {
  const { user: me, addToast } = useAuth();
  const [users, setUsers] = useState([]);
  const [companies, setCompanies] = useState([]);
  const [search, setSearch] = useState('');
  const [orgFilter, setOrgFilter] = useState('all');
  const [roleFilter, setRoleFilter] = useState('all');
  const [loading, setLoading] = useState(true);
  const [delTarget, setDelTarget] = useState(null);

  const loadUsers = useCallback(async () => {
    setLoading(true);
    try {
      const res = await apiGet('/api/saas/users');
      setUsers(res.users || []);
      setCompanies(res.companies || []);
    } catch (err) {
      addToast(err.message || 'Unable to load platform users.', 'error');
    } finally {
      setLoading(false);
    }
  }, [addToast]);

  useEffect(() => {
    loadUsers();
  }, [loadUsers]);

  const filtered = useMemo(() => {
    const q = search.trim().toLowerCase();
    return users.filter((u) => {
      if (orgFilter !== 'all' && String(u.company_id || '') !== orgFilter) return false;
      if (roleFilter !== 'all' && (u.role || '').toLowerCase() !== roleFilter) return false;
      if (!q) return true;
      return (
        (u.name || '').toLowerCase().includes(q) ||
        (u.email || '').toLowerCase().includes(q) ||
        (u.company_name || '').toLowerCase().includes(q)
      );
    });
  }, [users, search, orgFilter, roleFilter]);

  const setAccess = async (uid, status) => {
    try {
      const res = await apiPost(`/api/saas/users/${uid}/access`, { status });
      addToast(res.message || `User marked ${status}.`, 'success');
      loadUsers();
    } catch (err) {
      addToast(err.message || 'Unable to update user access.', 'error');
    }
  };

  return (
    <SaasLayout breadcrumb="Users & Teams" searchQuery={search} onSearchChange={setSearch}>
      <div className="page-header">
        <div>
          <p className="eyebrow">Directory Oversight</p>
          <h1 className="page-title">Users &amp; Teams Directory</h1>
          <p className="page-subtitle">View users across all organizations, suspend or block compromised accounts, or remove inactive accounts.</p>
        </div>
      </div>

      <div className="saas-toolbar">
        <input
          type="search"
          className="form-control search-flex"
          placeholder="Search name, email, or organization..."
          value={search}
          onChange={(e) => setSearch(e.target.value)}
        />
        <select className="form-control" value={orgFilter} onChange={(e) => setOrgFilter(e.target.value)}>
          <option value="all">All Organizations</option>
          {companies.map((c) => <option key={c.id} value={String(c.id)}>{c.name}</option>)}
        </select>
        <select className="form-control" value={roleFilter} onChange={(e) => setRoleFilter(e.target.value)}>
          <option value="all">All Roles</option>
          <option value="super_admin">Super Admin</option>
          <option value="company_admin">Company Admin</option>
          <option value="technician">Technician</option>
          <option value="user">Employee / User</option>
        </select>
      </div>

      <section className="card saas-table-card">
        <div className="table-responsive">
          <table className="data-table">
            <thead>
              <tr>
                <th>User</th>
                <th>Organization</th>
                <th>Role / Team</th>
                <th>Access Status</th>
                <th>Actions</th>
              </tr>
            </thead>
            <tbody>
              {loading ? (
                <tr><td colSpan={5} className="empty-state">Loading users...</td></tr>
              ) : filtered.length === 0 ? (
                <tr><td colSpan={5} className="empty-state">No users match your filter criteria.</td></tr>
              ) : (
                filtered.map((u) => {
                  const st = (u.status || 'active').toLowerCase();
                  const isSelf = u.id === me?.id;
                  return (
                    <tr key={u.id}>
                      <td>
                        <div className="user-name-cell">
                          <span className="avatar-initial">{(u.name || 'U')[0].toUpperCase()}</span>
                          <div>
                            <strong>{u.name}</strong>
                            <div className="muted-cell">{u.email}</div>
                          </div>
                        </div>
                      </td>
                      <td>{u.company_name || 'Platform'}</td>
                      <td>
                        <span className="badge-pill">{(u.effective_role_key || u.role || 'user').replace('_', ' ')}</span>
                        {u.team && <div className="muted-cell">{u.team}</div>}
                      </td>
                      <td>
                        <span className={`badge-pill ${st === 'active' || st === 'enabled' ? 'status-resolved' : 'status-open'}`}>
                          {st}
                        </span>
                      </td>
                      <td>
                        {isSelf ? (
                          <span className="muted-cell">Current Session</span>
                        ) : (
                          <div className="action-inline">
                            {st !== 'active' && (
                              <button type="button" className="btn-secondary btn-sm" onClick={() => setAccess(u.id, 'active')}>
                                <CheckCircle2 size={12} /> Activate
                              </button>
                            )}
                            {st === 'active' && (
                              <button type="button" className="btn-secondary btn-sm" onClick={() => setAccess(u.id, 'suspended')}>
                                <Ban size={12} /> Suspend
                              </button>
                            )}
                            {st !== 'blocked' && (
                              <button type="button" className="btn-secondary btn-sm" onClick={() => setAccess(u.id, 'blocked')}>
                                Block
                              </button>
                            )}
                            <button type="button" className="btn-danger-sm" onClick={() => setDelTarget(u)}>
                              <Trash2 size={12} /> Delete
                            </button>
                          </div>
                        )}
                      </td>
                    </tr>
                  );
                })
              )}
            </tbody>
          </table>
        </div>
      </section>

      <ConfirmModal
        open={Boolean(delTarget)}
        title="Delete User Account"
        message={`Permanently delete "${delTarget?.name}" (${delTarget?.email})?`}
        confirmLabel="Delete Account"
        onCancel={() => setDelTarget(null)}
        onConfirm={async () => {
          try {
            await apiDelete(`/api/saas/users/${delTarget.id}`);
            addToast('User deleted.', 'success');
            setDelTarget(null);
            loadUsers();
          } catch (err) {
            addToast(err.message || 'Delete failed.', 'error');
          }
        }}
      />
    </SaasLayout>
  );
}

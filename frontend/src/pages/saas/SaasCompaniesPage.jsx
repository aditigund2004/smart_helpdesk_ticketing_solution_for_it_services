import React, { useCallback, useEffect, useMemo, useState } from 'react';
import { Link } from 'react-router-dom';
import { Building2, Edit3, Plus, Trash2 } from 'lucide-react';
import { apiDelete, apiGet, apiPost } from '../../api/client';
import { useAuth } from '../../context/AuthContext';
import SaasLayout from '../../components/SaasLayout';
import ConfirmModal from '../../components/ConfirmModal';

export default function SaasCompaniesPage() {
  const { addToast } = useAuth();
  const [companies, setCompanies] = useState([]);
  const [search, setSearch] = useState('');
  const [statusFilter, setStatusFilter] = useState('all');
  const [loading, setLoading] = useState(true);
  const [delTarget, setDelTarget] = useState(null);

  const loadCompanies = useCallback(async () => {
    setLoading(true);
    try {
      const res = await apiGet('/api/saas/companies');
      setCompanies(res.companies || []);
    } catch (err) {
      addToast(err.message || 'Unable to load organizations.', 'error');
    } finally {
      setLoading(false);
    }
  }, [addToast]);

  useEffect(() => {
    loadCompanies();
  }, [loadCompanies]);

  const filtered = useMemo(() => {
    const q = search.trim().toLowerCase();
    return companies.filter((c) => {
      if (statusFilter !== 'all' && (c.status || '').toLowerCase() !== statusFilter) return false;
      if (!q) return true;
      return (c.name || '').toLowerCase().includes(q) || (c.plan_name || '').toLowerCase().includes(q);
    });
  }, [companies, search, statusFilter]);

  const toggleStatus = async (company) => {
    const next = company.status === 'active' ? 'suspended' : 'active';
    try {
      const res = await apiPost(`/api/saas/companies/${company.id}/status`, { status: next });
      addToast(res.message || `Organization marked ${next}.`, 'success');
      loadCompanies();
    } catch (err) {
      addToast(err.message || 'Could not update organization status.', 'error');
    }
  };

  return (
    <SaasLayout breadcrumb="Organizations" searchQuery={search} onSearchChange={setSearch}>
      <div className="page-header">
        <div>
          <p className="eyebrow">Workspace Management</p>
          <h1 className="page-title">Registered Organizations</h1>
          <p className="page-subtitle">Manage registered tenant companies, subscription plans, member counts, and suspension states.</p>
        </div>
        <div className="page-actions">
          <Link to="/saas/companies/new" className="btn-primary"><Plus size={14} /> New organization</Link>
        </div>
      </div>

      <div className="saas-toolbar">
        <input
          type="search"
          className="form-control search-flex"
          placeholder="Search organization name or plan..."
          value={search}
          onChange={(e) => setSearch(e.target.value)}
        />
        <select className="form-control" value={statusFilter} onChange={(e) => setStatusFilter(e.target.value)}>
          <option value="all">All Statuses</option>
          <option value="active">Active</option>
          <option value="suspended">Suspended</option>
        </select>
      </div>

      <section className="card saas-table-card">
        <div className="table-responsive">
          <table className="data-table">
            <thead>
              <tr>
                <th>Organization Name</th>
                <th>Type &amp; Contact</th>
                <th>Plan</th>
                <th>Members</th>
                <th>Status</th>
                <th>Suspend / Activate</th>
                <th>Actions</th>
              </tr>
            </thead>
            <tbody>
              {loading ? (
                <tr><td colSpan={7} className="empty-state">Loading organizations...</td></tr>
              ) : filtered.length === 0 ? (
                <tr><td colSpan={7} className="empty-state">No registered organizations found.</td></tr>
              ) : (
                filtered.map((c) => (
                  <tr key={c.id}>
                    <td>
                      <div className="user-name-cell">
                        <span className="org-symbol"><Building2 size={14} /></span>
                        <div>
                          <strong>{c.name}</strong>
                          {c.domain && <div className="muted-cell">@{c.domain}</div>}
                        </div>
                      </div>
                    </td>
                    <td>
                      <div><strong>{c.org_type || 'General'}</strong></div>
                      <div className="muted-cell">{c.email || '—'}{c.contact_number ? ` · ${c.contact_number}` : ''}</div>
                    </td>
                    <td><span className="badge-pill">{c.plan_name || 'Standard'}</span></td>
                    <td><strong>{c.user_count ?? c.member_count ?? 0}</strong></td>
                    <td>
                      <span className={`badge-pill ${c.status === 'active' ? 'status-resolved' : 'status-open'}`}>
                        {c.status === 'active' ? 'Active' : 'Suspended'}
                      </span>
                    </td>
                    <td>
                      <button
                        type="button"
                        className="btn-secondary btn-sm"
                        onClick={() => toggleStatus(c)}
                      >
                        {c.status === 'active' ? 'Suspend' : 'Activate'}
                      </button>
                    </td>
                    <td>
                      <div className="action-inline">
                        <Link to={`/saas/companies/${c.id}/edit`} className="btn-secondary btn-sm">
                          <Edit3 size={12} /> Edit
                        </Link>
                        <button type="button" className="btn-danger-sm" onClick={() => setDelTarget(c)}>
                          <Trash2 size={12} /> Delete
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

      <ConfirmModal
        open={Boolean(delTarget)}
        title="Delete Organization"
        message={`Permanently delete organization "${delTarget?.name}" and its workspace data?`}
        confirmLabel="Delete Organization"
        onCancel={() => setDelTarget(null)}
        onConfirm={async () => {
          try {
            await apiDelete(`/api/saas/companies/${delTarget.id}`);
            addToast('Organization deleted.', 'success');
            setDelTarget(null);
            loadCompanies();
          } catch (err) {
            addToast(err.message || 'Delete failed.', 'error');
          }
        }}
      />
    </SaasLayout>
  );
}

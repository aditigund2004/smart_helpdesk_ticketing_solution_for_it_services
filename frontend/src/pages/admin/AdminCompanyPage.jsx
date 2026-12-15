import React, { useEffect, useState } from 'react';
import { Building2, Check } from 'lucide-react';
import { apiGet, apiPut } from '../../api/client';
import { useAuth } from '../../context/AuthContext';
import PortalLayout from '../../components/PortalLayout';

export default function AdminCompanyPage() {
  const { addToast } = useAuth();
  const [name, setName] = useState('');
  const [domain, setDomain] = useState('');
  const [loading, setLoading] = useState(true);
  const [saving, setSaving] = useState(false);

  useEffect(() => {
    apiGet('/api/admin/company')
      .then((res) => {
        if (res.company) {
          setName(res.company.name || '');
          setDomain(res.company.domain || '');
        }
      })
      .catch((err) => addToast(err.message || 'Unable to load company details.', 'error'))
      .finally(() => setLoading(false));
  }, [addToast]);

  const handleSave = async (e) => {
    e.preventDefault();
    setSaving(true);
    try {
      const res = await apiPut('/api/admin/company', { name, domain });
      addToast(res.message || 'Organization settings saved.', 'success');
    } catch (err) {
      addToast(err.message || 'Could not update company settings.', 'error');
    } finally {
      setSaving(false);
    }
  };

  return (
    <PortalLayout portalRole="company_admin">
      <div className="page-header">
        <div>
          <div className="breadcrumb"><span>Administration</span> &rsaquo; <span>Company Settings</span></div>
          <h1 className="page-title">Company Settings</h1>
          <p className="page-subtitle">Manage the organization profile used across your support workspace.</p>
        </div>
      </div>

      <section className="card" style={{ maxWidth: 680 }}>
        <div className="card-header">
          <div style={{ display: 'flex', alignItems: 'center', gap: 8 }}>
            <Building2 size={17} color="var(--brand-600)" />
            <h2 className="card-title">Organization Profile</h2>
          </div>
        </div>
        <div className="card-body">
          {loading ? (
            <div>Loading organization details...</div>
          ) : (
            <form onSubmit={handleSave}>
              <div className="form-group">
                <label className="form-label" htmlFor="compName">Organization Name</label>
                <input id="compName" className="form-control" value={name} onChange={(e) => setName(e.target.value)} maxLength={160} required />
              </div>
              <div className="form-group">
                <label className="form-label" htmlFor="compDomain">Email Domain</label>
                <input id="compDomain" className="form-control" value={domain} onChange={(e) => setDomain(e.target.value)} placeholder="company.com" />
                <small style={{ color: 'var(--text-secondary)', fontSize: 12 }}>
                  When set, new employee signups must use this email domain.
                </small>
              </div>
              <button type="submit" className="btn btn-primary" disabled={saving}>
                <Check size={15} /> {saving ? 'Saving...' : 'Save Company Settings'}
              </button>
            </form>
          )}
        </div>
      </section>
    </PortalLayout>
  );
}

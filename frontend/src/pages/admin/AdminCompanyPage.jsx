import React, { useEffect, useState } from 'react';
import { Building2, Check } from 'lucide-react';
import { apiGet, apiPut } from '../../api/client';
import { useAuth } from '../../context/AuthContext';
import PortalLayout from '../../components/PortalLayout';

const ORG_TYPES = [
  'IT Services',
  'Software & SaaS',
  'Enterprise / Corporate',
  'Healthcare',
  'Finance & Banking',
  'Education',
  'Retail & E-Commerce',
  'Manufacturing',
  'Other',
];

export default function AdminCompanyPage() {
  const { addToast } = useAuth();
  const [name, setName] = useState('');
  const [email, setEmail] = useState('');
  const [contactNumber, setContactNumber] = useState('');
  const [orgType, setOrgType] = useState('IT Services');
  const [domain, setDomain] = useState('');
  const [loading, setLoading] = useState(true);
  const [saving, setSaving] = useState(false);

  useEffect(() => {
    apiGet('/api/admin/company')
      .then((res) => {
        if (res.company) {
          setName(res.company.name || '');
          setEmail(res.company.email || '');
          setContactNumber(res.company.contact_number || '');
          setOrgType(res.company.org_type || 'IT Services');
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
      const res = await apiPut('/api/admin/company', {
        name,
        email,
        contact_number: contactNumber,
        org_type: orgType,
        domain,
      });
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
              <div className="form-grid" style={{ display: 'grid', gridTemplateColumns: '1fr 1fr', gap: 12 }}>
                <div className="form-group">
                  <label className="form-label" htmlFor="compEmail">Organization Email</label>
                  <input id="compEmail" type="email" className="form-control" value={email} onChange={(e) => setEmail(e.target.value)} placeholder="support@company.com" />
                </div>
                <div className="form-group">
                  <label className="form-label" htmlFor="compPhone">Contact Number</label>
                  <input id="compPhone" className="form-control" value={contactNumber} onChange={(e) => setContactNumber(e.target.value)} placeholder="+91 98765 43210" />
                </div>
              </div>
              <div className="form-grid" style={{ display: 'grid', gridTemplateColumns: '1fr 1fr', gap: 12 }}>
                <div className="form-group">
                  <label className="form-label" htmlFor="compType">Organization Type</label>
                  <select id="compType" className="form-control" value={orgType} onChange={(e) => setOrgType(e.target.value)}>
                    {ORG_TYPES.map((t) => (
                      <option key={t} value={t}>{t}</option>
                    ))}
                  </select>
                </div>
                <div className="form-group">
                  <label className="form-label" htmlFor="compDomain">Email Domain (Optional)</label>
                  <input id="compDomain" className="form-control" value={domain} onChange={(e) => setDomain(e.target.value)} placeholder="company.com" />
                </div>
              </div>
              <small style={{ display: 'block', color: 'var(--text-secondary)', fontSize: 12, marginBottom: 14 }}>
                When Email Domain is set, self-registering employees without an invite link must use that domain.
              </small>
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

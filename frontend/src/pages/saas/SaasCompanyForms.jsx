import React, { useEffect, useState } from 'react';
import { Link, useNavigate, useParams } from 'react-router-dom';
import { ArrowLeft, Check } from 'lucide-react';
import { apiGet, apiPost, apiPut } from '../../api/client';
import { useAuth } from '../../context/AuthContext';
import SaasLayout from '../../components/SaasLayout';
import { formatINR } from '../../utils/format';

export function SaasCompanyNewPage() {
  const { addToast } = useAuth();
  const navigate = useNavigate();
  const [plans, setPlans] = useState([]);
  const [name, setName] = useState('');
  const [email, setEmail] = useState('');
  const [contactNumber, setContactNumber] = useState('');
  const [orgType, setOrgType] = useState('IT Services');
  const [domain, setDomain] = useState('');
  const [planId, setPlanId] = useState('');
  const [adminName, setAdminName] = useState('');
  const [adminEmail, setAdminEmail] = useState('');
  const [adminPassword, setAdminPassword] = useState('');
  const [submitting, setSubmitting] = useState(false);

  useEffect(() => {
    apiGet('/api/saas/companies')
      .then((res) => {
        const list = res.active_plans || res.plans || [];
        setPlans(list);
        if (list.length) setPlanId(String(list[0].id));
      })
      .catch(() => {});
  }, []);

  const handleSubmit = async (e) => {
    e.preventDefault();
    setSubmitting(true);
    try {
      const res = await apiPost('/api/saas/companies', {
        name,
        email,
        contact_number: contactNumber,
        org_type: orgType,
        domain,
        plan_id: planId,
        admin_name: adminName,
        admin_email: adminEmail,
        admin_password: adminPassword,
      });
      addToast(res.message || 'Organization created.', 'success');
      navigate('/saas/companies');
    } catch (err) {
      addToast(err.message || 'Unable to create organization.', 'error');
    } finally {
      setSubmitting(false);
    }
  };

  return (
    <SaasLayout breadcrumb="New Organization">
      <div className="page-header">
        <div>
          <p className="eyebrow">Onboarding</p>
          <h1 className="page-title">Register New Organization</h1>
          <p className="page-subtitle">Provision a company workspace, initial plan, and Company Admin account.</p>
        </div>
        <Link to="/saas/companies" className="btn-secondary"><ArrowLeft size={14} /> Back to Organizations</Link>
      </div>

      <section className="card saas-form-card" style={{ maxWidth: 680 }}>
        <form onSubmit={handleSubmit}>
          <div className="form-group">
            <label className="form-label">Organization Name *</label>
            <input className="form-control" value={name} onChange={(e) => setName(e.target.value)} required placeholder="Acme Tech Pvt Ltd" />
          </div>
          <div className="form-grid">
            <div className="form-group">
              <label className="form-label">Organization Email</label>
              <input type="email" className="form-control" value={email} onChange={(e) => setEmail(e.target.value)} placeholder="support@acmetech.in" />
            </div>
            <div className="form-group">
              <label className="form-label">Contact Number</label>
              <input className="form-control" value={contactNumber} onChange={(e) => setContactNumber(e.target.value)} placeholder="+91 98765 43210" />
            </div>
          </div>
          <div className="form-grid">
            <div className="form-group">
              <label className="form-label">Organization Type</label>
              <input className="form-control" value={orgType} onChange={(e) => setOrgType(e.target.value)} placeholder="IT Services" />
            </div>
            <div className="form-group">
              <label className="form-label">Email Domain (Optional)</label>
              <input className="form-control" value={domain} onChange={(e) => setDomain(e.target.value)} placeholder="acmetech.in" />
            </div>
          </div>
          <div className="form-group">
            <label className="form-label">Subscription Plan *</label>
            <select className="form-control" value={planId} onChange={(e) => setPlanId(e.target.value)} required>
              {plans.map((p) => (
                <option key={p.id} value={p.id}>{p.name} ({formatINR(p.price)} / {p.billing_interval})</option>
              ))}
            </select>
          </div>

          <hr className="form-divider" />
          <h3 className="section-subtitle">Initial Company Admin Account</h3>

          <div className="form-grid">
            <div className="form-group">
              <label className="form-label">Admin Full Name *</label>
              <input className="form-control" value={adminName} onChange={(e) => setAdminName(e.target.value)} required />
            </div>
            <div className="form-group">
              <label className="form-label">Admin Email *</label>
              <input type="email" className="form-control" value={adminEmail} onChange={(e) => setAdminEmail(e.target.value)} required />
            </div>
          </div>
          <div className="form-group">
            <label className="form-label">Temporary Password (min 8 chars) *</label>
            <input type="password" minLength={8} className="form-control" value={adminPassword} onChange={(e) => setAdminPassword(e.target.value)} required />
          </div>
          <button type="submit" className="btn-primary" disabled={submitting}>
            <Check size={14} /> {submitting ? 'Creating...' : 'Create Organization'}
          </button>
        </form>
      </section>
    </SaasLayout>
  );
}

export function SaasCompanyEditPage() {
  const { id } = useParams();
  const { addToast } = useAuth();
  const navigate = useNavigate();
  const [plans, setPlans] = useState([]);
  const [name, setName] = useState('');
  const [email, setEmail] = useState('');
  const [contactNumber, setContactNumber] = useState('');
  const [orgType, setOrgType] = useState('IT Services');
  const [domain, setDomain] = useState('');
  const [status, setStatus] = useState('active');
  const [planId, setPlanId] = useState('');
  const [loading, setLoading] = useState(true);

  useEffect(() => {
    apiGet(`/api/saas/companies/${id}`)
      .then((res) => {
        setPlans(res.plans || []);
        if (res.company) {
          setName(res.company.name || '');
          setEmail(res.company.email || '');
          setContactNumber(res.company.contact_number || '');
          setOrgType(res.company.org_type || '');
          setDomain(res.company.domain || '');
          setStatus(res.company.status || 'active');
          setPlanId(res.company.plan_id ? String(res.company.plan_id) : '');
        }
      })
      .catch((err) => addToast(err.message || 'Organization not found.', 'error'))
      .finally(() => setLoading(false));
  }, [id, addToast]);

  const handleSave = async (e) => {
    e.preventDefault();
    try {
      const res = await apiPut(`/api/saas/companies/${id}`, {
        name,
        email,
        contact_number: contactNumber,
        org_type: orgType,
        domain,
        status,
        plan_id: planId || null,
      });
      addToast(res.message || 'Organization updated.', 'success');
      navigate('/saas/companies');
    } catch (err) {
      addToast(err.message || 'Could not update organization.', 'error');
    }
  };

  return (
    <SaasLayout breadcrumb="Edit Organization">
      <div className="page-header">
        <div>
          <p className="eyebrow">Workspace Management</p>
          <h1 className="page-title">Edit Organization</h1>
        </div>
        <Link to="/saas/companies" className="btn-secondary"><ArrowLeft size={14} /> Back to Organizations</Link>
      </div>

      <section className="card saas-form-card" style={{ maxWidth: 640 }}>
        {loading ? (
          <div>Loading organization details...</div>
        ) : (
          <form onSubmit={handleSave}>
            <div className="form-group">
              <label className="form-label">Organization Name</label>
              <input className="form-control" value={name} onChange={(e) => setName(e.target.value)} required />
            </div>
            <div className="form-grid">
              <div className="form-group">
                <label className="form-label">Organization Email</label>
                <input type="email" className="form-control" value={email} onChange={(e) => setEmail(e.target.value)} />
              </div>
              <div className="form-group">
                <label className="form-label">Contact Number</label>
                <input className="form-control" value={contactNumber} onChange={(e) => setContactNumber(e.target.value)} />
              </div>
            </div>
            <div className="form-grid">
              <div className="form-group">
                <label className="form-label">Organization Type</label>
                <input className="form-control" value={orgType} onChange={(e) => setOrgType(e.target.value)} />
              </div>
              <div className="form-group">
                <label className="form-label">Email Domain</label>
                <input className="form-control" value={domain} onChange={(e) => setDomain(e.target.value)} />
              </div>
            </div>
            <div className="form-grid">
              <div className="form-group">
                <label className="form-label">Status</label>
                <select className="form-control" value={status} onChange={(e) => setStatus(e.target.value)}>
                  <option value="active">Active</option>
                  <option value="suspended">Suspended</option>
                </select>
              </div>
              <div className="form-group">
                <label className="form-label">Subscription Plan</label>
                <select className="form-control" value={planId} onChange={(e) => setPlanId(e.target.value)}>
                  {plans.map((p) => (
                    <option key={p.id} value={p.id}>{p.name} ({formatINR(p.price)})</option>
                  ))}
                </select>
              </div>
            </div>
            <button type="submit" className="btn-primary"><Check size={14} /> Save Organization</button>
          </form>
        )}
      </section>
    </SaasLayout>
  );
}

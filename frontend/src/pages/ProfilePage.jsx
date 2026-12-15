import React, { useEffect, useState } from 'react';
import { CheckCircle2, UserCircle } from 'lucide-react';
import { apiGet, apiPut } from '../api/client';
import { useAuth } from '../context/AuthContext';
import PortalLayout from '../components/PortalLayout';
import SaasLayout from '../components/SaasLayout';

export default function ProfilePage() {
  const { user, refreshAuth, addToast, impersonation } = useAuth();
  const [name, setName] = useState(user?.name || '');
  const [email, setEmail] = useState(user?.email || '');
  const [saving, setSaving] = useState(false);

  useEffect(() => {
    apiGet('/api/auth/profile')
      .then((res) => {
        if (res.user) {
          setName(res.user.name || '');
          setEmail(res.user.email || '');
        }
      })
      .catch(() => {});
  }, []);

  const handleSave = async (e) => {
    e.preventDefault();
    setSaving(true);
    try {
      const res = await apiPut('/api/auth/profile', { name, email });
      addToast(res.message || 'Profile updated.', 'success');
      await refreshAuth();
    } catch (err) {
      addToast(err.message || 'Unable to update profile.', 'error');
    } finally {
      setSaving(false);
    }
  };

  const inner = (
    <>
      <div className="page-header">
        <div>
          <h1 className="page-title">My Profile</h1>
          <p className="page-subtitle">Manage your account display name and contact email.</p>
        </div>
      </div>

      <section className="card" style={{ maxWidth: 620 }}>
        <div className="card-header">
          <div style={{ display: 'flex', alignItems: 'center', gap: 10 }}>
            <UserCircle size={20} color="var(--brand-600)" />
            <h2 className="card-title">Account Details</h2>
          </div>
        </div>
        <div className="card-body">
          {impersonation && (
            <div className="alert alert-warning" style={{ marginBottom: 14 }}>
              Account profile edits are disabled while inspecting this account in a support impersonation session.
            </div>
          )}
          <form onSubmit={handleSave}>
            <div className="form-group">
              <label className="form-label" htmlFor="profName">Full Name</label>
              <input id="profName" className="form-control" value={name} onChange={(e) => setName(e.target.value)} required disabled={Boolean(impersonation)} />
            </div>
            <div className="form-group">
              <label className="form-label" htmlFor="profEmail">Email Address</label>
              <input id="profEmail" type="email" className="form-control" value={email} onChange={(e) => setEmail(e.target.value)} required disabled={Boolean(impersonation)} />
            </div>
            <div className="form-group">
              <label className="form-label">Role</label>
              <input className="form-control" value={(user?.role || '').replace('_', ' ')} readOnly disabled />
            </div>
            {user?.team && (
              <div className="form-group">
                <label className="form-label">Team</label>
                <input className="form-control" value={user.team} readOnly disabled />
              </div>
            )}
            <button type="submit" className="btn btn-primary" disabled={saving || Boolean(impersonation)}>
              <CheckCircle2 size={15} /> {saving ? 'Saving...' : 'Save Changes'}
            </button>
          </form>
        </div>
      </section>
    </>
  );

  if (user?.role === 'super_admin') {
    return <SaasLayout breadcrumb="Profile">{inner}</SaasLayout>;
  }
  return <PortalLayout>{inner}</PortalLayout>;
}

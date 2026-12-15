import React, { useEffect, useState } from 'react';
import { Bell, Check, Clock, GitBranch } from 'lucide-react';
import { apiGet, apiPost } from '../../api/client';
import { useAuth } from '../../context/AuthContext';
import PortalLayout from '../../components/PortalLayout';

export default function AdminAutomationPage() {
  const { addToast } = useAuth();
  const [assignment, setAssignment] = useState('Hardware');
  const [autoClose, setAutoClose] = useState('48');
  const [notifyTech, setNotifyTech] = useState(true);
  const [notifyUser, setNotifyUser] = useState(true);
  const [loading, setLoading] = useState(true);
  const [saving, setSaving] = useState(false);

  useEffect(() => {
    apiGet('/api/admin/automation')
      .then((res) => {
        const r = res.rules;
        if (r) {
          setAssignment(r.assignment || 'Hardware');
          setAutoClose(String(r.auto_close || '48'));
          setNotifyTech(Boolean(r.notify_technician));
          setNotifyUser(Boolean(r.notify_user));
        }
      })
      .catch((err) => addToast(err.message || 'Unable to load automation rules.', 'error'))
      .finally(() => setLoading(false));
  }, [addToast]);

  const handleSave = async (e) => {
    e.preventDefault();
    setSaving(true);
    try {
      const res = await apiPost('/api/admin/automation', {
        assignment,
        auto_close: autoClose,
        notify_technician: notifyTech,
        notify_user: notifyUser,
      });
      addToast(res.message || 'Automation rules saved.', 'success');
    } catch (err) {
      addToast(err.message || 'Could not save automation rules.', 'error');
    } finally {
      setSaving(false);
    }
  };

  return (
    <PortalLayout portalRole="company_admin">
      <div className="page-header">
        <div>
          <div className="breadcrumb"><span>Intelligence &amp; Operations</span> &rsaquo; <span>Automation Rules</span></div>
          <h1 className="page-title">Automation Rules</h1>
          <p className="page-subtitle">Configure automatic ticket assignment, resolution auto-closure, and notifications.</p>
        </div>
      </div>

      {loading ? (
        <div className="card"><div className="card-body">Loading rules...</div></div>
      ) : (
        <form onSubmit={handleSave} className="automation-container">
          <div className="rules-grid">
            <div className="rule-card">
              <span className="rule-card-icon"><GitBranch size={18} /></span>
              <h3>Auto-Assign Tickets</h3>
              <p>Automatically route incoming tickets to the specialist team matching the selected category.</p>
              <div className="form-group" style={{ marginBottom: 0 }}>
                <label className="form-label">Default Routing Category</label>
                <select className="form-control" value={assignment} onChange={(e) => setAssignment(e.target.value)}>
                  <option value="Hardware">Hardware &rarr; Hardware Team</option>
                  <option value="Software">Software &rarr; Software Team</option>
                  <option value="Network">Network &rarr; Networking Team</option>
                </select>
              </div>
            </div>

            <div className="rule-card">
              <span className="rule-card-icon"><Clock size={18} /></span>
              <h3>Auto-Close Resolved Tickets</h3>
              <p>Automatically finalize and archive resolved tickets after an inactivity period.</p>
              <div className="form-group" style={{ marginBottom: 0 }}>
                <label className="form-label">Inactivity Window</label>
                <select className="form-control" value={autoClose} onChange={(e) => setAutoClose(e.target.value)}>
                  <option value="24">After 24 Hours</option>
                  <option value="48">After 48 Hours</option>
                  <option value="72">After 72 Hours</option>
                </select>
              </div>
            </div>

            <div className="rule-card">
              <span className="rule-card-icon"><Bell size={18} /></span>
              <h3>Event Notifications</h3>
              <p>Choose whether technicians and end users receive automatic notifications on ticket events.</p>
              <label className="checkbox-row">
                <input type="checkbox" checked={notifyTech} onChange={(e) => setNotifyTech(e.target.checked)} />
                <span>Notify assigned technician on new tickets</span>
              </label>
              <label className="checkbox-row">
                <input type="checkbox" checked={notifyUser} onChange={(e) => setNotifyUser(e.target.checked)} />
                <span>Notify user on status &amp; comment updates</span>
              </label>
            </div>
          </div>

          <div style={{ display: 'flex', justifyContent: 'flex-end' }}>
            <button type="submit" className="btn btn-primary btn-lg" disabled={saving}>
              <Check size={16} /> {saving ? 'Saving...' : 'Save Automation Rules'}
            </button>
          </div>
        </form>
      )}
    </PortalLayout>
  );
}

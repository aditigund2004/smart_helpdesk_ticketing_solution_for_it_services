import React, { useState } from 'react';
import { useNavigate } from 'react-router-dom';
import { LogOut } from 'lucide-react';
import { useAuth } from '../context/AuthContext';

export default function ImpersonationBanner() {
  const { impersonation, exitImpersonation, addToast } = useAuth();
  const [exiting, setExiting] = useState(false);
  const navigate = useNavigate();

  if (!impersonation) return null;

  const handleExit = async () => {
    setExiting(true);
    try {
      await exitImpersonation();
      navigate('/saas/impersonation', { replace: true });
    } catch (err) {
      addToast(err.message || 'Unable to exit impersonation.', 'error');
    } finally {
      setExiting(false);
    }
  };

  return (
    <div className="impersonation-banner" role="status" aria-live="polite">
      <div className="impersonation-banner-copy">
        <span className="impersonation-live-dot" aria-hidden="true" />
        <div>
          <strong>Support session active</strong>
          <span>
            Viewing as {impersonation.target_name} &middot; {impersonation.target_role} &middot; {impersonation.company_name}
          </span>
        </div>
        <small className="impersonation-reason">Reason: {impersonation.reason}</small>
      </div>
      <button type="button" className="impersonation-exit" onClick={handleExit} disabled={exiting}>
        <LogOut size={14} />
        <span>{exiting ? 'Exiting...' : 'Exit impersonation'}</span>
      </button>
    </div>
  );
}

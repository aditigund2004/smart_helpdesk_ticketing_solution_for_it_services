import React from 'react';
import { useLocation, useNavigate } from 'react-router-dom';

export default function FeatureBlockedPage() {
  const location = useLocation();
  const navigate = useNavigate();
  const state = location.state || {};

  return (
    <div style={{ display: 'grid', placeItems: 'center', minHeight: '100vh', padding: 20, background: 'var(--bg-canvas)' }}>
      <div className="card" style={{ maxWidth: 500, width: '100%', padding: 28 }}>
        <span
          style={{
            display: 'inline-block',
            padding: '4px 10px',
            borderRadius: 999,
            fontSize: 12,
            fontWeight: 600,
            background: '#fef2f2',
            color: '#dc2626',
            marginBottom: 12,
          }}
        >
          Access Restricted (403)
        </span>
        <h1 style={{ margin: '0 0 8px', fontSize: 20 }}>{state.featureName || 'Feature Unavailable'}</h1>
        <p style={{ margin: '0 0 20px', color: 'var(--text-secondary)', lineHeight: 1.55, fontSize: 14 }}>
          {state.reason || 'This feature is disabled for your organization or outside your current subscription plan.'}
        </p>
        <button type="button" className="btn btn-primary" onClick={() => navigate(-1)}>
          Go Back
        </button>
      </div>
    </div>
  );
}

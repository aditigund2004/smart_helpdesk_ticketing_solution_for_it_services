import React, { useEffect, useState } from 'react';
import { apiGet } from '../../api/client';
import { useAuth } from '../../context/AuthContext';
import PortalLayout from '../../components/PortalLayout';
import AnalyticsReportsView from '../../components/AnalyticsReportsView';

export default function AdminReportsPage() {
  const { addToast } = useAuth();
  const [metrics, setMetrics] = useState({});
  const [loading, setLoading] = useState(true);

  useEffect(() => {
    apiGet('/api/admin/reports')
      .then((res) => setMetrics(res.metrics || {}))
      .catch((err) => addToast(err.message || 'Unable to load reports.', 'error'))
      .finally(() => setLoading(false));
  }, [addToast]);

  return (
    <PortalLayout portalRole="company_admin">
      <div className="page-header">
        <div>
          <div className="breadcrumb"><span>Intelligence &amp; Operations</span> &rsaquo; <span>Reports &amp; Analytics</span></div>
          <h1 className="page-title">Organization Reports &amp; Analytics</h1>
          <p className="page-subtitle">Resolution rates, category volumes, SLA compliance, and service trends.</p>
        </div>
      </div>
      {loading ? <div className="card"><div className="card-body">Loading analytics...</div></div> : <AnalyticsReportsView metrics={metrics} />}
    </PortalLayout>
  );
}

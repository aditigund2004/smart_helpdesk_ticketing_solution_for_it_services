import React, { useEffect, useState } from 'react';
import { apiGet } from '../../api/client';
import { useAuth } from '../../context/AuthContext';
import PortalLayout from '../../components/PortalLayout';
import AnalyticsReportsView from '../../components/AnalyticsReportsView';

export default function TechReportsPage() {
  const { addToast } = useAuth();
  const [metrics, setMetrics] = useState({});
  const [loading, setLoading] = useState(true);

  useEffect(() => {
    apiGet('/api/technician/reports')
      .then((res) => setMetrics(res.metrics || {}))
      .catch((err) => addToast(err.message || 'Unable to load reports.', 'error'))
      .finally(() => setLoading(false));
  }, [addToast]);

  return (
    <PortalLayout portalRole="technician">
      <div className="page-header">
        <div>
          <div className="breadcrumb"><span>Intelligence</span> &rsaquo; <span>Reports &amp; Analytics</span></div>
          <h1 className="page-title">Service Desk Reports</h1>
          <p className="page-subtitle">Real-time volume trends, SLA compliance, and resolution performance.</p>
        </div>
      </div>
      {loading ? <div className="card"><div className="card-body">Loading analytics...</div></div> : <AnalyticsReportsView metrics={metrics} />}
    </PortalLayout>
  );
}

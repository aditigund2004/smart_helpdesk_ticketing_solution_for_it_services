import React, { useEffect, useState } from 'react';
import { apiGet } from '../../api/client';
import { useAuth } from '../../context/AuthContext';
import PortalLayout from '../../components/PortalLayout';
import AiInsightsView from '../../components/AiInsightsView';

export default function TechAiInsightsPage() {
  const { addToast } = useAuth();
  const [data, setData] = useState({ metrics: {}, flagged_tickets: [], technicians: [] });
  const [loading, setLoading] = useState(true);

  useEffect(() => {
    apiGet('/api/technician/ai-insights')
      .then((res) => setData(res))
      .catch((err) => addToast(err.message || 'Unable to load AI insights.', 'error'))
      .finally(() => setLoading(false));
  }, [addToast]);

  return (
    <PortalLayout portalRole="technician">
      <div className="page-header">
        <div>
          <div className="breadcrumb"><span>Intelligence</span> &rsaquo; <span>AI Insights</span></div>
          <h1 className="page-title">AI Operations &amp; Triage Insights</h1>
          <p className="page-subtitle">ML urgency signals, sentiment detection, and recurring incident patterns.</p>
        </div>
      </div>
      {loading ? (
        <div className="card"><div className="card-body">Loading AI insights...</div></div>
      ) : (
        <AiInsightsView
          metrics={data.metrics}
          flaggedTickets={data.flagged_tickets}
          technicians={data.technicians}
          detailPrefix="/technician/ticket"
        />
      )}
    </PortalLayout>
  );
}

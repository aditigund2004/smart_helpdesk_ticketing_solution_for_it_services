import React, { useEffect, useMemo, useState } from 'react';
import { apiGet } from '../../api/client';
import { useAuth } from '../../context/AuthContext';
import SaasLayout from '../../components/SaasLayout';
import ChartBox from '../../components/ChartBox';
import { formatINR } from '../../utils/format';

export function SaasRevenueReportsPage() {
  const { addToast } = useAuth();
  const [period, setPeriod] = useState('monthly');
  const [data, setData] = useState(null);
  useEffect(() => {
    apiGet(`/api/saas/revenue-reports?period=${encodeURIComponent(period)}`).then(setData).catch((e) => addToast(e.message, 'error'));
  }, [addToast, period]);

  const rev = data?.rev || {};
  const ov = data?.overview || {};
  const br = data?.billing_report || {};
  const chartData = useMemo(() => ({
    labels: br.labels?.length ? br.labels : (rev.monthly_labels || rev.labels || ['Total']),
    datasets: [{
      label: 'Collected Revenue (INR)',
      data: br.collected_values?.length ? br.collected_values : (rev.monthly_values || rev.values || [rev.total_paid || 0]),
      backgroundColor: '#2563eb',
      borderRadius: 6,
    }],
  }), [rev, br]);

  return (
    <SaasLayout breadcrumb="Revenue Reports">
      <div className="page-header">
        <div><p className="eyebrow">Financial Analytics</p><h1 className="page-title">Revenue Reports (INR)</h1></div>
        <div className="page-actions">
          {['daily', 'monthly', 'yearly'].map((p) => (
            <button key={p} type="button" className={period === p ? 'btn-primary btn-sm' : 'btn-secondary btn-sm'} onClick={() => setPeriod(p)}>
              {p.charAt(0).toUpperCase() + p.slice(1)}
            </button>
          ))}
        </div>
      </div>
      <div className="stats-grid" style={{ marginBottom: 16 }}>
        <div className="stat-card"><span className="stat-label">Collected Revenue</span><span className="stat-value">{formatINR(ov.collected_payments_inr ?? rev.total_paid ?? 0)}</span></div>
        <div className="stat-card"><span className="stat-label">Pending Revenue</span><span className="stat-value">{formatINR(ov.pending_payments_inr ?? rev.total_pending ?? 0)}</span></div>
        <div className="stat-card"><span className="stat-label">GST Collected</span><span className="stat-value">{formatINR(ov.gst_collected_inr || 0)}</span></div>
        <div className="stat-card"><span className="stat-label">Overdue / Failed</span><span className="stat-value">{formatINR((ov.overdue_payments_inr || 0) + (ov.failed_payments_inr || 0) || rev.total_overdue || 0)}</span></div>
      </div>
      <section className="card panel">
        <h2 className="panel-title" style={{ marginBottom: 12 }}>{period.charAt(0).toUpperCase() + period.slice(1)} Collection Summary (INR)</h2>
        <ChartBox type="bar" data={chartData} height={260} />
      </section>
    </SaasLayout>
  );
}

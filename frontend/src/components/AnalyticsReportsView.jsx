import React, { useMemo } from 'react';
import { BarChart3, CheckCircle2, Clock, AlertTriangle, Ticket } from 'lucide-react';
import ChartBox from './ChartBox';

export default function AnalyticsReportsView({ metrics = {} }) {
  const statusMap = metrics.status_count || {};
  const categoryMap = metrics.category_count || {};
  const priorityMap = metrics.priority_count || {};
  const trendLabels = metrics.trend_labels || [];
  const trendValues = metrics.trend_values || [];

  const trendChart = useMemo(
    () => ({
      labels: trendLabels,
      datasets: [
        {
          label: 'Ticket Volume',
          data: trendValues,
          borderColor: '#2563eb',
          backgroundColor: 'rgba(37, 99, 235, 0.12)',
          tension: 0.3,
          fill: true,
        },
      ],
    }),
    [trendLabels, trendValues]
  );

  const categoryChart = useMemo(
    () => ({
      labels: Object.keys(categoryMap),
      datasets: [
        {
          label: 'Tickets',
          data: Object.values(categoryMap),
          backgroundColor: ['#2563eb', '#16a34a', '#d97706', '#7c3aed', '#0891b2'],
          borderRadius: 6,
        },
      ],
    }),
    [categoryMap]
  );

  const priorityChart = useMemo(
    () => ({
      labels: Object.keys(priorityMap),
      datasets: [
        {
          data: Object.values(priorityMap),
          backgroundColor: ['#dc2626', '#ea580c', '#d97706', '#16a34a'],
        },
      ],
    }),
    [priorityMap]
  );

  const statusChart = useMemo(
    () => ({
      labels: Object.keys(statusMap),
      datasets: [
        {
          label: 'Count',
          data: Object.values(statusMap),
          backgroundColor: ['#2563eb', '#d97706', '#64748b', '#16a34a', '#334155'],
          borderRadius: 6,
        },
      ],
    }),
    [statusMap]
  );

  return (
    <>
      <div className="kpi-grid">
        <div className="kpi-card">
          <div className="kpi-top"><span className="kpi-label">Total Tickets</span><span className="kpi-icon blue"><Ticket size={17} /></span></div>
          <div className="kpi-value">{metrics.total || 0}</div>
          <div className="kpi-foot">All recorded incidents</div>
        </div>
        <div className="kpi-card">
          <div className="kpi-top"><span className="kpi-label">Resolved Rate</span><span className="kpi-icon green"><CheckCircle2 size={17} /></span></div>
          <div className="kpi-value">
            {metrics.total ? Math.round(((metrics.resolved || 0) / metrics.total) * 100) : 0}%
          </div>
          <div className="kpi-foot">{metrics.resolved || 0} resolved</div>
        </div>
        <div className="kpi-card">
          <div className="kpi-top"><span className="kpi-label">SLA Compliance</span><span className="kpi-icon amber"><AlertTriangle size={17} /></span></div>
          <div className="kpi-value">{metrics.sla_compliance_pct ?? 100}%</div>
          <div className="kpi-foot">{metrics.overdue_count || 0} overdue</div>
        </div>
        <div className="kpi-card">
          <div className="kpi-top"><span className="kpi-label">Avg Resolution Time</span><span className="kpi-icon blue"><Clock size={17} /></span></div>
          <div className="kpi-value">{metrics.avg_resolution_hours ?? 0}h</div>
          <div className="kpi-foot">Mean time to resolve</div>
        </div>
      </div>

      <div style={{ display: 'grid', gridTemplateColumns: 'repeat(auto-fit, minmax(340px, 1fr))', gap: 18 }}>
        <section className="card">
          <div className="card-header"><h2 className="card-title"><BarChart3 size={15} style={{ marginRight: 6 }} />Ticket Volume Trend</h2></div>
          <div className="card-body"><ChartBox type="line" data={trendChart} height={240} /></div>
        </section>
        <section className="card">
          <div className="card-header"><h2 className="card-title">Tickets by Category</h2></div>
          <div className="card-body"><ChartBox type="bar" data={categoryChart} height={240} /></div>
        </section>
        <section className="card">
          <div className="card-header"><h2 className="card-title">Tickets by Priority</h2></div>
          <div className="card-body"><ChartBox type="doughnut" data={priorityChart} height={240} /></div>
        </section>
        <section className="card">
          <div className="card-header"><h2 className="card-title">Status Breakdown</h2></div>
          <div className="card-body"><ChartBox type="bar" data={statusChart} height={240} /></div>
        </section>
      </div>
    </>
  );
}

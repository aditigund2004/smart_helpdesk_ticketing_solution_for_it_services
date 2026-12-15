import React from 'react';
import { Link } from 'react-router-dom';
import { AlertTriangle, Cpu, ShieldAlert, Sparkles, Users } from 'lucide-react';
import { PriorityBadge, StatusBadge } from './StatusBadge';

export default function AiInsightsView({ metrics = {}, flaggedTickets = [], technicians = [], detailPrefix = '/admin/ticket' }) {
  const categoryEntries = Object.entries(metrics.category_count || {});
  const totalTickets = metrics.total || 0;

  return (
    <>
      <div className="kpi-grid">
        <div className="kpi-card">
          <div className="kpi-top">
            <span className="kpi-label">Analyzed Tickets</span>
            <span className="kpi-icon blue"><Cpu size={17} /></span>
          </div>
          <div className="kpi-value">{totalTickets}</div>
          <div className="kpi-foot">ML classification coverage</div>
        </div>
        <div className="kpi-card">
          <div className="kpi-top">
            <span className="kpi-label">Urgency / Sentiment Flags</span>
            <span className="kpi-icon red"><AlertTriangle size={17} /></span>
          </div>
          <div className="kpi-value">{flaggedTickets.length}</div>
          <div className="kpi-foot">High-urgency or escalated signals</div>
        </div>
        <div className="kpi-card">
          <div className="kpi-top">
            <span className="kpi-label">SLA Compliance</span>
            <span className="kpi-icon green"><ShieldAlert size={17} /></span>
          </div>
          <div className="kpi-value">{metrics.sla_compliance_pct ?? 100}%</div>
          <div className="kpi-foot">{metrics.overdue_count || 0} overdue tickets</div>
        </div>
        <div className="kpi-card">
          <div className="kpi-top">
            <span className="kpi-label">Active Specialists</span>
            <span className="kpi-icon amber"><Users size={17} /></span>
          </div>
          <div className="kpi-value">{technicians.length}</div>
          <div className="kpi-foot">Available for AI assignment</div>
        </div>
      </div>

      <div style={{ display: 'grid', gridTemplateColumns: 'minmax(0, 1.4fr) minmax(260px, 0.9fr)', gap: 18 }}>
        <section className="card">
          <div className="card-header">
            <div style={{ display: 'flex', alignItems: 'center', gap: 8 }}>
              <Sparkles size={17} color="var(--brand-600)" />
              <h2 className="card-title">Tickets Needing Immediate Attention (Sentiment &amp; Urgency)</h2>
            </div>
          </div>
          <div className="card-body">
            {flaggedTickets.length === 0 ? (
              <div className="empty-state">No high-risk sentiment or urgency flags detected right now.</div>
            ) : (
              <div className="ticket-list">
                {flaggedTickets.map((t) => (
                  <div key={t.id} className="ticket-row-card">
                    <div className="ticket-row-main">
                      <div style={{ display: 'flex', gap: 8, alignItems: 'center', marginBottom: 4 }}>
                        <span className="ticket-id">{t.ticket_number || `TCK-${t.id}`}</span>
                        <PriorityBadge priority={t.priority} />
                        <StatusBadge status={t.status} />
                        <span className={`badge ${t.urgency?.level === 'danger' ? 'priority-critical' : 'priority-high'}`}>
                          {t.urgency?.label || 'Urgent'}
                        </span>
                      </div>
                      <Link to={`${detailPrefix}/${t.id}`} style={{ fontWeight: 600, fontSize: 14 }}>
                        {t.title}
                      </Link>
                      <div style={{ fontSize: 12, color: 'var(--text-secondary)', marginTop: 2 }}>
                        Category: {t.category} &bull; {t.urgency?.reason || 'Urgency keywords detected'}
                      </div>
                    </div>
                    <Link to={`${detailPrefix}/${t.id}`} className="btn btn-secondary btn-sm">Inspect</Link>
                  </div>
                ))}
              </div>
            )}
          </div>
        </section>

        <section className="card">
          <div className="card-header">
            <h2 className="card-title">Recurring Issue Patterns</h2>
          </div>
          <div className="card-body" style={{ display: 'flex', flexDirection: 'column', gap: 12 }}>
            {categoryEntries.length === 0 ? (
              <div className="empty-state">No category distribution available yet.</div>
            ) : (
              categoryEntries.map(([cat, count]) => {
                const pct = totalTickets ? Math.round((count / totalTickets) * 100) : 0;
                return (
                  <div key={cat}>
                    <div style={{ display: 'flex', justifyContent: 'space-between', fontSize: 13, marginBottom: 4 }}>
                      <strong>{cat}</strong>
                      <span style={{ color: 'var(--text-secondary)' }}>{count} tickets ({pct}%)</span>
                    </div>
                    <div style={{ height: 7, borderRadius: 99, background: 'var(--bg-subtle)', overflow: 'hidden' }}>
                      <div style={{ width: `${pct}%`, height: '100%', background: 'var(--brand-600)' }} />
                    </div>
                  </div>
                );
              })
            )}
          </div>
        </section>
      </div>
    </>
  );
}

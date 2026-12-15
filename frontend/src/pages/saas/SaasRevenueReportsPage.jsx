import React, { useCallback, useEffect, useMemo, useState } from 'react';
import { Link } from 'react-router-dom';
import {
  ArrowDownRight,
  ArrowUpDown,
  ArrowUpRight,
  Award,
  Download,
  FileSpreadsheet,
  FileText,
  RefreshCw,
  Search,
} from 'lucide-react';
import { apiGet } from '../../api/client';
import { useAuth } from '../../context/AuthContext';
import SaasLayout from '../../components/SaasLayout';
import ChartBox from '../../components/ChartBox';
import { formatDateTime, formatINR } from '../../utils/format';

const TABS = [
  { id: 'overview', label: 'Overview & Trends' },
  { id: 'orgs_plans', label: 'Organizations & Plans' },
  { id: 'payments_dues', label: 'Subscriptions, Payments & Dues' },
  { id: 'tax_refunds', label: 'Tax (GST) & Refunds' },
];

const REFUND_BADGE = {
  pending: 'status-pending',
  approved: 'status-progress',
  processed: 'status-resolved',
  rejected: 'status-overdue',
};

function GrowthPill({ value, label }) {
  if (value === null || value === undefined) {
    return <span className="stat-note">{label}: N/A (no prior baseline)</span>;
  }
  const positive = value >= 0;
  return (
    <span className="stat-note" style={{ color: positive ? '#16a34a' : '#dc2626', display: 'inline-flex', alignItems: 'center', gap: 3, fontWeight: 600 }}>
      {positive ? <ArrowUpRight size={13} /> : <ArrowDownRight size={13} />}
      {positive ? '+' : ''}{value}% {label}
    </span>
  );
}

export default function SaasRevenueReportsPage() {
  const { addToast } = useAuth();
  const [data, setData] = useState(null);
  const [loading, setLoading] = useState(true);
  const [tab, setTab] = useState('overview');

  // Filters
  const [granularity, setGranularity] = useState('monthly');
  const [dateFrom, setDateFrom] = useState('');
  const [dateTo, setDateTo] = useState('');
  const [planId, setPlanId] = useState('');
  const [companyId, setCompanyId] = useState('');

  // Org table search, sort, pagination
  const [orgSearch, setOrgSearch] = useState('');
  const [sortBy, setSortBy] = useState('net_revenue_inr');
  const [sortDir, setSortDir] = useState('desc');
  const [page, setPage] = useState(1);
  const pageSize = 10;

  const queryString = useMemo(() => {
    const p = new URLSearchParams();
    p.set('granularity', granularity);
    if (dateFrom) p.set('date_from', dateFrom);
    if (dateTo) p.set('date_to', dateTo);
    if (planId) p.set('plan_id', planId);
    if (companyId) p.set('company_id', companyId);
    return p.toString();
  }, [granularity, dateFrom, dateTo, planId, companyId]);

  const loadReports = useCallback(() => {
    setLoading(true);
    apiGet(`/api/saas/revenue-reports?${queryString}`)
      .then(setData)
      .catch((e) => addToast(e.message, 'error'))
      .finally(() => setLoading(false));
  }, [addToast, queryString]);

  useEffect(() => {
    loadReports();
  }, [loadReports]);

  const ov = data?.overview || {};
  const trends = data?.trends || {};
  const orgRows = data?.organization_revenue || [];
  const topOrgs = data?.top_organizations || [];
  const planRows = data?.plan_revenue || [];
  const movements = data?.subscription_movements || [];
  const paySummary = data?.payment_summary || {};
  const outstandingList = data?.outstanding_invoices || [];
  const refunds = data?.refunds || [];
  const plans = data?.plans || [];
  const companies = data?.companies || [];

  const filteredSortedOrgs = useMemo(() => {
    const q = orgSearch.trim().toLowerCase();
    const list = orgRows.filter((o) =>
      !q || `${o.company_name || ''} ${o.plan_name || ''}`.toLowerCase().includes(q)
    );
    list.sort((a, b) => {
      const av = a[sortBy] ?? 0;
      const bv = b[sortBy] ?? 0;
      if (typeof av === 'string') {
        return sortDir === 'asc' ? av.localeCompare(String(bv)) : String(bv).localeCompare(av);
      }
      return sortDir === 'asc' ? Number(av) - Number(bv) : Number(bv) - Number(av);
    });
    return list;
  }, [orgRows, orgSearch, sortBy, sortDir]);

  useEffect(() => {
    setPage(1);
  }, [orgSearch, sortBy, sortDir, queryString]);

  const totalPages = Math.max(1, Math.ceil(filteredSortedOrgs.length / pageSize));
  const pagedOrgs = filteredSortedOrgs.slice((page - 1) * pageSize, page * pageSize);

  const toggleSort = (col) => {
    if (sortBy === col) {
      setSortDir((d) => (d === 'desc' ? 'asc' : 'desc'));
    } else {
      setSortBy(col);
      setSortDir('desc');
    }
  };

  const trendChartData = useMemo(() => ({
    labels: trends.labels?.length ? trends.labels : ['No Activity'],
    datasets: [
      {
        label: 'Gross Collected (INR)',
        data: trends.gross_values?.length ? trends.gross_values : [0],
        backgroundColor: '#2563eb',
        borderRadius: 6,
      },
      {
        label: 'Net Revenue (INR)',
        data: trends.net_values?.length ? trends.net_values : [0],
        backgroundColor: '#16a34a',
        borderRadius: 6,
      },
      {
        label: 'GST Collected (INR)',
        data: trends.gst_values?.length ? trends.gst_values : [0],
        backgroundColor: '#d97706',
        borderRadius: 6,
      },
    ],
  }), [trends]);

  const planChartData = useMemo(() => ({
    labels: planRows.map((p) => p.plan_name),
    datasets: [
      {
        label: 'Net Revenue (INR)',
        data: planRows.map((p) => p.net_revenue_inr || 0),
        backgroundColor: '#2563eb',
        borderRadius: 6,
      },
      {
        label: 'Estimated MRR (INR)',
        data: planRows.map((p) => p.estimated_mrr_inr || 0),
        backgroundColor: '#16a34a',
        borderRadius: 6,
      },
    ],
  }), [planRows]);

  return (
    <SaasLayout breadcrumb="Revenue Reports">
      <div className="page-header">
        <div>
          <p className="eyebrow">Financial Analytics &amp; Tax Reporting</p>
          <h1 className="page-title">Revenue Reports (INR)</h1>
          <p className="page-subtitle">
            Verified payment collections, net revenue post refunds, GST breakdowns, plan performance, and multi-format exports.
          </p>
        </div>
        <div className="page-actions">
          <button type="button" className="btn-secondary" onClick={loadReports} disabled={loading}>
            <RefreshCw size={14} /> Refresh
          </button>
          <a href={`/saas/export/revenue/csv?${queryString}`} className="btn-secondary">
            <Download size={14} /> CSV
          </a>
          <a href={`/saas/export/revenue/excel?${queryString}`} className="btn-secondary">
            <FileSpreadsheet size={14} /> Excel
          </a>
          <a href={`/saas/export/revenue/pdf?${queryString}`} className="btn-primary">
            <FileText size={14} /> PDF Report
          </a>
        </div>
      </div>

      {/* Filters Toolbar */}
      <section className="card panel" style={{ marginBottom: 16 }}>
        <div className="filter-bar">
          <div className="filter-field">
            <label>Time Granularity</label>
            <select className="form-control" value={granularity} onChange={(e) => setGranularity(e.target.value)}>
              <option value="daily">Daily</option>
              <option value="weekly">Weekly</option>
              <option value="monthly">Monthly</option>
              <option value="quarterly">Quarterly</option>
              <option value="yearly">Yearly (Financial Year)</option>
            </select>
          </div>
          <div className="filter-field">
            <label>Date From</label>
            <input type="date" className="form-control" value={dateFrom} onChange={(e) => setDateFrom(e.target.value)} />
          </div>
          <div className="filter-field">
            <label>Date To</label>
            <input type="date" className="form-control" value={dateTo} onChange={(e) => setDateTo(e.target.value)} />
          </div>
          <div className="filter-field">
            <label>Subscription Plan</label>
            <select className="form-control" value={planId} onChange={(e) => setPlanId(e.target.value)}>
              <option value="">All Plans</option>
              {plans.map((p) => <option key={p.id} value={p.id}>{p.name}</option>)}
            </select>
          </div>
          <div className="filter-field">
            <label>Organization</label>
            <select className="form-control" value={companyId} onChange={(e) => setCompanyId(e.target.value)}>
              <option value="">All Organizations</option>
              {companies.map((c) => <option key={c.id} value={c.id}>{c.name}</option>)}
            </select>
          </div>
          <div className="filter-field" style={{ flex: '0 0 auto' }}>
            <button
              type="button"
              className="btn-secondary"
              onClick={() => { setGranularity('monthly'); setDateFrom(''); setDateTo(''); setPlanId(''); setCompanyId(''); }}
            >
              Reset
            </button>
          </div>
        </div>
      </section>

      {/* Revenue KPI Overview */}
      <div className="stats-grid" style={{ marginBottom: 16 }}>
        <div className="stat-card">
          <span className="stat-label">Gross Collected Revenue</span>
          <span className="stat-value" style={{ color: '#2563eb' }}>{formatINR(ov.gross_revenue_inr || 0)}</span>
          <span className="stat-note">{ov.collected_txn_count || 0} verified payment(s)</span>
        </div>
        <div className="stat-card">
          <span className="stat-label">Net Revenue (Post Refunds)</span>
          <span className="stat-value" style={{ color: '#16a34a' }}>{formatINR(ov.net_revenue_inr || 0)}</span>
          <span className="stat-note">Refunded: {formatINR(ov.refunded_inr || 0)}</span>
        </div>
        <div className="stat-card">
          <span className="stat-label">Monthly Revenue ({ov.current_month || '-'})</span>
          <span className="stat-value">{formatINR(ov.monthly_revenue_inr || 0)}</span>
          <GrowthPill value={ov.mom_growth_pct} label="MoM" />
        </div>
        <div className="stat-card">
          <span className="stat-label">Yearly Revenue ({ov.current_fy || 'FY'})</span>
          <span className="stat-value">{formatINR(ov.yearly_revenue_inr || 0)}</span>
          <GrowthPill value={ov.yoy_growth_pct} label="YoY" />
        </div>
        <div className="stat-card">
          <span className="stat-label">Outstanding Unpaid Dues</span>
          <span className="stat-value" style={{ color: '#d97706' }}>{formatINR(ov.outstanding_inr || 0)}</span>
          <span className="stat-note">Overdue: {formatINR(ov.overdue_inr || 0)}</span>
        </div>
        <div className="stat-card">
          <span className="stat-label">GST Collected</span>
          <span className="stat-value">{formatINR(ov.gst_collected_inr || 0)}</span>
          <span className="stat-note">Taxable {formatINR(ov.taxable_amount_inr || 0)} · Failed {formatINR(ov.failed_inr || 0)}</span>
        </div>
      </div>

      {/* Tabs */}
      <div className="saas-tabs" style={{ marginBottom: 16 }}>
        {TABS.map((t) => (
          <button key={t.id} type="button" className={`saas-tab ${tab === t.id ? 'active' : ''}`} onClick={() => setTab(t.id)}>
            {t.label}
          </button>
        ))}
      </div>

      {/* TAB 1: OVERVIEW & TRENDS */}
      {tab === 'overview' && (
        <>
          <div className="saas-grid-2" style={{ marginBottom: 16 }}>
            <section className="card panel">
              <h2 className="panel-title" style={{ marginBottom: 12 }}>
                {granularity.charAt(0).toUpperCase() + granularity.slice(1)} Gross, Net &amp; GST Trend (INR)
              </h2>
              <ChartBox type="bar" data={trendChartData} height={260} />
            </section>
            <section className="card panel">
              <h2 className="panel-title" style={{ marginBottom: 12 }}>Plan-Wise Revenue Comparison (INR)</h2>
              <ChartBox type="bar" data={planChartData} height={260} />
            </section>
          </div>

          <div className="saas-grid-2" style={{ marginBottom: 16 }}>
            <section className="card saas-table-card">
              <h2 className="panel-title" style={{ marginBottom: 12 }}>
                <Award size={15} style={{ marginRight: 6, verticalAlign: '-2px' }} />Top Revenue Organizations
              </h2>
              <div className="table-responsive">
                <table className="data-table">
                  <thead><tr><th>#</th><th>Organization</th><th>Plan</th><th>Net Revenue (INR)</th><th>Outstanding</th></tr></thead>
                  <tbody>
                    {topOrgs.length === 0 && <tr><td colSpan={5} className="empty-cell">No verified revenue collected in the selected period.</td></tr>}
                    {topOrgs.map((o, idx) => (
                      <tr key={o.company_id}>
                        <td><strong>#{idx + 1}</strong></td>
                        <td><Link to={`/saas/subscriptions/${o.company_id}`} style={{ fontWeight: 600 }}>{o.company_name}</Link></td>
                        <td>{o.plan_name}</td>
                        <td style={{ color: '#16a34a', fontWeight: 700 }}>{formatINR(o.net_revenue_inr)}</td>
                        <td>{formatINR(o.outstanding_inr)}</td>
                      </tr>
                    ))}
                  </tbody>
                </table>
              </div>
            </section>

            <section className="card saas-table-card">
              <h2 className="panel-title" style={{ marginBottom: 12 }}>Monthly &amp; Financial Year Comparison</h2>
              <div className="table-responsive">
                <table className="data-table">
                  <thead><tr><th>Financial Year / Month</th><th>Verified Collected Revenue (INR)</th></tr></thead>
                  <tbody>
                    {(trends.yearly_rows || []).map((fy) => (
                      <tr key={fy.financial_year}>
                        <td><strong>{fy.financial_year} (Full Year)</strong></td>
                        <td style={{ fontWeight: 700, color: '#2563eb' }}>{formatINR(fy.revenue_inr)}</td>
                      </tr>
                    ))}
                    {(trends.monthly_rows || []).map((m) => (
                      <tr key={m.month}>
                        <td>{m.month}</td>
                        <td>{formatINR(m.revenue_inr)}</td>
                      </tr>
                    ))}
                    {!(trends.yearly_rows?.length || trends.monthly_rows?.length) && (
                      <tr><td colSpan={2} className="empty-cell">No monthly or yearly revenue recorded yet.</td></tr>
                    )}
                  </tbody>
                </table>
              </div>
            </section>
          </div>
        </>
      )}

      {/* TAB 2: ORGANIZATIONS & PLANS */}
      {tab === 'orgs_plans' && (
        <div style={{ display: 'grid', gap: 16 }}>
          <section className="card saas-table-card">
            <div className="panel-head" style={{ paddingBottom: 12, borderBottom: '1px solid var(--saas-border)' }}>
              <h2 className="panel-title">Plan-Wise Revenue Breakdown</h2>
            </div>
            <div className="table-responsive">
              <table className="data-table">
                <thead>
                  <tr><th>Plan</th><th>Active Subs</th><th>Est. MRR</th><th>Gross INR</th><th>GST INR</th><th>Refunded INR</th><th>Net INR</th></tr>
                </thead>
                <tbody>
                  {planRows.map((p) => (
                    <tr key={p.plan_id}>
                      <td><strong>{p.plan_name}</strong></td>
                      <td>{p.active_subscriptions} / {p.total_subscriptions}</td>
                      <td>{formatINR(p.estimated_mrr_inr)}</td>
                      <td>{formatINR(p.gross_revenue_inr)}</td>
                      <td>{formatINR(p.gst_inr)}</td>
                      <td>{formatINR(p.refunded_inr)}</td>
                      <td style={{ color: '#16a34a', fontWeight: 700 }}>{formatINR(p.net_revenue_inr)}</td>
                    </tr>
                  ))}
                </tbody>
              </table>
            </div>
          </section>

          <section className="card saas-table-card">
            <div className="panel-head" style={{ paddingBottom: 12, borderBottom: '1px solid var(--saas-border)', display: 'flex', justifyContent: 'space-between', flexWrap: 'wrap', gap: 12 }}>
              <div>
                <h2 className="panel-title">Organization-Wise Revenue Table</h2>
                <p className="muted-cell">Search, sort, and inspect collected INR revenue and outstanding balances per organization.</p>
              </div>
              <div className="input-icon-wrap" style={{ minWidth: 230 }}>
                <Search size={14} />
                <input className="form-control" placeholder="Search organization or plan..." value={orgSearch} onChange={(e) => setOrgSearch(e.target.value)} />
              </div>
            </div>
            <div className="table-responsive">
              <table className="data-table">
                <thead>
                  <tr>
                    <th onClick={() => toggleSort('company_name')} style={{ cursor: 'pointer' }}>Organization <ArrowUpDown size={11} /></th>
                    <th>Plan</th>
                    <th onClick={() => toggleSort('txn_count')} style={{ cursor: 'pointer' }}>Txns <ArrowUpDown size={11} /></th>
                    <th onClick={() => toggleSort('gross_revenue_inr')} style={{ cursor: 'pointer' }}>Gross INR <ArrowUpDown size={11} /></th>
                    <th>GST INR</th>
                    <th>Refunded</th>
                    <th onClick={() => toggleSort('net_revenue_inr')} style={{ cursor: 'pointer' }}>Net INR <ArrowUpDown size={11} /></th>
                    <th onClick={() => toggleSort('outstanding_inr')} style={{ cursor: 'pointer' }}>Outstanding <ArrowUpDown size={11} /></th>
                  </tr>
                </thead>
                <tbody>
                  {pagedOrgs.length === 0 && <tr><td colSpan={8} className="empty-cell">No matching organizations.</td></tr>}
                  {pagedOrgs.map((o) => (
                    <tr key={o.company_id}>
                      <td><Link to={`/saas/subscriptions/${o.company_id}`} style={{ fontWeight: 600 }}>{o.company_name}</Link></td>
                      <td>{o.plan_name}</td>
                      <td>{o.txn_count}</td>
                      <td>{formatINR(o.gross_revenue_inr)}</td>
                      <td>{formatINR(o.gst_inr)}</td>
                      <td>{formatINR(o.refunded_inr)}</td>
                      <td style={{ color: '#16a34a', fontWeight: 700 }}>{formatINR(o.net_revenue_inr)}</td>
                      <td style={{ color: o.outstanding_inr > 0 ? '#d97706' : 'inherit' }}>{formatINR(o.outstanding_inr)}</td>
                    </tr>
                  ))}
                </tbody>
              </table>
            </div>
            {filteredSortedOrgs.length > pageSize && (
              <div className="pagination-bar">
                <span className="muted-cell">Showing {(page - 1) * pageSize + 1}–{Math.min(page * pageSize, filteredSortedOrgs.length)} of {filteredSortedOrgs.length}</span>
                <div className="action-inline">
                  <button type="button" className="btn-secondary btn-sm" disabled={page <= 1} onClick={() => setPage((p) => p - 1)}>Previous</button>
                  <span style={{ fontSize: 12 }}>Page {page} of {totalPages}</span>
                  <button type="button" className="btn-secondary btn-sm" disabled={page >= totalPages} onClick={() => setPage((p) => p + 1)}>Next</button>
                </div>
              </div>
            )}
          </section>
        </div>
      )}

      {/* TAB 3: SUBSCRIPTIONS, PAYMENTS & OUTSTANDING */}
      {tab === 'payments_dues' && (
        <div style={{ display: 'grid', gap: 16 }}>
          <div className="saas-grid-2">
            <section className="card saas-table-card">
              <h2 className="panel-title" style={{ marginBottom: 12 }}>Subscription Revenue Movements</h2>
              <div className="table-responsive">
                <table className="data-table">
                  <thead><tr><th>Movement Type</th><th>Events</th><th>Associated Value (INR)</th></tr></thead>
                  <tbody>
                    {movements.map((m) => (
                      <tr key={m.event_type}>
                        <td><strong>{m.label}</strong></td>
                        <td>{m.count}</td>
                        <td>{formatINR(m.amount_inr)}</td>
                      </tr>
                    ))}
                  </tbody>
                </table>
              </div>
            </section>

            <section className="card saas-table-card">
              <h2 className="panel-title" style={{ marginBottom: 12 }}>Payment Transaction Breakdown</h2>
              <div className="table-responsive">
                <table className="data-table">
                  <thead><tr><th>Status</th><th>Count</th><th>Total Amount (INR)</th></tr></thead>
                  <tbody>
                    {Object.entries(paySummary).map(([st, info]) => (
                      <tr key={st}>
                        <td style={{ textTransform: 'capitalize', fontWeight: 600 }}>{st}</td>
                        <td>{info.count}</td>
                        <td>{formatINR(info.amount_inr)}</td>
                      </tr>
                    ))}
                  </tbody>
                </table>
              </div>
            </section>
          </div>

          <section className="card saas-table-card">
            <h2 className="panel-title" style={{ marginBottom: 12 }}>Outstanding Unpaid &amp; Overdue Invoices (Excluded from Collected Revenue)</h2>
            <div className="table-responsive">
              <table className="data-table">
                <thead><tr><th>Invoice #</th><th>Organization</th><th>Plan</th><th>Status</th><th>Due On</th><th>Days Overdue</th><th>Balance Due (INR)</th></tr></thead>
                <tbody>
                  {outstandingList.length === 0 && <tr><td colSpan={7} className="empty-cell">Zero outstanding unpaid or overdue invoices.</td></tr>}
                  {outstandingList.map((inv) => (
                    <tr key={inv.id}>
                      <td><Link to={`/saas/invoices/${inv.id}`}><code>{inv.invoice_number}</code></Link></td>
                      <td><strong>{inv.company_name}</strong></td>
                      <td>{inv.plan_name}</td>
                      <td><span className={`badge-pill ${inv.status === 'overdue' ? 'status-overdue' : 'status-pending'}`}>{inv.status.replace('_', ' ')}</span></td>
                      <td>{inv.due_on || '-'}</td>
                      <td style={{ color: inv.days_overdue > 0 ? '#dc2626' : 'inherit' }}>{inv.days_overdue > 0 ? `${inv.days_overdue}d` : '-'}</td>
                      <td style={{ fontWeight: 700, color: '#d97706' }}>{formatINR(inv.balance_due_inr)}</td>
                    </tr>
                  ))}
                </tbody>
              </table>
            </div>
          </section>
        </div>
      )}

      {/* TAB 4: TAX (GST) & REFUNDS */}
      {tab === 'tax_refunds' && (
        <div style={{ display: 'grid', gap: 16 }}>
          <div className="stats-grid">
            <div className="stat-card"><span className="stat-label">Taxable Revenue</span><span className="stat-value">{formatINR(ov.taxable_amount_inr || 0)}</span></div>
            <div className="stat-card"><span className="stat-label">CGST Collected</span><span className="stat-value">{formatINR(ov.cgst_inr || 0)}</span></div>
            <div className="stat-card"><span className="stat-label">SGST Collected</span><span className="stat-value">{formatINR(ov.sgst_inr || 0)}</span></div>
            <div className="stat-card"><span className="stat-label">IGST Collected</span><span className="stat-value">{formatINR(ov.igst_inr || 0)}</span></div>
            <div className="stat-card"><span className="stat-label">Discounts Applied</span><span className="stat-value">{formatINR(ov.discounts_given_inr || 0)}</span></div>
          </div>

          <section className="card saas-table-card">
            <h2 className="panel-title" style={{ marginBottom: 12 }}>Period Tax &amp; Revenue Ledger</h2>
            <div className="table-responsive">
              <table className="data-table">
                <thead><tr><th>Period</th><th>Txns</th><th>Taxable INR</th><th>GST INR</th><th>Gross INR</th><th>Refunded INR</th><th>Net INR</th></tr></thead>
                <tbody>
                  {(trends.rows || []).length === 0 && <tr><td colSpan={7} className="empty-cell">No period rows for the selected filters.</td></tr>}
                  {(trends.rows || []).map((r) => (
                    <tr key={r.period}>
                      <td><strong>{r.period}</strong></td>
                      <td>{r.txn_count}</td>
                      <td>{formatINR(r.taxable_inr)}</td>
                      <td>{formatINR(r.gst_collected_inr)}</td>
                      <td>{formatINR(r.gross_revenue_inr)}</td>
                      <td>{formatINR(r.refunded_inr)}</td>
                      <td style={{ color: '#16a34a', fontWeight: 700 }}>{formatINR(r.net_revenue_inr)}</td>
                    </tr>
                  ))}
                </tbody>
              </table>
            </div>
          </section>

          <section className="card saas-table-card">
            <h2 className="panel-title" style={{ marginBottom: 12 }}>Refunds Report</h2>
            <div className="table-responsive">
              <table className="data-table">
                <thead><tr><th>Refund Ref</th><th>Transaction</th><th>Organization</th><th>Amount (INR)</th><th>Reason</th><th>Status</th><th>Date</th></tr></thead>
                <tbody>
                  {refunds.length === 0 && <tr><td colSpan={7} className="empty-cell">No refund records found in this range.</td></tr>}
                  {refunds.map((rf) => (
                    <tr key={rf.id}>
                      <td><code>{rf.refund_ref}</code></td>
                      <td><Link to={`/saas/billing/transactions/${rf.transaction_id}`}><code>{rf.transaction_ref}</code></Link></td>
                      <td>{rf.company_name}</td>
                      <td><strong>{formatINR(rf.amount_inr)}</strong></td>
                      <td>{rf.reason}</td>
                      <td><span className={`badge-pill ${REFUND_BADGE[rf.status] || 'status-pending'}`}>{rf.status}</span></td>
                      <td>{formatDateTime(rf.reviewed_at || rf.created_at)}</td>
                    </tr>
                  ))}
                </tbody>
              </table>
            </div>
          </section>
        </div>
      )}
    </SaasLayout>
  );
}

import React, { useCallback, useEffect, useMemo, useState } from 'react';
import { Link } from 'react-router-dom';
import {
  AlertTriangle,
  Banknote,
  Bell,
  Building2,
  CheckCircle2,
  CreditCard,
  Download,
  ExternalLink,
  Landmark,
  Plus,
  RefreshCw,
  RotateCcw,
  Search,
  Settings2,
  ShieldCheck,
  Smartphone,
  Trash2,
} from 'lucide-react';
import { apiDelete, apiGet, apiPost } from '../../api/client';
import { useAuth } from '../../context/AuthContext';
import SaasLayout from '../../components/SaasLayout';
import ConfirmModal from '../../components/ConfirmModal';
import ChartBox from '../../components/ChartBox';
import { formatDateTime, formatINR } from '../../utils/format';

const TXN_BADGE = {
  successful: 'status-resolved',
  pending: 'status-pending',
  failed: 'status-overdue',
  refunded: 'status-closed',
  overdue: 'status-overdue',
};

const REFUND_BADGE = {
  pending: 'status-pending',
  approved: 'status-progress',
  processed: 'status-resolved',
  rejected: 'status-overdue',
};

const TABS = [
  { id: 'transactions', label: 'Transactions' },
  { id: 'invoices', label: 'Invoices & Recurring' },
  { id: 'refunds', label: 'Refunds & Failed Queue' },
  { id: 'reconciliation', label: 'Reconciliation' },
  { id: 'settings', label: 'Tax, GST & Methods' },
  { id: 'reports', label: 'Payment Reports' },
];

function methodIcon(method) {
  if (method === 'upi') return <Smartphone size={13} />;
  if (method === 'card') return <CreditCard size={13} />;
  if (method === 'net_banking') return <Building2 size={13} />;
  return <Landmark size={13} />;
}

export default function SaasBillingPage() {
  const { addToast } = useAuth();
  const [data, setData] = useState(null);
  const [loading, setLoading] = useState(true);
  const [busy, setBusy] = useState(false);
  const [tab, setTab] = useState('transactions');
  const [reportPeriod, setReportPeriod] = useState('monthly');

  // Transaction filters & pagination
  const [search, setSearch] = useState('');
  const [orgFilter, setOrgFilter] = useState('');
  const [methodFilter, setMethodFilter] = useState('');
  const [statusFilter, setStatusFilter] = useState('');
  const [dateFrom, setDateFrom] = useState('');
  const [dateTo, setDateTo] = useState('');
  const [page, setPage] = useState(1);
  const pageSize = 10;

  // Forms & modals
  const [invoiceForm, setInvoiceForm] = useState({
    company_id: '',
    amount: '',
    status: 'pending',
    description: '',
    due_on: '',
    apply_gst: true,
    tax_inclusive: false,
    payment_method: 'bank_transfer',
  });
  const [taxForm, setTaxForm] = useState(null);
  const [methodsForm, setMethodsForm] = useState(null);
  const [txnModal, setTxnModal] = useState(null);
  const [verifyModal, setVerifyModal] = useState(null);
  const [refundModal, setRefundModal] = useState(null);
  const [reviewModal, setReviewModal] = useState(null);
  const [reconcileResult, setReconcileResult] = useState(null);
  const [confirmState, setConfirmState] = useState(null);

  const loadBilling = useCallback(() => {
    setLoading(true);
    apiGet(`/api/saas/billing?period=${encodeURIComponent(reportPeriod)}`)
      .then((res) => {
        setData(res);
        setTaxForm(res.tax_config || null);
        setMethodsForm(res.payment_methods || null);
        if (res.companies?.length) {
          setInvoiceForm((p) => (p.company_id ? p : { ...p, company_id: String(res.companies[0].id) }));
        }
      })
      .catch((e) => addToast(e.message, 'error'))
      .finally(() => setLoading(false));
  }, [addToast, reportPeriod]);

  useEffect(() => {
    loadBilling();
  }, [loadBilling]);

  const overview = data?.overview || {};
  const records = data?.records || [];
  const transactions = data?.transactions || [];
  const refunds = data?.refunds || [];
  const companies = data?.companies || [];
  const taxConfig = data?.tax_config || {};
  const methodsConfig = data?.payment_methods || {};
  const gatewayStatus = data?.gateway_status || {};
  const recurringQueue = data?.recurring_queue || [];
  const reportData = data?.reports || {};

  const filteredTxns = useMemo(() => {
    const q = search.trim().toLowerCase();
    return transactions.filter((t) => {
      if (q) {
        const hay = `${t.transaction_ref || ''} ${t.company_name || ''} ${t.plan_name || ''} ${t.gateway_payment_id || ''} ${t.payment_method_hint || ''}`.toLowerCase();
        if (!hay.includes(q)) return false;
      }
      if (orgFilter && String(t.company_id) !== String(orgFilter)) return false;
      if (methodFilter && (t.payment_method || '') !== methodFilter) return false;
      if (statusFilter && (t.status || '') !== statusFilter) return false;
      const dtStr = String(t.created_at || '').slice(0, 10);
      if (dateFrom && (!dtStr || dtStr < dateFrom)) return false;
      if (dateTo && (!dtStr || dtStr > dateTo)) return false;
      return true;
    });
  }, [transactions, search, orgFilter, methodFilter, statusFilter, dateFrom, dateTo]);

  useEffect(() => {
    setPage(1);
  }, [search, orgFilter, methodFilter, statusFilter, dateFrom, dateTo]);

  const totalPages = Math.max(1, Math.ceil(filteredTxns.length / pageSize));
  const pagedTxns = filteredTxns.slice((page - 1) * pageSize, page * pageSize);
  const failedTxns = useMemo(
    () => transactions.filter((t) => t.status === 'failed' || t.status === 'overdue'),
    [transactions]
  );

  const reportChartData = useMemo(() => ({
    labels: reportData.labels?.length ? reportData.labels : ['No Data'],
    datasets: [
      {
        label: 'Collected Revenue (INR)',
        data: reportData.collected_values?.length ? reportData.collected_values : [0],
        backgroundColor: '#16a34a',
        borderRadius: 6,
      },
      {
        label: 'Failed / Overdue (INR)',
        data: reportData.failed_values?.length ? reportData.failed_values : [0],
        backgroundColor: '#dc2626',
        borderRadius: 6,
      },
    ],
  }), [reportData]);

  const methodChartData = useMemo(() => {
    const mb = reportData.method_breakdown || [];
    return {
      labels: mb.map((m) => m.method.replace('_', ' ').toUpperCase()),
      datasets: [{
        label: 'Collected by Method (INR)',
        data: mb.map((m) => m.collected_inr || 0),
        backgroundColor: ['#2563eb', '#16a34a', '#d97706', '#64748b'],
        borderRadius: 6,
      }],
    };
  }, [reportData]);

  const runPost = async (url, payload, onDone) => {
    setBusy(true);
    try {
      const res = await apiPost(url, payload);
      addToast(res.message || 'Operation completed.', 'success');
      if (onDone) onDone(res);
      loadBilling();
    } catch (err) {
      addToast(err.message, 'error');
    } finally {
      setBusy(false);
    }
  };

  const handleCreateInvoice = async (e) => {
    e.preventDefault();
    await runPost('/api/saas/billing', invoiceForm, () => {
      setInvoiceForm((p) => ({ ...p, amount: '', description: '', due_on: '' }));
    });
  };

  const openRecordTxnModal = () => {
    const firstCid = companies[0]?.id ? String(companies[0].id) : '';
    setTxnModal({
      company_id: firstCid,
      billing_record_id: '',
      amount_inr: '',
      payment_method: 'bank_transfer',
      settlement_type: 'offline_settlement',
      status: 'successful',
      payment_method_hint: '',
      gateway_order_id: '',
      gateway_payment_id: '',
      failure_reason: '',
      apply_gst: false,
      is_recurring: false,
      notes: '',
      idempotency_key: `IDEMP-${Date.now()}`,
    });
  };

  return (
    <SaasLayout breadcrumb="Billing & Payments">
      <div className="page-header">
        <div>
          <p className="eyebrow">Revenue &amp; Billing</p>
          <h1 className="page-title">Billing &amp; Payments (INR)</h1>
          <p className="page-subtitle">
            Manage INR invoices, GST calculations, bank &amp; gateway verifications, refunds, reconciliation, and payment analytics.
          </p>
        </div>
        <div className="page-actions">
          <button type="button" className="btn-secondary" onClick={loadBilling} disabled={loading}>
            <RefreshCw size={14} /> Refresh
          </button>
          <button type="button" className="btn-primary" onClick={openRecordTxnModal} disabled={companies.length === 0}>
            <Plus size={14} /> Record Transaction
          </button>
        </div>
      </div>

      {/* Overview Summary Cards */}
      <div className="stats-grid" style={{ marginBottom: 16 }}>
        <div className="stat-card" onClick={() => { setTab('transactions'); setStatusFilter('successful'); }} style={{ cursor: 'pointer' }}>
          <span className="stat-label">Collected Payments</span>
          <span className="stat-value" style={{ color: '#16a34a' }}>{formatINR(overview.collected_payments_inr || 0)}</span>
          <span className="stat-note">Net Revenue {formatINR(overview.net_revenue_inr || 0)}</span>
        </div>
        <div className="stat-card" onClick={() => { setTab('transactions'); setStatusFilter('pending'); }} style={{ cursor: 'pointer' }}>
          <span className="stat-label">Pending Payments</span>
          <span className="stat-value" style={{ color: '#d97706' }}>{formatINR(overview.pending_payments_inr || 0)}</span>
          <span className="stat-note">Outstanding {formatINR(overview.outstanding_amount_inr || 0)}</span>
        </div>
        <div className="stat-card" onClick={() => { setTab('refunds'); }} style={{ cursor: 'pointer' }}>
          <span className="stat-label">Failed &amp; Overdue</span>
          <span className="stat-value" style={{ color: '#dc2626' }}>
            {formatINR((overview.failed_payments_inr || 0) + (overview.overdue_payments_inr || 0))}
          </span>
          <span className="stat-note">{failedTxns.length} transaction(s) need follow-up</span>
        </div>
        <div className="stat-card" onClick={() => { setTab('refunds'); }} style={{ cursor: 'pointer' }}>
          <span className="stat-label">Refunded Amount</span>
          <span className="stat-value">{formatINR(overview.refunded_amount_inr || 0)}</span>
          <span className="stat-note">{overview.pending_refund_count || 0} pending refund(s)</span>
        </div>
        <div className="stat-card" onClick={() => { setTab('settings'); }} style={{ cursor: 'pointer' }}>
          <span className="stat-label">GST Collected ({taxConfig.gst_rate ?? 18}%)</span>
          <span className="stat-value" style={{ color: '#2563eb' }}>{formatINR(overview.gst_collected_inr || 0)}</span>
          <span className="stat-note">{overview.invoice_count || 0} invoices · {overview.transaction_count || 0} txns</span>
        </div>
      </div>

      {/* Security / Gateway Status Notice */}
      <div className={`sub-alert-strip ${gatewayStatus.configured ? 'info' : ''}`} style={{ marginBottom: 14 }}>
        <div style={{ display: 'flex', alignItems: 'center', gap: 10 }}>
          {gatewayStatus.configured ? <ShieldCheck size={16} color="#16a34a" /> : <AlertTriangle size={16} color="#d97706" />}
          <span>
            <strong>Gateway Verification:</strong> {gatewayStatus.message}
          </span>
        </div>
        <button type="button" className="btn-secondary btn-sm" onClick={() => setTab('settings')}>
          <Settings2 size={13} /> Tax &amp; Gateway Settings
        </button>
      </div>

      {/* Tabs */}
      <div className="saas-tabs" style={{ marginBottom: 16 }}>
        {TABS.map((t) => (
          <button
            key={t.id}
            type="button"
            className={`saas-tab ${tab === t.id ? 'active' : ''}`}
            onClick={() => setTab(t.id)}
          >
            {t.label}
          </button>
        ))}
      </div>

      {/* TAB 1: PAYMENT TRANSACTIONS */}
      {tab === 'transactions' && (
        <>
          <section className="card panel" style={{ marginBottom: 14 }}>
            <div className="filter-bar">
              <div className="filter-field" style={{ flex: '2 1 210px' }}>
                <label>Search Transaction / Reference</label>
                <div className="input-icon-wrap">
                  <Search size={14} />
                  <input
                    className="form-control"
                    placeholder="TXN-..., UTR, Razorpay ID, organization..."
                    value={search}
                    onChange={(e) => setSearch(e.target.value)}
                  />
                </div>
              </div>
              <div className="filter-field">
                <label>Organization</label>
                <select className="form-control" value={orgFilter} onChange={(e) => setOrgFilter(e.target.value)}>
                  <option value="">All Organizations</option>
                  {companies.map((c) => <option key={c.id} value={c.id}>{c.name}</option>)}
                </select>
              </div>
              <div className="filter-field">
                <label>Method</label>
                <select className="form-control" value={methodFilter} onChange={(e) => setMethodFilter(e.target.value)}>
                  <option value="">All Methods</option>
                  {Object.values(methodsConfig).map((m) => (
                    <option key={m.key} value={m.key}>{m.key.replace('_', ' ').toUpperCase()}</option>
                  ))}
                </select>
              </div>
              <div className="filter-field">
                <label>Status</label>
                <select className="form-control" value={statusFilter} onChange={(e) => setStatusFilter(e.target.value)}>
                  <option value="">All Statuses</option>
                  <option value="successful">Successful</option>
                  <option value="pending">Pending</option>
                  <option value="failed">Failed</option>
                  <option value="refunded">Refunded</option>
                  <option value="overdue">Overdue</option>
                </select>
              </div>
              <div className="filter-field">
                <label>From</label>
                <input type="date" className="form-control" value={dateFrom} onChange={(e) => setDateFrom(e.target.value)} />
              </div>
              <div className="filter-field">
                <label>To</label>
                <input type="date" className="form-control" value={dateTo} onChange={(e) => setDateTo(e.target.value)} />
              </div>
              <div className="filter-field" style={{ flex: '0 0 auto' }}>
                <button
                  type="button"
                  className="btn-secondary"
                  onClick={() => { setSearch(''); setOrgFilter(''); setMethodFilter(''); setStatusFilter(''); setDateFrom(''); setDateTo(''); }}
                >
                  Reset
                </button>
              </div>
            </div>
          </section>

          <section className="card saas-table-card">
            <div className="table-responsive">
              <table className="data-table">
                <thead>
                  <tr>
                    <th>Transaction ID</th>
                    <th>Organization &amp; Plan</th>
                    <th>Method &amp; Reference</th>
                    <th>Amount (INR)</th>
                    <th>Status &amp; Verification</th>
                    <th>Payment Date</th>
                    <th>Actions</th>
                  </tr>
                </thead>
                <tbody>
                  {loading && <tr><td colSpan={7} className="empty-cell">Loading payment transactions...</td></tr>}
                  {!loading && pagedTxns.length === 0 && (
                    <tr><td colSpan={7} className="empty-cell">No payment transactions match the selected filters.</td></tr>
                  )}
                  {!loading && pagedTxns.map((t) => (
                    <tr key={t.id}>
                      <td>
                        <Link to={`/saas/billing/transactions/${t.id}`} style={{ fontWeight: 600 }}>
                          <code>{t.transaction_ref}</code>
                        </Link>
                        {t.billing_record_id && (
                          <div className="muted-cell">
                            Invoice <Link to={`/saas/invoices/${t.billing_record_id}`}>INV-{t.billing_record_id}</Link>
                          </div>
                        )}
                      </td>
                      <td>
                        <strong>{t.company_name}</strong>
                        <div className="muted-cell">{t.plan_name || 'Platform Charge'}{t.is_recurring ? ' · Recurring' : ''}</div>
                      </td>
                      <td>
                        <span style={{ display: 'inline-flex', alignItems: 'center', gap: 5, fontWeight: 600 }}>
                          {methodIcon(t.payment_method)} {(t.payment_method || '').replace('_', ' ').toUpperCase()}
                        </span>
                        <div className="muted-cell">{t.payment_method_hint || t.gateway_payment_id || 'Pending ref'}</div>
                      </td>
                      <td>
                        <strong>{formatINR(t.amount_inr)}</strong>
                        {Number(t.gst_amount_inr) > 0 && (
                          <div className="muted-cell">Incl. GST {formatINR(t.gst_amount_inr)}</div>
                        )}
                      </td>
                      <td>
                        <span className={`badge-pill ${TXN_BADGE[t.status] || 'status-pending'}`}>{t.status}</span>
                        <div className="muted-cell">
                          {t.gateway_signature_verified
                            ? 'Gateway Signature Verified'
                            : (t.verification_source || 'unverified').replace(/_/g, ' ')}
                        </div>
                      </td>
                      <td>{formatDateTime(t.paid_at || t.created_at)}</td>
                      <td>
                        <div className="action-inline">
                          <Link to={`/saas/billing/transactions/${t.id}`} className="btn-secondary btn-sm">
                            Details <ExternalLink size={12} />
                          </Link>
                          {t.status === 'pending' && t.gateway_provider === 'razorpay' && (
                            <button
                              type="button"
                              className="btn-primary btn-sm"
                              onClick={() => setVerifyModal({
                                transaction_id: t.id,
                                transaction_ref: t.transaction_ref,
                                billing_record_id: t.billing_record_id || '',
                                razorpay_order_id: t.gateway_order_id || '',
                                razorpay_payment_id: t.gateway_payment_id || '',
                                razorpay_signature: '',
                              })}
                            >
                              Verify Gateway
                            </button>
                          )}
                          {(t.status === 'failed' || t.status === 'overdue') && (
                            <button
                              type="button"
                              className="btn-secondary btn-sm"
                              onClick={() => runPost(`/api/saas/billing/transactions/${t.id}/retry`, { action: 'queue_retry' })}
                            >
                              <RotateCcw size={12} /> Retry
                            </button>
                          )}
                          {t.status === 'successful' && (
                            <button
                              type="button"
                              className="btn-secondary btn-sm"
                              onClick={() => setRefundModal({
                                transaction_id: t.id,
                                transaction_ref: t.transaction_ref,
                                max_inr: Number(t.amount_inr || 0),
                                amount_inr: String(t.amount_inr || ''),
                                reason: '',
                              })}
                            >
                              Refund
                            </button>
                          )}
                        </div>
                      </td>
                    </tr>
                  ))}
                </tbody>
              </table>
            </div>
            {filteredTxns.length > pageSize && (
              <div className="pagination-bar">
                <span className="muted-cell">
                  Showing {(page - 1) * pageSize + 1}–{Math.min(page * pageSize, filteredTxns.length)} of {filteredTxns.length}
                </span>
                <div className="action-inline">
                  <button type="button" className="btn-secondary btn-sm" disabled={page <= 1} onClick={() => setPage((p) => p - 1)}>Previous</button>
                  <span style={{ fontSize: 12 }}>Page {page} of {totalPages}</span>
                  <button type="button" className="btn-secondary btn-sm" disabled={page >= totalPages} onClick={() => setPage((p) => p + 1)}>Next</button>
                </div>
              </div>
            )}
          </section>
        </>
      )}

      {/* TAB 2: INVOICES & RECURRING BILLING */}
      {tab === 'invoices' && (
        <>
          <section className="card panel billing-form-card">
            <h2 className="panel-title" style={{ marginBottom: 12 }}>Create INR Invoice (with Automatic GST)</h2>
            <form onSubmit={handleCreateInvoice} className="billing-form">
              <div className="form-group">
                <label className="form-label">Organization</label>
                <select className="form-control" value={invoiceForm.company_id} onChange={(e) => setInvoiceForm((p) => ({ ...p, company_id: e.target.value }))} required>
                  {companies.map((c) => <option key={c.id} value={c.id}>{c.name}</option>)}
                </select>
              </div>
              <div className="form-group">
                <label className="form-label">Base Amount (INR) *</label>
                <input type="number" step="0.01" min="1" className="form-control" value={invoiceForm.amount} onChange={(e) => setInvoiceForm((p) => ({ ...p, amount: e.target.value }))} required />
              </div>
              <div className="form-group">
                <label className="form-label">Status</label>
                <select className="form-control" value={invoiceForm.status} onChange={(e) => setInvoiceForm((p) => ({ ...p, status: e.target.value }))}>
                  <option value="pending">Pending</option>
                  <option value="paid">Paid</option>
                  <option value="overdue">Overdue</option>
                  <option value="failed">Failed</option>
                </select>
              </div>
              <div className="form-group">
                <label className="form-label">Description</label>
                <input className="form-control" value={invoiceForm.description} onChange={(e) => setInvoiceForm((p) => ({ ...p, description: e.target.value }))} placeholder="Subscription fee" />
              </div>
              <div className="form-group">
                <label className="form-label">Due Date</label>
                <input type="date" className="form-control" value={invoiceForm.due_on} onChange={(e) => setInvoiceForm((p) => ({ ...p, due_on: e.target.value }))} />
              </div>
              <div className="form-group" style={{ display: 'flex', flexDirection: 'column', gap: 6 }}>
                <label style={{ display: 'flex', alignItems: 'center', gap: 6, fontSize: 12 }}>
                  <input type="checkbox" checked={invoiceForm.apply_gst} onChange={(e) => setInvoiceForm((p) => ({ ...p, apply_gst: e.target.checked }))} />
                  Apply GST ({taxConfig.gst_rate ?? 18}%)
                </label>
                <button type="submit" className="btn-primary" disabled={busy}>Create GST Invoice</button>
              </div>
            </form>
          </section>

          <section className="card saas-table-card" style={{ marginBottom: 16 }}>
            <div className="panel-head" style={{ paddingBottom: 12, borderBottom: '1px solid var(--saas-border)' }}>
              <h2 className="panel-title">Recurring Billing Queue</h2>
              <p className="muted-cell">Generate recurring monthly/yearly INR renewal invoices with GST for active subscriptions.</p>
            </div>
            <div className="table-responsive">
              <table className="data-table">
                <thead>
                  <tr>
                    <th>Organization</th>
                    <th>Plan &amp; Cycle</th>
                    <th>Base INR</th>
                    <th>GST</th>
                    <th>Total INR</th>
                    <th>Renewal / Status</th>
                    <th>Action</th>
                  </tr>
                </thead>
                <tbody>
                  {recurringQueue.length === 0 && (
                    <tr><td colSpan={7} className="empty-cell">No recurring INR plans due or active.</td></tr>
                  )}
                  {recurringQueue.map((q) => (
                    <tr key={q.company_id}>
                      <td><strong>{q.company_name}</strong></td>
                      <td>{q.plan_name} <span className="muted-cell">({q.billing_cycle})</span></td>
                      <td>{formatINR(q.base_inr)}</td>
                      <td>{formatINR(q.gst_amount_inr)}</td>
                      <td><strong>{formatINR(q.total_with_gst_inr)}</strong></td>
                      <td>
                        {q.ends_on || 'Ongoing'}
                        {q.has_open_invoice && <div className="muted-cell" style={{ color: '#d97706' }}>Open invoice exists</div>}
                      </td>
                      <td>
                        <button
                          type="button"
                          className="btn-secondary btn-sm"
                          disabled={busy}
                          onClick={() => runPost(`/api/saas/billing/recurring/${q.company_id}`, {})}
                        >
                          Generate Renewal Invoice
                        </button>
                      </td>
                    </tr>
                  ))}
                </tbody>
              </table>
            </div>
          </section>

          <section className="card saas-table-card">
            <div className="panel-head" style={{ paddingBottom: 12, borderBottom: '1px solid var(--saas-border)' }}>
              <h2 className="panel-title">Billing Records &amp; Invoices</h2>
            </div>
            <div className="table-responsive">
              <table className="data-table">
                <thead><tr><th>Invoice</th><th>Organization</th><th>Subtotal / GST</th><th>Total (INR)</th><th>Status</th><th>Reconciled</th><th>Actions</th></tr></thead>
                <tbody>
                  {records.map((r) => (
                    <tr key={r.id}>
                      <td><Link to={`/saas/invoices/${r.id}`}><strong>INV-{r.id}</strong></Link><div className="muted-cell">{r.description}</div></td>
                      <td>{r.company_name}</td>
                      <td>
                        <div>{formatINR(r.subtotal_inr ?? r.amount)}</div>
                        <div className="muted-cell">GST ({r.gst_rate ?? 0}%): {formatINR(r.gst_amount_inr || 0)}</div>
                      </td>
                      <td><strong>{formatINR(r.amount)}</strong></td>
                      <td>
                        <select
                          className="form-control"
                          style={{ minWidth: 110 }}
                          value={r.status}
                          onChange={async (e) => {
                            await runPost(`/api/saas/billing/${r.id}/status`, { status: e.target.value });
                          }}
                        >
                          <option value="pending">Pending</option>
                          <option value="paid">Paid</option>
                          <option value="overdue">Overdue</option>
                          <option value="failed">Failed</option>
                          <option value="refunded">Refunded</option>
                          <option value="void">Void</option>
                        </select>
                      </td>
                      <td>
                        <span className={`badge-pill ${r.reconciled ? 'status-resolved' : 'status-pending'}`}>
                          {r.reconciled ? 'Reconciled' : 'Pending'}
                        </span>
                      </td>
                      <td>
                        <div className="action-inline">
                          <Link to={`/saas/invoices/${r.id}`} className="btn-secondary btn-sm">View</Link>
                          <a href={`/saas/invoices/${r.id}/download`} className="btn-secondary btn-sm"><Download size={12} /></a>
                          {r.status !== 'paid' && r.status !== 'refunded' && (
                            <button
                              type="button"
                              className="btn-danger-sm"
                              onClick={() => setConfirmState({
                                title: `Remove INV-${r.id}`,
                                message: `Delete unpaid invoice INV-${r.id}? Records linked to immutable transactions cannot be deleted.`,
                                confirmLabel: 'Delete',
                                danger: true,
                                onConfirm: async () => {
                                  setConfirmState(null);
                                  try {
                                    await apiDelete(`/api/saas/billing/${r.id}`);
                                    addToast('Billing record removed.', 'success');
                                    loadBilling();
                                  } catch (err) {
                                    addToast(err.message, 'error');
                                  }
                                },
                              })}
                            >
                              <Trash2 size={12} />
                            </button>
                          )}
                        </div>
                      </td>
                    </tr>
                  ))}
                </tbody>
              </table>
            </div>
          </section>
        </>
      )}

      {/* TAB 3: REFUNDS & FAILED PAYMENTS */}
      {tab === 'refunds' && (
        <div style={{ display: 'grid', gap: 16 }}>
          <section className="card saas-table-card">
            <div className="panel-head" style={{ paddingBottom: 12, borderBottom: '1px solid var(--saas-border)' }}>
              <div>
                <h2 className="panel-title">Refund Requests Management</h2>
                <p className="muted-cell">Approve, reject, or process eligible refund requests with duplicate-refund protection.</p>
              </div>
            </div>
            <div className="table-responsive">
              <table className="data-table">
                <thead><tr><th>Refund Ref</th><th>Transaction</th><th>Organization</th><th>Amount (INR)</th><th>Reason</th><th>Status</th><th>Actions</th></tr></thead>
                <tbody>
                  {refunds.length === 0 && <tr><td colSpan={7} className="empty-cell">No refund requests recorded.</td></tr>}
                  {refunds.map((rf) => (
                    <tr key={rf.id}>
                      <td><code>{rf.refund_ref}</code></td>
                      <td><Link to={`/saas/billing/transactions/${rf.transaction_id}`}><code>{rf.transaction_ref}</code></Link></td>
                      <td>{rf.company_name}</td>
                      <td><strong>{formatINR(rf.amount_inr)}</strong></td>
                      <td style={{ maxWidth: 260 }}>{rf.reason}{rf.review_note && <div className="muted-cell">{rf.review_note}</div>}</td>
                      <td><span className={`badge-pill ${REFUND_BADGE[rf.status] || 'status-pending'}`}>{rf.status}</span></td>
                      <td>
                        {rf.status === 'pending' || rf.status === 'approved' ? (
                          <div className="action-inline">
                            {rf.status === 'pending' && (
                              <button type="button" className="btn-secondary btn-sm" onClick={() => setReviewModal({ id: rf.id, refund_ref: rf.refund_ref, decision: 'approve', review_note: '', gateway_refund_id: '' })}>
                                Approve
                              </button>
                            )}
                            <button type="button" className="btn-primary btn-sm" onClick={() => setReviewModal({ id: rf.id, refund_ref: rf.refund_ref, decision: 'process', review_note: '', gateway_refund_id: '' })}>
                              Mark Processed
                            </button>
                            <button type="button" className="btn-danger-sm" onClick={() => setReviewModal({ id: rf.id, refund_ref: rf.refund_ref, decision: 'reject', review_note: '', gateway_refund_id: '' })}>
                              Reject
                            </button>
                          </div>
                        ) : (
                          <span className="muted-cell">{rf.gateway_refund_id || `Reviewed by ${rf.reviewed_by || 'Admin'}`}</span>
                        )}
                      </td>
                    </tr>
                  ))}
                </tbody>
              </table>
            </div>
          </section>

          <section className="card saas-table-card">
            <div className="panel-head" style={{ paddingBottom: 12, borderBottom: '1px solid var(--saas-border)' }}>
              <div>
                <h2 className="panel-title">Failed &amp; Overdue Payment Follow-Up</h2>
                <p className="muted-cell">Identify failed attempts, dispatch retry notices to organization admins, or queue retries.</p>
              </div>
            </div>
            <div className="table-responsive">
              <table className="data-table">
                <thead><tr><th>Transaction</th><th>Organization</th><th>Amount</th><th>Failure / Issue</th><th>Retries</th><th>Actions</th></tr></thead>
                <tbody>
                  {failedTxns.length === 0 && <tr><td colSpan={6} className="empty-cell">No failed or overdue payment transactions.</td></tr>}
                  {failedTxns.map((t) => (
                    <tr key={t.id}>
                      <td><Link to={`/saas/billing/transactions/${t.id}`}><code>{t.transaction_ref}</code></Link></td>
                      <td><strong>{t.company_name}</strong></td>
                      <td><strong>{formatINR(t.amount_inr)}</strong></td>
                      <td style={{ color: '#dc2626' }}>{t.failure_reason || 'Payment declined or overdue'}</td>
                      <td>{t.retry_count || 0}</td>
                      <td>
                        <div className="action-inline">
                          <button type="button" className="btn-secondary btn-sm" onClick={() => runPost(`/api/saas/billing/transactions/${t.id}/retry`, { action: 'send_retry_notice' })}>
                            <Bell size={12} /> Send Alert
                          </button>
                          <button type="button" className="btn-primary btn-sm" onClick={() => runPost(`/api/saas/billing/transactions/${t.id}/retry`, { action: 'queue_retry' })}>
                            <RotateCcw size={12} /> Queue Retry
                          </button>
                        </div>
                      </td>
                    </tr>
                  ))}
                </tbody>
              </table>
            </div>
          </section>
        </div>
      )}

      {/* TAB 4: RECONCILIATION */}
      {tab === 'reconciliation' && (
        <section className="card panel">
          <div style={{ display: 'flex', justifyContent: 'space-between', alignItems: 'center', flexWrap: 'wrap', gap: 12, marginBottom: 16 }}>
            <div>
              <h2 className="panel-title">Payment &amp; Ledger Reconciliation</h2>
              <p className="muted-cell">Compare immutable payment transactions against internal INR billing invoices to detect discrepancies.</p>
            </div>
            <button
              type="button"
              className="btn-primary"
              disabled={busy}
              onClick={() => runPost('/api/saas/billing/reconcile', {}, (res) => setReconcileResult(res.reconciliation))}
            >
              <CheckCircle2 size={14} /> Run Reconciliation Check
            </button>
          </div>

          {reconcileResult && (
            <div className="stats-grid" style={{ marginBottom: 16 }}>
              <div className="stat-card"><span className="stat-label">Matched</span><span className="stat-value" style={{ color: '#16a34a' }}>{reconcileResult.summary?.matched ?? 0}</span></div>
              <div className="stat-card"><span className="stat-label">Amount / Status Mismatches</span><span className="stat-value" style={{ color: '#dc2626' }}>{reconcileResult.summary?.mismatch ?? 0}</span></div>
              <div className="stat-card"><span className="stat-label">Unmatched Transactions</span><span className="stat-value" style={{ color: '#d97706' }}>{reconcileResult.summary?.unmatched ?? 0}</span></div>
              <div className="stat-card"><span className="stat-label">Paid Invoices Missing Txn</span><span className="stat-value">{reconcileResult.unreconciled_paid_invoices?.length ?? 0}</span></div>
            </div>
          )}

          <div className="table-responsive">
            <table className="data-table">
              <thead><tr><th>Transaction</th><th>Linked Invoice</th><th>Txn Amount</th><th>Invoice Amount</th><th>Reconciliation Status</th><th>Verified By</th></tr></thead>
              <tbody>
                {transactions.length === 0 && <tr><td colSpan={6} className="empty-cell">No transactions to reconcile yet.</td></tr>}
                {transactions.map((t) => (
                  <tr key={t.id}>
                    <td><Link to={`/saas/billing/transactions/${t.id}`}><code>{t.transaction_ref}</code></Link></td>
                    <td>{t.billing_record_id ? <Link to={`/saas/invoices/${t.billing_record_id}`}>INV-{t.billing_record_id}</Link> : 'Unlinked'}</td>
                    <td>{formatINR(t.amount_inr)}</td>
                    <td>{t.invoice_amount != null ? formatINR(t.invoice_amount) : '-'}</td>
                    <td>
                      <span className={`badge-pill ${t.reconciliation_status === 'matched' ? 'status-resolved' : t.reconciliation_status === 'mismatch' ? 'status-overdue' : 'status-pending'}`}>
                        {t.reconciliation_status || 'unmatched'}
                      </span>
                    </td>
                    <td>{t.reconciled_by || '-'}</td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        </section>
      )}

      {/* TAB 5: TAX, GST & PAYMENT METHODS */}
      {tab === 'settings' && taxForm && methodsForm && (
        <div className="saas-grid-2">
          <section className="card panel">
            <h2 className="panel-title" style={{ marginBottom: 12 }}>GST &amp; Indian Tax Configuration</h2>
            <div style={{ display: 'grid', gap: 12 }}>
              <label style={{ display: 'flex', alignItems: 'center', gap: 8, fontSize: 13 }}>
                <input type="checkbox" checked={!!taxForm.gst_enabled} onChange={(e) => setTaxForm({ ...taxForm, gst_enabled: e.target.checked })} />
                Enable GST calculation on INR invoices
              </label>
              <div style={{ display: 'grid', gridTemplateColumns: '1fr 1fr', gap: 10 }}>
                <div>
                  <label className="form-label">GST Rate (%)</label>
                  <input type="number" step="0.5" min="0" max="28" className="form-control" value={taxForm.gst_rate} onChange={(e) => setTaxForm({ ...taxForm, gst_rate: e.target.value })} />
                </div>
                <div>
                  <label className="form-label">Tax Split Mode</label>
                  <select className="form-control" value={taxForm.tax_mode || 'cgst_sgst'} onChange={(e) => setTaxForm({ ...taxForm, tax_mode: e.target.value })}>
                    <option value="cgst_sgst">CGST + SGST (Intra-State 50/50)</option>
                    <option value="igst">IGST (Inter-State)</option>
                  </select>
                </div>
              </div>
              <div style={{ display: 'grid', gridTemplateColumns: '1fr 1fr', gap: 10 }}>
                <div>
                  <label className="form-label">Platform GSTIN</label>
                  <input className="form-control" placeholder="e.g. 27ABCDE1234F1Z5" value={taxForm.gstin || ''} onChange={(e) => setTaxForm({ ...taxForm, gstin: e.target.value })} />
                </div>
                <div>
                  <label className="form-label">SAC Code</label>
                  <input className="form-control" value={taxForm.sac_code || '998314'} onChange={(e) => setTaxForm({ ...taxForm, sac_code: e.target.value })} />
                </div>
              </div>
              <div style={{ display: 'grid', gridTemplateColumns: '1fr 1fr', gap: 10 }}>
                <div>
                  <label className="form-label">Billing Legal Entity Name</label>
                  <input className="form-control" value={taxForm.legal_name || ''} onChange={(e) => setTaxForm({ ...taxForm, legal_name: e.target.value })} />
                </div>
                <div>
                  <label className="form-label">Platform State (for GST Split)</label>
                  <input className="form-control" placeholder="e.g. Maharashtra" value={taxForm.platform_state || ''} onChange={(e) => setTaxForm({ ...taxForm, platform_state: e.target.value })} />
                </div>
              </div>
              <div>
                <button type="button" className="btn-primary" disabled={busy} onClick={() => runPost('/api/saas/billing/tax-config', taxForm)}>
                  Save Tax &amp; GST Settings
                </button>
              </div>
            </div>
          </section>

          <section className="card panel">
            <h2 className="panel-title" style={{ marginBottom: 12 }}>Supported INR Payment Methods</h2>
            <p className="muted-cell" style={{ marginBottom: 12 }}>
              Control active billing channels. Card numbers, CVVs, UPI PINs, and passwords are never collected or stored.
            </p>
            <div style={{ display: 'grid', gap: 10, marginBottom: 16 }}>
              {Object.values(methodsForm).map((m) => (
                <label key={m.key} style={{ display: 'flex', alignItems: 'center', justifyContent: 'space-between', padding: '10px 12px', border: '1px solid var(--saas-border)', borderRadius: 8 }}>
                  <span style={{ display: 'flex', alignItems: 'center', gap: 8, fontWeight: 600, fontSize: 13 }}>
                    {methodIcon(m.key)} {m.label}
                  </span>
                  <input
                    type="checkbox"
                    checked={!!m.enabled}
                    onChange={(e) => setMethodsForm({
                      ...methodsForm,
                      [m.key]: { ...m, enabled: e.target.checked },
                    })}
                  />
                </label>
              ))}
            </div>
            <button type="button" className="btn-primary" disabled={busy} onClick={() => runPost('/api/saas/billing/payment-methods', methodsForm)}>
              Save Payment Methods
            </button>
            <div style={{ marginTop: 18, padding: 12, borderRadius: 8, background: 'var(--saas-canvas)', border: '1px solid var(--saas-border)', fontSize: 12 }}>
              <strong>Backend Payment Gateway Environment</strong>
              <div className="muted-cell" style={{ marginTop: 4 }}>
                Provider: <code>{gatewayStatus.provider || 'razorpay'}</code> &bull; Keys Configured:{' '}
                <strong>{gatewayStatus.configured ? 'Yes' : 'No'}</strong> &bull; Webhook Secret:{' '}
                <strong>{gatewayStatus.webhook_configured ? 'Yes' : 'No'}</strong>
              </div>
              {gatewayStatus.key_id_masked && (
                <div className="muted-cell">Public Key ID: <code>{gatewayStatus.key_id_masked}</code></div>
              )}
            </div>
          </section>
        </div>
      )}

      {/* TAB 6: PAYMENT REPORTS */}
      {tab === 'reports' && (
        <>
          <div style={{ display: 'flex', justifyContent: 'space-between', alignItems: 'center', flexWrap: 'wrap', gap: 10, marginBottom: 14 }}>
            <div className="action-inline">
              {['daily', 'monthly', 'yearly'].map((p) => (
                <button
                  key={p}
                  type="button"
                  className={reportPeriod === p ? 'btn-primary btn-sm' : 'btn-secondary btn-sm'}
                  onClick={() => setReportPeriod(p)}
                >
                  {p.charAt(0).toUpperCase() + p.slice(1)} View
                </button>
              ))}
            </div>
            <a href="/saas/export/billing" className="btn-primary btn-sm"><Download size={13} /> Export Billing CSV</a>
          </div>

          <div className="saas-grid-2" style={{ marginBottom: 16 }}>
            <section className="card panel">
              <h2 className="panel-title" style={{ marginBottom: 12 }}>
                {reportPeriod.charAt(0).toUpperCase() + reportPeriod.slice(1)} INR Payment Trend
              </h2>
              <ChartBox type="bar" data={reportChartData} height={240} />
            </section>
            <section className="card panel">
              <h2 className="panel-title" style={{ marginBottom: 12 }}>Collected Volume by Payment Method (INR)</h2>
              <ChartBox type="bar" data={methodChartData} height={240} />
            </section>
          </div>

          <section className="card saas-table-card">
            <div className="table-responsive">
              <table className="data-table">
                <thead><tr><th>Period</th><th>Paid Invoices / Txns</th><th>Collected INR</th><th>Failed / Overdue INR</th></tr></thead>
                <tbody>
                  {(reportData.rows || []).length === 0 && (
                    <tr><td colSpan={4} className="empty-cell">No payment activity recorded for this interval yet.</td></tr>
                  )}
                  {(reportData.rows || []).map((row) => (
                    <tr key={row.period}>
                      <td><strong>{row.period}</strong></td>
                      <td>{row.paid_count}</td>
                      <td style={{ color: '#16a34a', fontWeight: 600 }}>{formatINR(row.collected_inr)}</td>
                      <td style={{ color: row.failed_or_overdue_inr > 0 ? '#dc2626' : 'inherit' }}>{formatINR(row.failed_or_overdue_inr)}</td>
                    </tr>
                  ))}
                </tbody>
              </table>
            </div>
          </section>
        </>
      )}

      {/* MODAL: RECORD TRANSACTION */}
      {txnModal && (
        <div className="saas-modal-backdrop show" role="dialog" aria-modal="true" onClick={(e) => { if (e.target === e.currentTarget && !busy) setTxnModal(null); }}>
          <div className="saas-modal-card" style={{ maxWidth: 520 }}>
            <h3 style={{ marginBottom: 6, fontSize: 17, fontWeight: 700 }}>Record Payment Transaction (INR)</h3>
            <p className="muted-cell" style={{ marginBottom: 12 }}>
              Record an offline bank transfer (UTR verified) or create a pending online payment intent awaiting backend signature verification.
            </p>
            <div style={{ display: 'grid', gap: 10 }}>
              <div style={{ display: 'grid', gridTemplateColumns: '1fr 1fr', gap: 10 }}>
                <div>
                  <label className="form-label">Organization</label>
                  <select className="form-control" value={txnModal.company_id} onChange={(e) => setTxnModal({ ...txnModal, company_id: e.target.value, billing_record_id: '' })}>
                    {companies.map((c) => <option key={c.id} value={c.id}>{c.name}</option>)}
                  </select>
                </div>
                <div>
                  <label className="form-label">Link Open Invoice (optional)</label>
                  <select
                    className="form-control"
                    value={txnModal.billing_record_id}
                    onChange={(e) => {
                      const inv = records.find((r) => String(r.id) === e.target.value);
                      setTxnModal({
                        ...txnModal,
                        billing_record_id: e.target.value,
                        amount_inr: inv ? String(inv.amount) : txnModal.amount_inr,
                      });
                    }}
                  >
                    <option value="">Standalone / Unlinked</option>
                    {records
                      .filter((r) => String(r.company_id) === String(txnModal.company_id) && r.status !== 'paid' && r.status !== 'refunded')
                      .map((r) => (
                        <option key={r.id} value={r.id}>INV-{r.id} ({formatINR(r.amount)} · {r.status})</option>
                      ))}
                  </select>
                </div>
              </div>
              <div style={{ display: 'grid', gridTemplateColumns: '1fr 1fr', gap: 10 }}>
                <div>
                  <label className="form-label">Payment Method</label>
                  <select
                    className="form-control"
                    value={txnModal.payment_method}
                    onChange={(e) => {
                      const pm = e.target.value;
                      const isOffline = pm === 'bank_transfer';
                      setTxnModal({
                        ...txnModal,
                        payment_method: pm,
                        settlement_type: isOffline ? 'offline_settlement' : 'online_gateway',
                        status: isOffline ? 'successful' : 'pending',
                      });
                    }}
                  >
                    {Object.values(methodsConfig).filter((m) => m.enabled).map((m) => (
                      <option key={m.key} value={m.key}>{m.label}</option>
                    ))}
                  </select>
                </div>
                <div>
                  <label className="form-label">Status</label>
                  <select className="form-control" value={txnModal.status} onChange={(e) => setTxnModal({ ...txnModal, status: e.target.value })}>
                    {txnModal.settlement_type === 'offline_settlement' && <option value="successful">Successful (Bank UTR Verified)</option>}
                    <option value="pending">Pending</option>
                    <option value="failed">Failed</option>
                  </select>
                </div>
              </div>
              <div style={{ display: 'grid', gridTemplateColumns: '1fr 1fr', gap: 10 }}>
                <div>
                  <label className="form-label">Amount (INR) *</label>
                  <input type="number" step="0.01" min="1" className="form-control" value={txnModal.amount_inr} onChange={(e) => setTxnModal({ ...txnModal, amount_inr: e.target.value })} />
                </div>
                <div>
                  <label className="form-label">Masked Reference / UTR *</label>
                  <input className="form-control" placeholder="e.g. NEFT UTR98421 or HDFC UPI" value={txnModal.payment_method_hint} onChange={(e) => setTxnModal({ ...txnModal, payment_method_hint: e.target.value })} />
                </div>
              </div>
              {txnModal.status === 'failed' && (
                <div>
                  <label className="form-label">Failure Reason</label>
                  <input className="form-control" placeholder="e.g. Bank authorization timeout" value={txnModal.failure_reason} onChange={(e) => setTxnModal({ ...txnModal, failure_reason: e.target.value })} />
                </div>
              )}
              <div>
                <label className="form-label">Notes (optional)</label>
                <input className="form-control" value={txnModal.notes} onChange={(e) => setTxnModal({ ...txnModal, notes: e.target.value })} />
              </div>
            </div>
            <div style={{ display: 'flex', justifyContent: 'flex-end', gap: 8, marginTop: 18 }}>
              <button type="button" className="btn-secondary" disabled={busy} onClick={() => setTxnModal(null)}>Cancel</button>
              <button type="button" className="btn-primary" disabled={busy} onClick={() => runPost('/api/saas/billing/transactions', txnModal, () => setTxnModal(null))}>
                {busy ? 'Recording...' : 'Submit Transaction'}
              </button>
            </div>
          </div>
        </div>
      )}

      {/* MODAL: VERIFY GATEWAY SIGNATURE */}
      {verifyModal && (
        <div className="saas-modal-backdrop show" role="dialog" aria-modal="true" onClick={(e) => { if (e.target === e.currentTarget && !busy) setVerifyModal(null); }}>
          <div className="saas-modal-card" style={{ maxWidth: 480 }}>
            <h3 style={{ marginBottom: 6, fontSize: 17, fontWeight: 700 }}>Backend Gateway Signature Verification</h3>
            <p className="muted-cell" style={{ marginBottom: 12 }}>
              Verifies <code>razorpay_order_id | razorpay_payment_id</code> HMAC-SHA256 signature against <code>RAZORPAY_KEY_SECRET</code>.
            </p>
            <div style={{ display: 'grid', gap: 10 }}>
              <div><label className="form-label">Gateway Order ID</label><input className="form-control" value={verifyModal.razorpay_order_id} onChange={(e) => setVerifyModal({ ...verifyModal, razorpay_order_id: e.target.value })} /></div>
              <div><label className="form-label">Gateway Payment ID</label><input className="form-control" value={verifyModal.razorpay_payment_id} onChange={(e) => setVerifyModal({ ...verifyModal, razorpay_payment_id: e.target.value })} /></div>
              <div><label className="form-label">HMAC Signature</label><input className="form-control" value={verifyModal.razorpay_signature} onChange={(e) => setVerifyModal({ ...verifyModal, razorpay_signature: e.target.value })} /></div>
            </div>
            <div style={{ display: 'flex', justifyContent: 'flex-end', gap: 8, marginTop: 18 }}>
              <button type="button" className="btn-secondary" disabled={busy} onClick={() => setVerifyModal(null)}>Cancel</button>
              <button type="button" className="btn-primary" disabled={busy} onClick={() => runPost('/api/saas/billing/verify-gateway', verifyModal, () => setVerifyModal(null))}>
                Verify Signature
              </button>
            </div>
          </div>
        </div>
      )}

      {/* MODAL: INITIATE REFUND */}
      {refundModal && (
        <div className="saas-modal-backdrop show" role="dialog" aria-modal="true" onClick={(e) => { if (e.target === e.currentTarget && !busy) setRefundModal(null); }}>
          <div className="saas-modal-card" style={{ maxWidth: 440 }}>
            <h3 style={{ marginBottom: 6, fontSize: 17, fontWeight: 700 }}>Initiate Refund · {refundModal.transaction_ref}</h3>
            <div style={{ display: 'grid', gap: 10, marginTop: 10 }}>
              <div>
                <label className="form-label">Refund Amount (Max {formatINR(refundModal.max_inr)})</label>
                <input type="number" step="0.01" min="1" max={refundModal.max_inr} className="form-control" value={refundModal.amount_inr} onChange={(e) => setRefundModal({ ...refundModal, amount_inr: e.target.value })} />
              </div>
              <div>
                <label className="form-label">Refund Reason *</label>
                <textarea className="form-control" rows={3} value={refundModal.reason} onChange={(e) => setRefundModal({ ...refundModal, reason: e.target.value })} />
              </div>
            </div>
            <div style={{ display: 'flex', justifyContent: 'flex-end', gap: 8, marginTop: 18 }}>
              <button type="button" className="btn-secondary" disabled={busy} onClick={() => setRefundModal(null)}>Cancel</button>
              <button
                type="button"
                className="btn-danger"
                disabled={busy || !refundModal.reason.trim()}
                onClick={() => runPost(`/api/saas/billing/transactions/${refundModal.transaction_id}/refund`, { amount_inr: refundModal.amount_inr, reason: refundModal.reason }, () => setRefundModal(null))}
              >
                Submit Refund Request
              </button>
            </div>
          </div>
        </div>
      )}

      {/* MODAL: REVIEW REFUND */}
      {reviewModal && (
        <div className="saas-modal-backdrop show" role="dialog" aria-modal="true" onClick={(e) => { if (e.target === e.currentTarget && !busy) setReviewModal(null); }}>
          <div className="saas-modal-card" style={{ maxWidth: 440 }}>
            <h3 style={{ marginBottom: 6, fontSize: 17, fontWeight: 700, textTransform: 'capitalize' }}>
              {reviewModal.decision} Refund · {reviewModal.refund_ref}
            </h3>
            <div style={{ display: 'grid', gap: 10, marginTop: 10 }}>
              {reviewModal.decision === 'process' && (
                <div>
                  <label className="form-label">Bank / Gateway Refund Ref (if applicable)</label>
                  <input className="form-control" placeholder="e.g. rfnd_... or UTR..." value={reviewModal.gateway_refund_id} onChange={(e) => setReviewModal({ ...reviewModal, gateway_refund_id: e.target.value })} />
                </div>
              )}
              <div>
                <label className="form-label">Review Note</label>
                <textarea className="form-control" rows={2} value={reviewModal.review_note} onChange={(e) => setReviewModal({ ...reviewModal, review_note: e.target.value })} />
              </div>
            </div>
            <div style={{ display: 'flex', justifyContent: 'flex-end', gap: 8, marginTop: 18 }}>
              <button type="button" className="btn-secondary" disabled={busy} onClick={() => setReviewModal(null)}>Cancel</button>
              <button
                type="button"
                className={reviewModal.decision === 'reject' ? 'btn-danger' : 'btn-primary'}
                disabled={busy}
                onClick={() => runPost(`/api/saas/billing/refunds/${reviewModal.id}/review`, {
                  decision: reviewModal.decision,
                  review_note: reviewModal.review_note,
                  gateway_refund_id: reviewModal.gateway_refund_id || undefined,
                }, () => setReviewModal(null))}
              >
                Confirm {reviewModal.decision}
              </button>
            </div>
          </div>
        </div>
      )}

      <ConfirmModal
        open={!!confirmState}
        title={confirmState?.title}
        message={confirmState?.message}
        confirmLabel={confirmState?.confirmLabel}
        danger={confirmState?.danger}
        busy={busy}
        onConfirm={confirmState?.onConfirm}
        onCancel={() => !busy && setConfirmState(null)}
      />
    </SaasLayout>
  );
}

import React, { useCallback, useEffect, useMemo, useState } from 'react';
import { Link } from 'react-router-dom';
import {
  Building2,
  CheckCircle2,
  Download,
  Edit3,
  ExternalLink,
  FileText,
  Mail,
  Plus,
  RefreshCw,
  Search,
  Send,
  XCircle,
} from 'lucide-react';
import { apiGet, apiPost, apiPut } from '../../api/client';
import { useAuth } from '../../context/AuthContext';
import SaasLayout from '../../components/SaasLayout';
import ChartBox from '../../components/ChartBox';
import { formatDateTime, formatINR } from '../../utils/format';

const INV_BADGE = {
  paid: 'status-resolved',
  issued: 'status-pending',
  partially_paid: 'status-progress',
  overdue: 'status-overdue',
  draft: 'status-open',
  canceled: 'status-closed',
  refunded: 'status-closed',
};

const TABS = [
  { id: 'invoices', label: 'Invoices' },
  { id: 'credits', label: 'Credit Notes' },
  { id: 'profiles', label: 'Org Billing Profiles' },
  { id: 'reports', label: 'Invoice Reports' },
];

export default function SaasInvoicesPage() {
  const { addToast } = useAuth();
  const [data, setData] = useState(null);
  const [loading, setLoading] = useState(true);
  const [busy, setBusy] = useState(false);
  const [tab, setTab] = useState('invoices');
  const [reportPeriod, setReportPeriod] = useState('monthly');

  // Search, Filters & Pagination
  const [search, setSearch] = useState('');
  const [statusFilter, setStatusFilter] = useState('');
  const [dateFrom, setDateFrom] = useState('');
  const [dateTo, setDateTo] = useState('');
  const [page, setPage] = useState(1);
  const pageSize = 10;

  // Modals
  const [invModal, setInvModal] = useState(null); // create or edit draft
  const [cancelModal, setCancelModal] = useState(null);
  const [emailModal, setEmailModal] = useState(null);
  const [profileModal, setProfileModal] = useState(null);

  const loadInvoices = useCallback(() => {
    setLoading(true);
    apiGet(`/api/saas/invoices?period=${encodeURIComponent(reportPeriod)}`)
      .then(setData)
      .catch((e) => addToast(e.message, 'error'))
      .finally(() => setLoading(false));
  }, [addToast, reportPeriod]);

  useEffect(() => {
    loadInvoices();
  }, [loadInvoices]);

  const overview = data?.overview || {};
  const records = data?.records || [];
  const creditNotes = data?.credit_notes || [];
  const companies = data?.companies || [];
  const plans = data?.plans || [];
  const taxCfg = data?.tax_config || {};
  const reportData = data?.reports || {};

  const filteredInvoices = useMemo(() => {
    const q = search.trim().toLowerCase();
    return records.filter((r) => {
      if (q) {
        const hay = `${r.invoice_number || ''} INV-${r.id} ${r.company_name || ''} ${r.latest_txn_ref || ''} ${r.description || ''}`.toLowerCase();
        if (!hay.includes(q)) return false;
      }
      if (statusFilter) {
        const eff = r.effective_status || r.status;
        if (eff !== statusFilter && r.status !== statusFilter) return false;
      }
      const dtStr = String(r.issued_on || '').slice(0, 10);
      if (dateFrom && (!dtStr || dtStr < dateFrom)) return false;
      if (dateTo && (!dtStr || dtStr > dateTo)) return false;
      return true;
    });
  }, [records, search, statusFilter, dateFrom, dateTo]);

  useEffect(() => {
    setPage(1);
  }, [search, statusFilter, dateFrom, dateTo]);

  const totalPages = Math.max(1, Math.ceil(filteredInvoices.length / pageSize));
  const pagedInvoices = filteredInvoices.slice((page - 1) * pageSize, page * pageSize);

  const chartData = useMemo(() => ({
    labels: reportData.labels?.length ? reportData.labels : ['No Data'],
    datasets: [
      {
        label: 'Billed INR',
        data: reportData.billed_values?.length ? reportData.billed_values : [0],
        backgroundColor: '#2563eb',
        borderRadius: 6,
      },
      {
        label: 'Collected INR',
        data: reportData.collected_values?.length ? reportData.collected_values : [0],
        backgroundColor: '#16a34a',
        borderRadius: 6,
      },
    ],
  }), [reportData]);

  const runAction = async (fn, onDone) => {
    setBusy(true);
    try {
      const res = await fn();
      addToast(res.message || 'Done.', 'success');
      if (onDone) onDone(res);
      loadInvoices();
    } catch (err) {
      addToast(err.message, 'error');
    } finally {
      setBusy(false);
    }
  };

  const openCreateModal = () => {
    const firstOrg = companies[0];
    const firstPlan = plans.find((p) => p.is_active && p.code !== 'legacy') || plans[0];
    const todayStr = new Date().toISOString().slice(0, 10);
    const nextMonth = new Date(Date.now() + 30 * 86400000).toISOString().slice(0, 10);
    const dueStr = new Date(Date.now() + 14 * 86400000).toISOString().slice(0, 10);
    setInvModal({
      mode: 'create',
      company_id: firstOrg?.id ? String(firstOrg.id) : '',
      plan_id: firstPlan?.id ? String(firstPlan.id) : '',
      plan_name: firstPlan?.name || '',
      billing_cycle: 'monthly',
      plan_price_inr: firstPlan ? String(firstPlan.price || 999) : '999',
      discount_inr: '0',
      additional_charges_inr: '0',
      apply_gst: !!taxCfg.gst_enabled,
      gst_rate: String(taxCfg.gst_rate ?? 18),
      status: 'issued',
      billing_period_start: todayStr,
      billing_period_end: nextMonth,
      due_on: dueStr,
      description: firstPlan ? `${firstPlan.name} Subscription` : 'Subscription Invoice',
      notes: '',
    });
  };

  const openEditDraftModal = (inv) => {
    setInvModal({
      mode: 'edit',
      id: inv.id,
      invoice_number: inv.invoice_number,
      company_id: String(inv.company_id),
      company_name: inv.company_name,
      plan_price_inr: String(inv.plan_price_inr ?? inv.subtotal_inr ?? inv.amount),
      discount_inr: String(inv.discount_inr || 0),
      additional_charges_inr: String(inv.additional_charges_inr || 0),
      apply_gst: Number(inv.gst_rate || 0) > 0,
      gst_rate: String(inv.gst_rate ?? taxCfg.gst_rate ?? 18),
      billing_period_start: String(inv.billing_period_start || '').slice(0, 10),
      billing_period_end: String(inv.billing_period_end || '').slice(0, 10),
      due_on: String(inv.due_on || '').slice(0, 10),
      description: inv.description || '',
      notes: inv.notes || '',
    });
  };

  // Live GST Preview inside modal
  const modalPreview = useMemo(() => {
    if (!invModal) return null;
    const base = Math.max(0, Number(invModal.plan_price_inr || 0) - Number(invModal.discount_inr || 0) + Number(invModal.additional_charges_inr || 0));
    const rate = invModal.apply_gst ? Number(invModal.gst_rate || 0) : 0;
    const gst = Math.round(base * rate) / 100;
    const comp = companies.find((c) => String(c.id) === String(invModal.company_id));
    const pState = (taxCfg.platform_state || 'Maharashtra').trim().toLowerCase();
    const cState = (comp?.billing_state || '').trim().toLowerCase();
    const isIgst = (cState && pState && cState !== pState) || (!cState && taxCfg.tax_mode === 'igst');
    return { subtotal: base, gst, total: base + gst, rate, isIgst, stateLabel: comp?.billing_state || taxCfg.platform_state || 'Same State' };
  }, [invModal, companies, taxCfg]);

  return (
    <SaasLayout breadcrumb="Organization Invoices">
      <div className="page-header">
        <div>
          <p className="eyebrow">Revenue &amp; Billing</p>
          <h1 className="page-title">Organization Invoices (INR)</h1>
          <p className="page-subtitle">
            Generate GST-compliant tax invoices, manage drafts and credit notes, verify payments, and email PDFs to organization billing contacts.
          </p>
        </div>
        <div className="page-actions">
          <button type="button" className="btn-secondary" onClick={loadInvoices} disabled={loading}>
            <RefreshCw size={14} /> Refresh
          </button>
          <button type="button" className="btn-primary" onClick={openCreateModal} disabled={companies.length === 0}>
            <Plus size={14} /> Create Invoice
          </button>
        </div>
      </div>

      {/* Invoice Dashboard KPI Cards */}
      <div className="stats-grid" style={{ marginBottom: 16 }}>
        <div className="stat-card" onClick={() => { setTab('invoices'); setStatusFilter(''); }} style={{ cursor: 'pointer' }}>
          <span className="stat-label">Total Invoices</span>
          <span className="stat-value">{overview.total_invoices ?? records.length}</span>
          <span className="stat-note">Billed {formatINR(overview.total_billed_inr || 0)}</span>
        </div>
        <div className="stat-card" onClick={() => { setTab('invoices'); setStatusFilter('paid'); }} style={{ cursor: 'pointer' }}>
          <span className="stat-label">Paid Invoices</span>
          <span className="stat-value" style={{ color: '#16a34a' }}>{overview.paid ?? 0}</span>
          <span className="stat-note">Collected {formatINR(overview.total_collected_inr || 0)}</span>
        </div>
        <div className="stat-card" onClick={() => { setTab('invoices'); setStatusFilter('issued'); }} style={{ cursor: 'pointer' }}>
          <span className="stat-label">Unpaid / Issued</span>
          <span className="stat-value" style={{ color: '#d97706' }}>{overview.issued ?? 0}</span>
          <span className="stat-note">{overview.partially_paid || 0} partially paid</span>
        </div>
        <div className="stat-card" onClick={() => { setTab('invoices'); setStatusFilter('overdue'); }} style={{ cursor: 'pointer' }}>
          <span className="stat-label">Overdue</span>
          <span className="stat-value" style={{ color: '#dc2626' }}>{overview.overdue ?? 0}</span>
          <span className="stat-note">Outstanding {formatINR(overview.outstanding_balance_inr || 0)}</span>
        </div>
        <div className="stat-card" onClick={() => { setTab('invoices'); setStatusFilter('canceled'); }} style={{ cursor: 'pointer' }}>
          <span className="stat-label">Cancelled / Draft</span>
          <span className="stat-value">{(overview.canceled ?? 0) + (overview.draft ?? 0)}</span>
          <span className="stat-note">{overview.draft || 0} drafts · {overview.refunded || 0} refunded</span>
        </div>
        <div className="stat-card" onClick={() => setTab('credits')} style={{ cursor: 'pointer' }}>
          <span className="stat-label">Credit Notes Issued</span>
          <span className="stat-value" style={{ color: '#2563eb' }}>{formatINR(overview.credits_issued_inr || 0)}</span>
          <span className="stat-note">{creditNotes.length} credit / adjustment note(s)</span>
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

      {/* TAB 1: INVOICES LIST */}
      {tab === 'invoices' && (
        <>
          <section className="card panel" style={{ marginBottom: 14 }}>
            <div className="filter-bar">
              <div className="filter-field" style={{ flex: '2 1 220px' }}>
                <label>Search Invoice / Organization / Txn ID</label>
                <div className="input-icon-wrap">
                  <Search size={14} />
                  <input
                    className="form-control"
                    placeholder="SD-INV-..., organization, TXN-..."
                    value={search}
                    onChange={(e) => setSearch(e.target.value)}
                  />
                </div>
              </div>
              <div className="filter-field">
                <label>Status</label>
                <select className="form-control" value={statusFilter} onChange={(e) => setStatusFilter(e.target.value)}>
                  <option value="">All Statuses</option>
                  <option value="draft">Draft</option>
                  <option value="issued">Issued (Unpaid)</option>
                  <option value="partially_paid">Partially Paid</option>
                  <option value="paid">Paid</option>
                  <option value="overdue">Overdue</option>
                  <option value="canceled">Cancelled</option>
                  <option value="refunded">Refunded</option>
                </select>
              </div>
              <div className="filter-field">
                <label>Issued From</label>
                <input type="date" className="form-control" value={dateFrom} onChange={(e) => setDateFrom(e.target.value)} />
              </div>
              <div className="filter-field">
                <label>Issued To</label>
                <input type="date" className="form-control" value={dateTo} onChange={(e) => setDateTo(e.target.value)} />
              </div>
              <div className="filter-field" style={{ flex: '0 0 auto' }}>
                <button type="button" className="btn-secondary" onClick={() => { setSearch(''); setStatusFilter(''); setDateFrom(''); setDateTo(''); }}>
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
                    <th>Invoice #</th>
                    <th>Organization &amp; Plan</th>
                    <th>Subtotal + GST</th>
                    <th>Total / Balance</th>
                    <th>Status</th>
                    <th>Dates</th>
                    <th>Actions</th>
                  </tr>
                </thead>
                <tbody>
                  {loading && <tr><td colSpan={7} className="empty-cell">Loading invoices...</td></tr>}
                  {!loading && pagedInvoices.length === 0 && (
                    <tr><td colSpan={7} className="empty-cell">No organization invoices match your filters.</td></tr>
                  )}
                  {!loading && pagedInvoices.map((r) => {
                    const eff = r.effective_status || r.status;
                    return (
                      <tr key={r.id}>
                        <td>
                          <Link to={`/saas/invoices/${r.id}`} style={{ fontWeight: 700 }}>
                            <code>{r.invoice_number}</code>
                          </Link>
                          {r.latest_txn_ref && <div className="muted-cell">Txn <code>{r.latest_txn_ref}</code></div>}
                        </td>
                        <td>
                          <strong>{r.company_name}</strong>
                          <div className="muted-cell">{r.plan_name || r.description || 'Platform Charge'}</div>
                        </td>
                        <td>
                          <div>{formatINR(r.subtotal_inr)}</div>
                          <div className="muted-cell">
                            {Number(r.igst_inr) > 0
                              ? `IGST: ${formatINR(r.igst_inr)}`
                              : `CGST+SGST: ${formatINR(r.gst_amount_inr)}`}
                          </div>
                        </td>
                        <td>
                          <strong>{formatINR(r.amount)}</strong>
                          {r.balance_due_inr > 0 && eff !== 'canceled' && (
                            <div className="muted-cell" style={{ color: '#d97706' }}>Due {formatINR(r.balance_due_inr)}</div>
                          )}
                        </td>
                        <td>
                          <span className={`badge-pill ${INV_BADGE[eff] || 'status-pending'}`}>
                            {eff.replace('_', ' ')}
                          </span>
                          {r.emailed_at && <div className="muted-cell">Emailed</div>}
                        </td>
                        <td>
                          <div>Issued {r.issued_on}</div>
                          <div className="muted-cell">Due {r.due_on || 'Upon Receipt'}</div>
                        </td>
                        <td>
                          <div className="action-inline">
                            <Link to={`/saas/invoices/${r.id}`} className="btn-secondary btn-sm">
                              Open <ExternalLink size={12} />
                            </Link>
                            <a href={`/saas/invoices/${r.id}/pdf`} className="btn-secondary btn-sm" title="Download PDF">
                              <Download size={12} /> PDF
                            </a>
                            {eff === 'draft' && (
                              <>
                                <button type="button" className="btn-secondary btn-sm" onClick={() => openEditDraftModal(r)}>
                                  <Edit3 size={12} /> Edit
                                </button>
                                <button type="button" className="btn-primary btn-sm" onClick={() => runAction(() => apiPost(`/api/saas/invoices/${r.id}/action`, { action: 'issue' }))}>
                                  <Send size={12} /> Issue
                                </button>
                              </>
                            )}
                            {eff !== 'draft' && eff !== 'canceled' && (
                              <button
                                type="button"
                                className="btn-secondary btn-sm"
                                title="Email Invoice"
                                onClick={() => setEmailModal({
                                  id: r.id,
                                  invoice_number: r.invoice_number,
                                  recipient_email: r.billing_email_snapshot || r.billing_email || r.admin_email || '',
                                })}
                              >
                                <Mail size={12} />
                              </button>
                            )}
                            {eff !== 'paid' && eff !== 'refunded' && eff !== 'canceled' && (
                              <button
                                type="button"
                                className="btn-danger-sm"
                                title="Cancel Invoice"
                                onClick={() => setCancelModal({ id: r.id, invoice_number: r.invoice_number, reason: '' })}
                              >
                                <XCircle size={12} />
                              </button>
                            )}
                          </div>
                        </td>
                      </tr>
                    );
                  })}
                </tbody>
              </table>
            </div>
            {filteredInvoices.length > pageSize && (
              <div className="pagination-bar">
                <span className="muted-cell">
                  Showing {(page - 1) * pageSize + 1}–{Math.min(page * pageSize, filteredInvoices.length)} of {filteredInvoices.length}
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

      {/* TAB 2: CREDIT NOTES */}
      {tab === 'credits' && (
        <section className="card saas-table-card">
          <div className="panel-head" style={{ paddingBottom: 12, borderBottom: '1px solid var(--saas-border)' }}>
            <div>
              <h2 className="panel-title">Credit Notes &amp; Invoice Adjustments</h2>
              <p className="muted-cell">Issued credit notes preserve immutable invoice history while tracking refunds and post-issue adjustments.</p>
            </div>
          </div>
          <div className="table-responsive">
            <table className="data-table">
              <thead><tr><th>Credit Note #</th><th>Invoice #</th><th>Organization</th><th>Subtotal + GST</th><th>Total Credit (INR)</th><th>Reason</th><th>Created</th></tr></thead>
              <tbody>
                {creditNotes.length === 0 && <tr><td colSpan={7} className="empty-cell">No credit notes issued yet.</td></tr>}
                {creditNotes.map((cn) => (
                  <tr key={cn.id}>
                    <td><code>{cn.credit_note_number}</code></td>
                    <td><Link to={`/saas/invoices/${cn.billing_record_id}`}><code>{cn.invoice_number || `INV-${cn.billing_record_id}`}</code></Link></td>
                    <td><strong>{cn.company_name}</strong></td>
                    <td>{formatINR(cn.subtotal_inr)} + {formatINR(cn.gst_amount_inr)} GST</td>
                    <td><strong>{formatINR(cn.amount_inr)}</strong></td>
                    <td>{cn.reason}</td>
                    <td>{formatDateTime(cn.created_at)}</td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        </section>
      )}

      {/* TAB 3: ORGANIZATION BILLING PROFILES */}
      {tab === 'profiles' && (
        <section className="card saas-table-card">
          <div className="panel-head" style={{ paddingBottom: 12, borderBottom: '1px solid var(--saas-border)' }}>
            <div>
              <h2 className="panel-title">Organization GSTIN, State &amp; Billing Address Directory</h2>
              <p className="muted-cell">Configure billing location and GSTIN per organization to compute intra-state CGST+SGST vs inter-state IGST accurately.</p>
            </div>
          </div>
          <div className="table-responsive">
            <table className="data-table">
              <thead><tr><th>Organization</th><th>Billing State</th><th>GSTIN</th><th>Billing Email</th><th>Billing Address</th><th>Action</th></tr></thead>
              <tbody>
                {companies.map((c) => (
                  <tr key={c.id}>
                    <td><strong>{c.name}</strong></td>
                    <td>{c.billing_state || 'Not set'}</td>
                    <td>{c.billing_gstin ? <code>{c.billing_gstin}</code> : '-'}</td>
                    <td>{c.billing_email || '-'}</td>
                    <td style={{ maxWidth: 260 }}>{c.billing_address || '-'}</td>
                    <td>
                      <button
                        type="button"
                        className="btn-secondary btn-sm"
                        onClick={() => setProfileModal({
                          company_id: c.id,
                          company_name: c.name,
                          billing_state: c.billing_state || '',
                          billing_gstin: c.billing_gstin || '',
                          billing_email: c.billing_email || '',
                          billing_address: c.billing_address || '',
                        })}
                      >
                        <Building2 size={12} /> Edit Billing Profile
                      </button>
                    </td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        </section>
      )}

      {/* TAB 4: INVOICE REPORTS */}
      {tab === 'reports' && (
        <>
          <div style={{ display: 'flex', justifyContent: 'space-between', alignItems: 'center', flexWrap: 'wrap', gap: 10, marginBottom: 14 }}>
            <div className="action-inline">
              {['monthly', 'yearly'].map((p) => (
                <button key={p} type="button" className={reportPeriod === p ? 'btn-primary btn-sm' : 'btn-secondary btn-sm'} onClick={() => setReportPeriod(p)}>
                  {p.charAt(0).toUpperCase() + p.slice(1)} Report
                </button>
              ))}
            </div>
            <a href="/saas/export/billing" className="btn-primary btn-sm"><Download size={13} /> Export Invoices CSV</a>
          </div>

          <section className="card panel" style={{ marginBottom: 16 }}>
            <h2 className="panel-title" style={{ marginBottom: 12 }}>
              {reportPeriod.charAt(0).toUpperCase() + reportPeriod.slice(1)} Billed vs Collected Invoices (INR)
            </h2>
            <ChartBox type="bar" data={chartData} height={250} />
          </section>

          <section className="card saas-table-card">
            <div className="panel-head" style={{ paddingBottom: 12, borderBottom: '1px solid var(--saas-border)' }}>
              <h2 className="panel-title">Organization-Wise Invoice Summary (INR)</h2>
            </div>
            <div className="table-responsive">
              <table className="data-table">
                <thead><tr><th>Organization</th><th>Invoices</th><th>Billed INR</th><th>Collected INR</th><th>Outstanding INR</th><th>Overdue Count</th></tr></thead>
                <tbody>
                  {(reportData.organization_reports || []).length === 0 && (
                    <tr><td colSpan={6} className="empty-cell">No invoice summary rows yet.</td></tr>
                  )}
                  {(reportData.organization_reports || []).map((row) => (
                    <tr key={row.company_id}>
                      <td><strong>{row.company_name}</strong></td>
                      <td>{row.invoice_count}</td>
                      <td>{formatINR(row.billed_inr)}</td>
                      <td style={{ color: '#16a34a', fontWeight: 600 }}>{formatINR(row.collected_inr)}</td>
                      <td style={{ color: row.outstanding_inr > 0 ? '#d97706' : 'inherit' }}>{formatINR(row.outstanding_inr)}</td>
                      <td>{row.overdue_count}</td>
                    </tr>
                  ))}
                </tbody>
              </table>
            </div>
          </section>
        </>
      )}

      {/* MODAL: CREATE / EDIT DRAFT INVOICE */}
      {invModal && (
        <div className="saas-modal-backdrop show" role="dialog" aria-modal="true" onClick={(e) => { if (e.target === e.currentTarget && !busy) setInvModal(null); }}>
          <div className="saas-modal-card" style={{ maxWidth: 560 }}>
            <h3 style={{ marginBottom: 6, fontSize: 17, fontWeight: 700 }}>
              {invModal.mode === 'edit' ? `Edit Draft ${invModal.invoice_number}` : 'Create Organization Invoice (INR)'}
            </h3>
            <div style={{ display: 'grid', gap: 10, marginTop: 10 }}>
              {invModal.mode === 'create' && (
                <div style={{ display: 'grid', gridTemplateColumns: '1fr 1fr', gap: 10 }}>
                  <div>
                    <label className="form-label">Organization</label>
                    <select className="form-control" value={invModal.company_id} onChange={(e) => setInvModal({ ...invModal, company_id: e.target.value })}>
                      {companies.map((c) => <option key={c.id} value={c.id}>{c.name}</option>)}
                    </select>
                  </div>
                  <div>
                    <label className="form-label">Subscription Plan (optional)</label>
                    <select
                      className="form-control"
                      value={invModal.plan_id}
                      onChange={(e) => {
                        const pl = plans.find((p) => String(p.id) === e.target.value);
                        setInvModal({
                          ...invModal,
                          plan_id: e.target.value,
                          plan_name: pl?.name || '',
                          plan_price_inr: pl ? String(pl.price || invModal.plan_price_inr) : invModal.plan_price_inr,
                          description: pl ? `${pl.name} Subscription` : invModal.description,
                        });
                      }}
                    >
                      <option value="">Custom Charge</option>
                      {plans.map((p) => <option key={p.id} value={p.id}>{p.name} ({formatINR(p.price)})</option>)}
                    </select>
                  </div>
                </div>
              )}

              <div style={{ display: 'grid', gridTemplateColumns: '1fr 1fr 1fr', gap: 10 }}>
                <div>
                  <label className="form-label">Plan / Base INR *</label>
                  <input type="number" step="0.01" min="0" className="form-control" value={invModal.plan_price_inr} onChange={(e) => setInvModal({ ...invModal, plan_price_inr: e.target.value })} />
                </div>
                <div>
                  <label className="form-label">Discount (INR)</label>
                  <input type="number" step="0.01" min="0" className="form-control" value={invModal.discount_inr} onChange={(e) => setInvModal({ ...invModal, discount_inr: e.target.value })} />
                </div>
                <div>
                  <label className="form-label">Addl. Charges (INR)</label>
                  <input type="number" step="0.01" min="0" className="form-control" value={invModal.additional_charges_inr} onChange={(e) => setInvModal({ ...invModal, additional_charges_inr: e.target.value })} />
                </div>
              </div>

              <div style={{ display: 'grid', gridTemplateColumns: '1fr 1fr 1fr', gap: 10 }}>
                <div>
                  <label className="form-label">Period Start</label>
                  <input type="date" className="form-control" value={invModal.billing_period_start} onChange={(e) => setInvModal({ ...invModal, billing_period_start: e.target.value })} />
                </div>
                <div>
                  <label className="form-label">Period End</label>
                  <input type="date" className="form-control" value={invModal.billing_period_end} onChange={(e) => setInvModal({ ...invModal, billing_period_end: e.target.value })} />
                </div>
                <div>
                  <label className="form-label">Due Date</label>
                  <input type="date" className="form-control" value={invModal.due_on} onChange={(e) => setInvModal({ ...invModal, due_on: e.target.value })} />
                </div>
              </div>

              <div style={{ display: 'grid', gridTemplateColumns: '2fr 1fr', gap: 10 }}>
                <div>
                  <label className="form-label">Description</label>
                  <input className="form-control" value={invModal.description} onChange={(e) => setInvModal({ ...invModal, description: e.target.value })} />
                </div>
                {invModal.mode === 'create' && (
                  <div>
                    <label className="form-label">Initial Status</label>
                    <select className="form-control" value={invModal.status} onChange={(e) => setInvModal({ ...invModal, status: e.target.value })}>
                      <option value="issued">Issued (Unpaid)</option>
                      <option value="draft">Draft (Editable)</option>
                    </select>
                  </div>
                )}
              </div>

              <div style={{ display: 'flex', alignItems: 'center', justifyContent: 'space-between', flexWrap: 'wrap', gap: 10, padding: '10px 12px', borderRadius: 8, background: 'var(--saas-canvas)', border: '1px solid var(--saas-border)', fontSize: 12 }}>
                <label style={{ display: 'flex', alignItems: 'center', gap: 8 }}>
                  <input type="checkbox" checked={invModal.apply_gst} onChange={(e) => setInvModal({ ...invModal, apply_gst: e.target.checked })} />
                  Apply GST ({invModal.gst_rate}%)
                </label>
                {modalPreview && (
                  <span>
                    Subtotal {formatINR(modalPreview.subtotal)} + {modalPreview.isIgst ? 'IGST' : 'CGST+SGST'} {formatINR(modalPreview.gst)} ={' '}
                    <strong>{formatINR(modalPreview.total)}</strong>
                  </span>
                )}
              </div>
            </div>

            <div style={{ display: 'flex', justifyContent: 'flex-end', gap: 8, marginTop: 18 }}>
              <button type="button" className="btn-secondary" disabled={busy} onClick={() => setInvModal(null)}>Cancel</button>
              <button
                type="button"
                className="btn-primary"
                disabled={busy}
                onClick={() => {
                  if (invModal.mode === 'edit') {
                    runAction(() => apiPut(`/api/saas/invoices/${invModal.id}`, invModal), () => setInvModal(null));
                  } else {
                    runAction(() => apiPost('/api/saas/invoices', invModal), () => setInvModal(null));
                  }
                }}
              >
                {busy ? 'Saving...' : invModal.mode === 'edit' ? 'Save Draft Changes' : 'Create Invoice'}
              </button>
            </div>
          </div>
        </div>
      )}

      {/* MODAL: CANCEL INVOICE */}
      {cancelModal && (
        <div className="saas-modal-backdrop show" role="dialog" aria-modal="true" onClick={(e) => { if (e.target === e.currentTarget && !busy) setCancelModal(null); }}>
          <div className="saas-modal-card" style={{ maxWidth: 440 }}>
            <h3 style={{ marginBottom: 6, fontSize: 17, fontWeight: 700, color: '#dc2626' }}>Cancel {cancelModal.invoice_number}</h3>
            <p className="muted-cell" style={{ marginBottom: 10 }}>Audit logs and invoice numbers are preserved.</p>
            <textarea className="form-control" rows={3} placeholder="Cancellation reason *" value={cancelModal.reason} onChange={(e) => setCancelModal({ ...cancelModal, reason: e.target.value })} />
            <div style={{ display: 'flex', justifyContent: 'flex-end', gap: 8, marginTop: 16 }}>
              <button type="button" className="btn-secondary" disabled={busy} onClick={() => setCancelModal(null)}>Back</button>
              <button
                type="button"
                className="btn-danger"
                disabled={busy || !cancelModal.reason.trim()}
                onClick={() => runAction(() => apiPost(`/api/saas/invoices/${cancelModal.id}/action`, { action: 'cancel', reason: cancelModal.reason }), () => setCancelModal(null))}
              >
                Confirm Cancel
              </button>
            </div>
          </div>
        </div>
      )}

      {/* MODAL: EMAIL INVOICE */}
      {emailModal && (
        <div className="saas-modal-backdrop show" role="dialog" aria-modal="true" onClick={(e) => { if (e.target === e.currentTarget && !busy) setEmailModal(null); }}>
          <div className="saas-modal-card" style={{ maxWidth: 440 }}>
            <h3 style={{ marginBottom: 6, fontSize: 17, fontWeight: 700 }}>Email PDF Invoice · {emailModal.invoice_number}</h3>
            <p className="muted-cell" style={{ marginBottom: 10 }}>Sends the generated GST PDF invoice to the organization's billing contact using configured SMTP.</p>
            <label className="form-label">Billing Contact Email *</label>
            <input type="email" className="form-control" value={emailModal.recipient_email} onChange={(e) => setEmailModal({ ...emailModal, recipient_email: e.target.value })} />
            <div style={{ display: 'flex', justifyContent: 'flex-end', gap: 8, marginTop: 16 }}>
              <button type="button" className="btn-secondary" disabled={busy} onClick={() => setEmailModal(null)}>Cancel</button>
              <button
                type="button"
                className="btn-primary"
                disabled={busy || !emailModal.recipient_email.trim()}
                onClick={() => runAction(() => apiPost(`/api/saas/invoices/${emailModal.id}/action`, { action: 'email', recipient_email: emailModal.recipient_email }), () => setEmailModal(null))}
              >
                <Mail size={13} /> Send Email
              </button>
            </div>
          </div>
        </div>
      )}

      {/* MODAL: EDIT ORG BILLING PROFILE */}
      {profileModal && (
        <div className="saas-modal-backdrop show" role="dialog" aria-modal="true" onClick={(e) => { if (e.target === e.currentTarget && !busy) setProfileModal(null); }}>
          <div className="saas-modal-card" style={{ maxWidth: 480 }}>
            <h3 style={{ marginBottom: 8, fontSize: 17, fontWeight: 700 }}>Billing Profile · {profileModal.company_name}</h3>
            <div style={{ display: 'grid', gap: 10 }}>
              <div style={{ display: 'grid', gridTemplateColumns: '1fr 1fr', gap: 10 }}>
                <div><label className="form-label">Billing State (India)</label><input className="form-control" placeholder="e.g. Maharashtra / Karnataka" value={profileModal.billing_state} onChange={(e) => setProfileModal({ ...profileModal, billing_state: e.target.value })} /></div>
                <div><label className="form-label">GSTIN</label><input className="form-control" placeholder="e.g. 27ABCDE1234F1Z5" value={profileModal.billing_gstin} onChange={(e) => setProfileModal({ ...profileModal, billing_gstin: e.target.value })} /></div>
              </div>
              <div><label className="form-label">Billing Contact Email</label><input type="email" className="form-control" value={profileModal.billing_email} onChange={(e) => setProfileModal({ ...profileModal, billing_email: e.target.value })} /></div>
              <div><label className="form-label">Billing Address</label><textarea className="form-control" rows={3} value={profileModal.billing_address} onChange={(e) => setProfileModal({ ...profileModal, billing_address: e.target.value })} /></div>
            </div>
            <div style={{ display: 'flex', justifyContent: 'flex-end', gap: 8, marginTop: 16 }}>
              <button type="button" className="btn-secondary" disabled={busy} onClick={() => setProfileModal(null)}>Cancel</button>
              <button
                type="button"
                className="btn-primary"
                disabled={busy}
                onClick={() => runAction(() => apiPost(`/api/saas/invoices/company-billing-profile/${profileModal.company_id}`, profileModal), () => setProfileModal(null))}
              >
                <CheckCircle2 size={13} /> Save Profile
              </button>
            </div>
          </div>
        </div>
      )}
    </SaasLayout>
  );
}

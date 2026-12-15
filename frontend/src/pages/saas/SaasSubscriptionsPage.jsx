import React, { useCallback, useEffect, useMemo, useState } from 'react';
import { Link } from 'react-router-dom';
import {
  AlertTriangle,
  Bell,
  Calendar,
  CheckCircle2,
  Clock,
  Download,
  ExternalLink,
  History,
  Plus,
  RefreshCw,
  Search,
  Sparkles,
  TrendingUp,
  XCircle,
} from 'lucide-react';
import { apiGet, apiPost } from '../../api/client';
import { useAuth } from '../../context/AuthContext';
import SaasLayout from '../../components/SaasLayout';
import ConfirmModal from '../../components/ConfirmModal';
import ChartBox from '../../components/ChartBox';
import { formatDateTime, formatINR } from '../../utils/format';

const STATUS_BADGE = {
  active: 'status-resolved',
  trialing: 'status-progress',
  expired: 'status-overdue',
  canceled: 'status-closed',
  past_due: 'status-pending',
  suspended: 'status-overdue',
};

const PAY_BADGE = {
  paid: 'status-resolved',
  pending: 'status-pending',
  overdue: 'status-overdue',
  failed: 'status-overdue',
  void: 'status-closed',
  none: 'status-closed',
};

const TABS = [
  { id: 'list', label: 'Subscriptions' },
  { id: 'trials', label: 'Expiring & Trials' },
  { id: 'history', label: 'Subscription History' },
  { id: 'reports', label: 'Subscription Reports' },
];

export default function SaasSubscriptionsPage() {
  const { addToast } = useAuth();
  const [data, setData] = useState(null);
  const [loading, setLoading] = useState(true);
  const [tab, setTab] = useState('list');

  // Filters & pagination
  const [search, setSearch] = useState('');
  const [planFilter, setPlanFilter] = useState('');
  const [statusFilter, setStatusFilter] = useState('');
  const [cycleFilter, setCycleFilter] = useState('');
  const [dateFrom, setDateFrom] = useState('');
  const [dateTo, setDateTo] = useState('');
  const [historySearch, setHistorySearch] = useState('');
  const [page, setPage] = useState(1);
  const pageSize = 10;

  // Modals
  const [planModal, setPlanModal] = useState(null); // { mode, company_id, company_name, plan_id, billing_cycle, status, discount_code, custom_price_inr, record_invoice, force_downgrade, reason }
  const [renewModal, setRenewModal] = useState(null); // { company_id, company_name, days, ends_on, record_invoice }
  const [cancelModal, setCancelModal] = useState(null); // { company_id, company_name, reason, immediate, effective_date }
  const [trialModal, setTrialModal] = useState(null); // { mode, company_id, company_name, plan_id, days, billing_cycle, discount_code, custom_price_inr, record_invoice }
  const [confirmState, setConfirmState] = useState(null);
  const [busy, setBusy] = useState(false);

  const loadData = useCallback(() => {
    setLoading(true);
    apiGet('/api/saas/subscriptions')
      .then((res) => setData(res))
      .catch((e) => addToast(e.message, 'error'))
      .finally(() => setLoading(false));
  }, [addToast]);

  useEffect(() => {
    loadData();
  }, [loadData]);

  const subs = data?.subscriptions || [];
  const overview = data?.overview || {};
  const plans = data?.plans || [];
  const activePlans = useMemo(() => plans.filter((p) => p.is_active && p.code !== 'legacy'), [plans]);
  const discounts = data?.discounts || [];
  const unassigned = data?.unassigned_companies || [];
  const expiringList = data?.expiring_soon || [];
  const orgReports = data?.organization_reports || [];
  const historyRows = data?.history || [];

  const runAction = async (companyId, payload, closeModal) => {
    setBusy(true);
    try {
      const res = await apiPost(`/api/saas/subscriptions/${companyId}/action`, payload);
      addToast(res.message || 'Subscription updated.', 'success');
      if (closeModal) closeModal();
      loadData();
    } catch (err) {
      addToast(err.message, 'error');
    } finally {
      setBusy(false);
    }
  };

  const filteredSubs = useMemo(() => {
    const q = search.trim().toLowerCase();
    return subs.filter((s) => {
      if (q) {
        const hay = `${s.company_name || ''} ${s.company_domain || ''} ${s.plan_name || ''} ${s.discount_code || ''}`.toLowerCase();
        if (!hay.includes(q)) return false;
      }
      if (planFilter && String(s.plan_id) !== String(planFilter)) return false;
      if (cycleFilter && (s.billing_cycle || 'monthly') !== cycleFilter) return false;
      if (statusFilter === 'expiring_soon') {
        if (!s.is_expiring_soon) return false;
      } else if (statusFilter) {
        const eff = s.effective_status || s.status;
        if (eff !== statusFilter && s.status !== statusFilter) return false;
      }
      const endStr = s.status === 'trialing' && s.trial_ends_on ? String(s.trial_ends_on).slice(0, 10) : String(s.ends_on || '').slice(0, 10);
      if (dateFrom && (!endStr || endStr < dateFrom)) return false;
      if (dateTo && (!endStr || endStr > dateTo)) return false;
      return true;
    });
  }, [subs, search, planFilter, statusFilter, cycleFilter, dateFrom, dateTo]);

  useEffect(() => {
    setPage(1);
  }, [search, planFilter, statusFilter, cycleFilter, dateFrom, dateTo]);

  const totalPages = Math.max(1, Math.ceil(filteredSubs.length / pageSize));
  const pagedSubs = filteredSubs.slice((page - 1) * pageSize, page * pageSize);

  const filteredHistory = useMemo(() => {
    const q = historySearch.trim().toLowerCase();
    if (!q) return historyRows;
    return historyRows.filter((h) =>
      `${h.company_name || ''} ${h.event_type || ''} ${h.plan_name || ''} ${h.details || ''} ${h.reason || ''} ${h.changed_by || ''}`
        .toLowerCase()
        .includes(q)
    );
  }, [historyRows, historySearch]);

  const statusChartData = useMemo(() => ({
    labels: ['Active', 'Trial', 'Pending / Past Due', 'Expired', 'Cancelled', 'Suspended'],
    datasets: [{
      label: 'Organizations',
      data: [
        overview.active || 0,
        overview.trialing || 0,
        overview.pending || 0,
        overview.expired || 0,
        overview.canceled || 0,
        overview.suspended || 0,
      ],
      backgroundColor: ['#16a34a', '#2563eb', '#d97706', '#dc2626', '#64748b', '#9333ea'],
      borderRadius: 6,
    }],
  }), [overview]);

  const planChartData = useMemo(() => {
    const breakdown = (data?.analytics?.breakdown || []).filter((b) => b.total_count > 0 || b.collected_revenue_inr > 0);
    return {
      labels: breakdown.map((b) => b.plan_name),
      datasets: [
        {
          label: 'Collected Revenue (INR)',
          data: breakdown.map((b) => b.collected_revenue_inr || 0),
          backgroundColor: '#2563eb',
          borderRadius: 6,
        },
        {
          label: 'Estimated MRR (INR)',
          data: breakdown.map((b) => b.estimated_mrr_inr || 0),
          backgroundColor: '#16a34a',
          borderRadius: 6,
        },
      ],
    };
  }, [data]);

  const openAssignModal = (sub = null) => {
    const defaultCompanyId = sub?.company_id || unassigned[0]?.id || '';
    const defaultPlan = plans.find((p) => p.id === sub?.plan_id) || activePlans[0] || plans[0];
    setPlanModal({
      mode: sub ? 'change' : 'assign',
      company_id: defaultCompanyId,
      company_name: sub?.company_name || '',
      plan_id: defaultPlan?.id || '',
      billing_cycle: sub?.billing_cycle || defaultPlan?.billing_interval || 'monthly',
      status: sub?.status && ['active', 'trialing', 'past_due'].includes(sub.status) ? sub.status : 'active',
      discount_code: sub?.discount_code || '',
      custom_price_inr: sub?.custom_price_inr ?? '',
      record_invoice: true,
      force_downgrade: false,
      reason: '',
    });
  };

  const selectedModalPlan = plans.find((p) => String(p.id) === String(planModal?.plan_id));

  return (
    <SaasLayout breadcrumb="Subscriptions">
      <div className="page-header">
        <div>
          <p className="eyebrow">Revenue &amp; Billing</p>
          <h1 className="page-title">Organization Subscriptions</h1>
          <p className="page-subtitle">
            Monitor active plans, manage trials and renewals, enforce INR usage quotas, and track payment status across organizations.
          </p>
        </div>
        <div className="page-actions">
          <button type="button" className="btn-secondary" onClick={loadData} disabled={loading}>
            <RefreshCw size={14} /> Refresh
          </button>
          <button
            type="button"
            className="btn-primary"
            onClick={() => openAssignModal(null)}
            disabled={unassigned.length === 0 && subs.length === 0}
          >
            <Plus size={14} /> Assign Subscription
          </button>
        </div>
      </div>

      {/* Overview KPI Strip */}
      <div className="stats-grid" style={{ marginBottom: 16 }}>
        <div className="stat-card" onClick={() => { setTab('list'); setStatusFilter(''); }} style={{ cursor: 'pointer' }}>
          <span className="stat-label">Total Subscriptions</span>
          <span className="stat-value">{overview.total_subscriptions ?? subs.length}</span>
          <span className="stat-note">{overview.unassigned_organizations || 0} unassigned orgs</span>
        </div>
        <div className="stat-card" onClick={() => { setTab('list'); setStatusFilter('active'); }} style={{ cursor: 'pointer' }}>
          <span className="stat-label">Active Paid</span>
          <span className="stat-value" style={{ color: '#16a34a' }}>{overview.active ?? 0}</span>
          <span className="stat-note">MRR {formatINR(overview.estimated_mrr_inr || 0)}</span>
        </div>
        <div className="stat-card" onClick={() => { setTab('list'); setStatusFilter('trialing'); }} style={{ cursor: 'pointer' }}>
          <span className="stat-label">Active Trials</span>
          <span className="stat-value" style={{ color: '#2563eb' }}>{overview.trialing ?? 0}</span>
          <span className="stat-note">Convert or extend terms</span>
        </div>
        <div className="stat-card" onClick={() => { setTab('list'); setStatusFilter('expiring_soon'); }} style={{ cursor: 'pointer' }}>
          <span className="stat-label">Expiring (&le; 14d)</span>
          <span className="stat-value" style={{ color: '#d97706' }}>{overview.expiring_soon ?? 0}</span>
          <span className="stat-note">Needs renewal reminder</span>
        </div>
        <div className="stat-card" onClick={() => { setTab('list'); setStatusFilter('expired'); }} style={{ cursor: 'pointer' }}>
          <span className="stat-label">Expired</span>
          <span className="stat-value" style={{ color: '#dc2626' }}>{overview.expired ?? 0}</span>
          <span className="stat-note">{overview.pending || 0} past due</span>
        </div>
        <div className="stat-card" onClick={() => { setTab('list'); setStatusFilter('canceled'); }} style={{ cursor: 'pointer' }}>
          <span className="stat-label">Cancelled</span>
          <span className="stat-value">{overview.canceled ?? 0}</span>
          <span className="stat-note">Historical records kept</span>
        </div>
      </div>

      {/* Expiry / Unassigned Banner */}
      {(overview.expiring_soon > 0 || overview.expired > 0) && (
        <div className="sub-alert-strip" style={{ marginBottom: 14 }}>
          <div style={{ display: 'flex', alignItems: 'center', gap: 10 }}>
            <AlertTriangle size={16} color="#d97706" />
            <span>
              <strong>{overview.expiring_soon || 0}</strong> subscription(s) expiring within 14 days and{' '}
              <strong>{overview.expired || 0}</strong> currently expired.
            </span>
          </div>
          <button type="button" className="btn-secondary btn-sm" onClick={() => setTab('trials')}>
            Review Expiring &amp; Trials
          </button>
        </div>
      )}

      {unassigned.length > 0 && (
        <div className="sub-alert-strip info" style={{ marginBottom: 14 }}>
          <div style={{ display: 'flex', alignItems: 'center', gap: 10 }}>
            <Sparkles size={16} color="#2563eb" />
            <span>
              <strong>{unassigned.length}</strong> organization(s) have no subscription plan assigned yet:{' '}
              {unassigned.slice(0, 3).map((u) => u.name).join(', ')}{unassigned.length > 3 ? '...' : ''}
            </span>
          </div>
          <button type="button" className="btn-primary btn-sm" onClick={() => openAssignModal(null)}>
            Assign Plan Now
          </button>
        </div>
      )}

      {/* Navigation Tabs */}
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

      {/* TAB 1: SUBSCRIPTIONS LIST */}
      {tab === 'list' && (
        <>
          <section className="card panel" style={{ marginBottom: 14 }}>
            <div className="filter-bar">
              <div className="filter-field" style={{ flex: '2 1 220px' }}>
                <label>Search Organization</label>
                <div className="input-icon-wrap">
                  <Search size={14} />
                  <input
                    className="form-control"
                    placeholder="Organization, domain, plan, promo code..."
                    value={search}
                    onChange={(e) => setSearch(e.target.value)}
                  />
                </div>
              </div>
              <div className="filter-field">
                <label>Plan</label>
                <select className="form-control" value={planFilter} onChange={(e) => setPlanFilter(e.target.value)}>
                  <option value="">All Plans</option>
                  {plans.map((p) => (
                    <option key={p.id} value={p.id}>{p.name}</option>
                  ))}
                </select>
              </div>
              <div className="filter-field">
                <label>Status</label>
                <select className="form-control" value={statusFilter} onChange={(e) => setStatusFilter(e.target.value)}>
                  <option value="">All Statuses</option>
                  <option value="active">Active</option>
                  <option value="trialing">Trial</option>
                  <option value="expiring_soon">Expiring (&le; 14d)</option>
                  <option value="past_due">Pending / Past Due</option>
                  <option value="expired">Expired</option>
                  <option value="canceled">Cancelled</option>
                  <option value="suspended">Suspended</option>
                </select>
              </div>
              <div className="filter-field">
                <label>Cycle</label>
                <select className="form-control" value={cycleFilter} onChange={(e) => setCycleFilter(e.target.value)}>
                  <option value="">All Cycles</option>
                  <option value="monthly">Monthly</option>
                  <option value="yearly">Yearly</option>
                </select>
              </div>
              <div className="filter-field">
                <label>Renewal From</label>
                <input type="date" className="form-control" value={dateFrom} onChange={(e) => setDateFrom(e.target.value)} />
              </div>
              <div className="filter-field">
                <label>Renewal To</label>
                <input type="date" className="form-control" value={dateTo} onChange={(e) => setDateTo(e.target.value)} />
              </div>
              <div className="filter-field" style={{ flex: '0 0 auto', alignSelf: 'flex-end' }}>
                <button
                  type="button"
                  className="btn-secondary"
                  onClick={() => { setSearch(''); setPlanFilter(''); setStatusFilter(''); setCycleFilter(''); setDateFrom(''); setDateTo(''); }}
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
                    <th>Organization</th>
                    <th>Plan &amp; INR Rate</th>
                    <th>Billing Cycle</th>
                    <th>Status &amp; Renewal</th>
                    <th>Payment Status</th>
                    <th>Usage Snapshot</th>
                    <th>Actions</th>
                  </tr>
                </thead>
                <tbody>
                  {loading && (
                    <tr><td colSpan={7} className="empty-cell">Loading subscriptions...</td></tr>
                  )}
                  {!loading && pagedSubs.length === 0 && (
                    <tr><td colSpan={7} className="empty-cell">No organization subscriptions match the selected filters.</td></tr>
                  )}
                  {!loading && pagedSubs.map((s) => {
                    const eff = s.effective_status || s.status;
                    const seatPct = s.seat_limit ? Math.min(100, Math.round(((s.used_seats || 0) / s.seat_limit) * 100)) : 0;
                    const endDisplay = s.status === 'trialing' && s.trial_ends_on ? s.trial_ends_on : s.ends_on;
                    return (
                      <tr key={s.id || s.company_id}>
                        <td>
                          <Link to={`/saas/subscriptions/${s.company_id}`} style={{ fontWeight: 600, color: 'var(--saas-ink)' }}>
                            {s.company_name}
                          </Link>
                          <div className="muted-cell">
                            {s.company_domain || s.company_slug}
                            {s.discount_code && <> &bull; Promo <code>{s.discount_code}</code></>}
                          </div>
                        </td>
                        <td>
                          <strong>{s.plan_name}</strong>
                          <div className="muted-cell">
                            {s.is_custom_pricing && !s.custom_price_inr
                              ? (s.custom_pricing_label || 'Custom INR')
                              : `${formatINR(s.renewal_amount_inr || 0)} / ${s.billing_cycle === 'yearly' ? 'yr' : 'mo'}`}
                          </div>
                        </td>
                        <td>
                          <span className="badge-pill status-open" style={{ textTransform: 'capitalize' }}>
                            {s.billing_cycle || 'monthly'}
                          </span>
                          <div className="muted-cell">Started {s.starts_on || '-'}</div>
                        </td>
                        <td>
                          <span className={`badge-pill ${STATUS_BADGE[eff] || 'status-pending'}`}>
                            {eff === 'trialing' ? 'Trial' : eff === 'canceled' ? 'Cancelled' : eff.replace('_', ' ')}
                          </span>
                          <div className="muted-cell" style={{ marginTop: 3 }}>
                            {endDisplay ? `Ends ${endDisplay}` : 'Ongoing'}
                            {s.days_to_expiry !== null && s.days_to_expiry !== undefined && (
                              <span style={{ color: s.days_to_expiry < 0 ? '#dc2626' : s.is_expiring_soon ? '#d97706' : 'inherit' }}>
                                {' '}({s.days_to_expiry < 0 ? `${Math.abs(s.days_to_expiry)}d overdue` : `${s.days_to_expiry}d left`})
                              </span>
                            )}
                          </div>
                        </td>
                        <td>
                          <span className={`badge-pill ${PAY_BADGE[s.latest_payment_status] || 'status-closed'}`}>
                            {s.latest_payment_status === 'none' ? 'No Invoices' : s.latest_payment_status}
                          </span>
                          <div className="muted-cell">
                            Paid {formatINR(s.paid_revenue_inr || 0)}
                            {Number(s.outstanding_inr) > 0 && ` · Due ${formatINR(s.outstanding_inr)}`}
                          </div>
                        </td>
                        <td style={{ minWidth: 165 }}>
                          <div style={{ fontSize: 11.5, display: 'flex', justifyContent: 'space-between' }}>
                            <span>Seats {s.used_seats}/{s.seat_limit}</span>
                            <span>{seatPct}%</span>
                          </div>
                          <div className="sub-progress-track">
                            <div
                              className={`sub-progress-fill ${seatPct >= 90 ? 'danger' : seatPct >= 70 ? 'warn' : ''}`}
                              style={{ width: `${seatPct}%` }}
                            />
                          </div>
                          <div className="muted-cell">
                            Tickets {s.used_tickets}/{s.ticket_limit} &bull; AI {s.used_ai_calls ?? 0}/{s.ai_chatbot_limit ?? 500}
                          </div>
                        </td>
                        <td>
                          <div className="action-inline">
                            <Link to={`/saas/subscriptions/${s.company_id}`} className="btn-secondary btn-sm">
                              Details <ExternalLink size={12} />
                            </Link>
                            <button type="button" className="btn-secondary btn-sm" onClick={() => openAssignModal(s)}>
                              Plan
                            </button>
                            <button
                              type="button"
                              className="btn-secondary btn-sm"
                              onClick={() => setRenewModal({
                                company_id: s.company_id,
                                company_name: s.company_name,
                                days: s.billing_cycle === 'yearly' ? 365 : 30,
                                ends_on: '',
                                record_invoice: false,
                              })}
                            >
                              Renew
                            </button>
                            {s.status === 'trialing' ? (
                              <button
                                type="button"
                                className="btn-primary btn-sm"
                                onClick={() => setTrialModal({
                                  mode: 'convert_trial',
                                  company_id: s.company_id,
                                  company_name: s.company_name,
                                  plan_id: s.plan_id,
                                  days: 14,
                                  billing_cycle: s.billing_cycle || 'monthly',
                                  discount_code: s.discount_code || '',
                                  custom_price_inr: s.custom_price_inr ?? '',
                                  record_invoice: true,
                                })}
                              >
                                Convert
                              </button>
                            ) : s.status !== 'canceled' && (
                              <button
                                type="button"
                                className="btn-danger-sm"
                                onClick={() => setCancelModal({
                                  company_id: s.company_id,
                                  company_name: s.company_name,
                                  reason: '',
                                  immediate: true,
                                  effective_date: new Date().toISOString().slice(0, 10),
                                })}
                              >
                                Cancel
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
            {filteredSubs.length > pageSize && (
              <div className="pagination-bar">
                <span className="muted-cell">
                  Showing {(page - 1) * pageSize + 1}–{Math.min(page * pageSize, filteredSubs.length)} of {filteredSubs.length}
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

      {/* TAB 2: EXPIRING & TRIALS */}
      {tab === 'trials' && (
        <section className="card saas-table-card">
          <div className="panel-head" style={{ padding: '14px 18px', borderBottom: '1px solid var(--saas-border)' }}>
            <div>
              <h2 className="panel-title">Trial Lifecycle &amp; Expiring Subscriptions</h2>
              <p className="muted-cell">Manage free trials (start, extend, expire, convert to paid) and dispatch renewal reminders.</p>
            </div>
          </div>
          <div className="table-responsive">
            <table className="data-table">
              <thead>
                <tr>
                  <th>Organization</th>
                  <th>Plan</th>
                  <th>Status</th>
                  <th>Target End Date</th>
                  <th>Countdown</th>
                  <th>Actions</th>
                </tr>
              </thead>
              <tbody>
                {expiringList.length === 0 && (
                  <tr><td colSpan={6} className="empty-cell">No active trials, expiring subscriptions, or expired terms found.</td></tr>
                )}
                {expiringList.map((s) => (
                  <tr key={s.company_id}>
                    <td>
                      <Link to={`/saas/subscriptions/${s.company_id}`} style={{ fontWeight: 600 }}>{s.company_name}</Link>
                    </td>
                    <td>{s.plan_name}</td>
                    <td>
                      <span className={`badge-pill ${STATUS_BADGE[s.effective_status] || 'status-pending'}`}>
                        {s.effective_status}
                      </span>
                    </td>
                    <td>{s.status === 'trialing' && s.trial_ends_on ? s.trial_ends_on : (s.ends_on || '-')}</td>
                    <td>
                      {s.days_to_expiry === null || s.days_to_expiry === undefined ? 'Ongoing' : (
                        <strong style={{ color: s.days_to_expiry < 0 ? '#dc2626' : '#d97706' }}>
                          {s.days_to_expiry < 0 ? `Expired ${Math.abs(s.days_to_expiry)}d ago` : `${s.days_to_expiry} day(s) left`}
                        </strong>
                      )}
                    </td>
                    <td>
                      <div className="action-inline">
                        <button
                          type="button"
                          className="btn-secondary btn-sm"
                          onClick={() => setConfirmState({
                            title: 'Send Renewal Reminder',
                            message: `Send an expiry/renewal notification to ${s.company_name}?`,
                            confirmLabel: 'Send Reminder',
                            danger: false,
                            onConfirm: () => runAction(s.company_id, { action: 'send_reminder' }, () => setConfirmState(null)),
                          })}
                        >
                          <Bell size={12} /> Send Reminder
                        </button>
                        {s.status === 'trialing' ? (
                          <>
                            <button
                              type="button"
                              className="btn-secondary btn-sm"
                              onClick={() => setTrialModal({
                                mode: 'extend_trial',
                                company_id: s.company_id,
                                company_name: s.company_name,
                                plan_id: s.plan_id,
                                days: 7,
                                billing_cycle: s.billing_cycle || 'monthly',
                                discount_code: '',
                                custom_price_inr: '',
                                record_invoice: true,
                              })}
                            >
                              + Extend Trial
                            </button>
                            <button
                              type="button"
                              className="btn-primary btn-sm"
                              onClick={() => setTrialModal({
                                mode: 'convert_trial',
                                company_id: s.company_id,
                                company_name: s.company_name,
                                plan_id: s.plan_id,
                                days: 14,
                                billing_cycle: s.billing_cycle || 'monthly',
                                discount_code: '',
                                custom_price_inr: '',
                                record_invoice: true,
                              })}
                            >
                              Convert to Paid
                            </button>
                            <button
                              type="button"
                              className="btn-danger-sm"
                              onClick={() => setConfirmState({
                                title: 'Expire Trial Immediately',
                                message: `Mark ${s.company_name}'s trial as expired right now?`,
                                confirmLabel: 'Expire Trial',
                                danger: true,
                                onConfirm: () => runAction(s.company_id, { action: 'expire_trial' }, () => setConfirmState(null)),
                              })}
                            >
                              Expire
                            </button>
                          </>
                        ) : (
                          <>
                            <button
                              type="button"
                              className="btn-primary btn-sm"
                              onClick={() => setRenewModal({
                                company_id: s.company_id,
                                company_name: s.company_name,
                                days: s.billing_cycle === 'yearly' ? 365 : 30,
                                ends_on: '',
                                record_invoice: true,
                              })}
                            >
                              Renew Term
                            </button>
                            <button
                              type="button"
                              className="btn-secondary btn-sm"
                              onClick={() => setTrialModal({
                                mode: 'start_trial',
                                company_id: s.company_id,
                                company_name: s.company_name,
                                plan_id: s.plan_id,
                                days: 14,
                                billing_cycle: 'monthly',
                                discount_code: '',
                                custom_price_inr: '',
                                record_invoice: false,
                              })}
                            >
                              Start Trial
                            </button>
                          </>
                        )}
                      </div>
                    </td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        </section>
      )}

      {/* TAB 3: SUBSCRIPTION HISTORY */}
      {tab === 'history' && (
        <section className="card saas-table-card">
          <div className="panel-head" style={{ padding: '14px 18px', borderBottom: '1px solid var(--saas-border)', display: 'flex', justifyContent: 'space-between', flexWrap: 'wrap', gap: 12 }}>
            <div>
              <h2 className="panel-title">Subscription Change &amp; Lifecycle History</h2>
              <p className="muted-cell">Complete audit trail of assignments, upgrades, downgrades, renewals, trials, and cancellations.</p>
            </div>
            <div className="input-icon-wrap" style={{ minWidth: 240 }}>
              <Search size={14} />
              <input
                className="form-control"
                placeholder="Filter organization, event, actor..."
                value={historySearch}
                onChange={(e) => setHistorySearch(e.target.value)}
              />
            </div>
          </div>
          <div className="table-responsive">
            <table className="data-table">
              <thead>
                <tr>
                  <th>Date</th>
                  <th>Organization</th>
                  <th>Event</th>
                  <th>Plan / Transition</th>
                  <th>Amount (INR)</th>
                  <th>Details &amp; Reason</th>
                  <th>Changed By</th>
                </tr>
              </thead>
              <tbody>
                {filteredHistory.length === 0 && (
                  <tr><td colSpan={7} className="empty-cell">No subscription lifecycle changes recorded yet.</td></tr>
                )}
                {filteredHistory.map((h) => (
                  <tr key={h.id}>
                    <td>{formatDateTime(h.created_at)}</td>
                    <td>
                      <Link to={`/saas/subscriptions/${h.company_id}`} style={{ fontWeight: 600 }}>{h.company_name}</Link>
                    </td>
                    <td><span className="badge-pill status-progress">{(h.event_type || '').replace(/_/g, ' ')}</span></td>
                    <td>
                      {h.previous_plan_name && h.new_plan_name && h.previous_plan_name !== h.new_plan_name
                        ? `${h.previous_plan_name} → ${h.new_plan_name}`
                        : (h.plan_name || h.new_plan_name || '-')}
                      {h.new_status && <div className="muted-cell">Status: {h.new_status}</div>}
                    </td>
                    <td>{h.amount_inr != null ? formatINR(h.amount_inr) : '-'}</td>
                    <td style={{ maxWidth: 320 }}>
                      <div>{h.details || '-'}</div>
                      {h.reason && <div className="muted-cell">Reason: {h.reason}</div>}
                    </td>
                    <td>{h.changed_by || 'Super Admin'}</td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        </section>
      )}

      {/* TAB 4: ORGANIZATION SUBSCRIPTION REPORTS */}
      {tab === 'reports' && (
        <>
          <div className="stats-grid" style={{ marginBottom: 16 }}>
            <div className="stat-card">
              <span className="stat-label">Collected Paid Revenue</span>
              <span className="stat-value" style={{ color: '#16a34a' }}>{formatINR(overview.total_collected_inr || 0)}</span>
              <span className="stat-note">Verified INR invoices paid</span>
            </div>
            <div className="stat-card">
              <span className="stat-label">Pending / Overdue Dues</span>
              <span className="stat-value" style={{ color: '#d97706' }}>{formatINR(overview.total_outstanding_inr || 0)}</span>
              <span className="stat-note">Open &amp; overdue invoices</span>
            </div>
            <div className="stat-card">
              <span className="stat-label">Estimated Monthly Recurring (MRR)</span>
              <span className="stat-value" style={{ color: '#2563eb' }}>{formatINR(overview.estimated_mrr_inr || 0)}</span>
              <span className="stat-note">Active paid subscriptions</span>
            </div>
          </div>

          <div className="saas-grid-2" style={{ marginBottom: 16 }}>
            <section className="card panel">
              <h2 className="panel-title" style={{ marginBottom: 12 }}>Subscription Status Distribution</h2>
              <ChartBox type="bar" data={statusChartData} height={240} />
            </section>
            <section className="card panel">
              <h2 className="panel-title" style={{ marginBottom: 12 }}>Plan Revenue vs Estimated MRR (INR)</h2>
              <ChartBox type="bar" data={planChartData} height={240} />
            </section>
          </div>

          <section className="card saas-table-card">
            <div className="panel-head" style={{ padding: '14px 18px', borderBottom: '1px solid var(--saas-border)', display: 'flex', justifyContent: 'space-between', flexWrap: 'wrap', gap: 10 }}>
              <div>
                <h2 className="panel-title">Organization-Wise Subscription &amp; Revenue Report</h2>
                <p className="muted-cell">Quota consumption, term status, and INR billing totals per organization.</p>
              </div>
              <div className="action-inline">
                <a href="/saas/export/companies" className="btn-secondary btn-sm"><Download size={13} /> Export Orgs CSV</a>
                <a href="/saas/export/billing" className="btn-primary btn-sm"><Download size={13} /> Export Billing CSV</a>
              </div>
            </div>
            <div className="table-responsive">
              <table className="data-table">
                <thead>
                  <tr>
                    <th>Organization</th>
                    <th>Plan &amp; Cycle</th>
                    <th>Status</th>
                    <th>Seats / Tickets</th>
                    <th>AI Calls</th>
                    <th>Renewal Rate</th>
                    <th>Collected INR</th>
                    <th>Outstanding INR</th>
                  </tr>
                </thead>
                <tbody>
                  {orgReports.length === 0 && (
                    <tr><td colSpan={8} className="empty-cell">No organization report rows available.</td></tr>
                  )}
                  {orgReports.map((r) => (
                    <tr key={r.company_id}>
                      <td><Link to={`/saas/subscriptions/${r.company_id}`} style={{ fontWeight: 600 }}>{r.company_name}</Link></td>
                      <td>{r.plan_name} <span className="muted-cell">({r.billing_cycle})</span></td>
                      <td><span className={`badge-pill ${STATUS_BADGE[r.effective_status] || 'status-pending'}`}>{r.effective_status}</span></td>
                      <td>{r.used_seats}/{r.seat_limit} seats &bull; {r.used_tickets}/{r.ticket_limit} tix</td>
                      <td>{r.used_ai_calls}/{r.ai_chatbot_limit}</td>
                      <td>{formatINR(r.renewal_amount_inr)}</td>
                      <td style={{ color: '#16a34a', fontWeight: 600 }}>{formatINR(r.paid_revenue_inr)}</td>
                      <td style={{ color: Number(r.outstanding_inr) > 0 ? '#d97706' : 'inherit' }}>{formatINR(r.outstanding_inr)}</td>
                    </tr>
                  ))}
                </tbody>
              </table>
            </div>
          </section>
        </>
      )}

      {/* MODAL: ASSIGN / UPGRADE / DOWNGRADE PLAN */}
      {planModal && (
        <div className="saas-modal-backdrop show" role="dialog" aria-modal="true" onClick={(e) => { if (e.target === e.currentTarget && !busy) setPlanModal(null); }}>
          <div className="saas-modal-card" style={{ maxWidth: 520 }}>
            <h3 style={{ marginBottom: 6, fontSize: 17, fontWeight: 700 }}>
              {planModal.mode === 'assign' ? 'Assign Subscription Plan' : `Change Plan · ${planModal.company_name}`}
            </h3>
            <p className="muted-cell" style={{ marginBottom: 14 }}>
              Updates organization feature access, enforces plan limits, and logs subscription history.
            </p>
            <div style={{ display: 'grid', gap: 12 }}>
              {planModal.mode === 'assign' && (
                <div>
                  <label className="form-label">Organization</label>
                  <select
                    className="form-control"
                    value={planModal.company_id}
                    onChange={(e) => setPlanModal({ ...planModal, company_id: e.target.value })}
                  >
                    <option value="">Select organization...</option>
                    {(unassigned.length > 0 ? unassigned : (data?.companies || [])).map((c) => (
                      <option key={c.id} value={c.id}>{c.name}</option>
                    ))}
                  </select>
                </div>
              )}
              <div style={{ display: 'grid', gridTemplateColumns: '1fr 1fr', gap: 10 }}>
                <div>
                  <label className="form-label">Target Plan</label>
                  <select
                    className="form-control"
                    value={planModal.plan_id}
                    onChange={(e) => setPlanModal({ ...planModal, plan_id: e.target.value })}
                  >
                    {plans.filter((p) => p.is_active || String(p.id) === String(planModal.plan_id)).map((p) => (
                      <option key={p.id} value={p.id}>
                        {p.name} ({p.is_custom_pricing ? 'Custom' : `${formatINR(p.price)}/mo`})
                      </option>
                    ))}
                  </select>
                </div>
                <div>
                  <label className="form-label">Billing Cycle</label>
                  <select
                    className="form-control"
                    value={planModal.billing_cycle}
                    onChange={(e) => setPlanModal({ ...planModal, billing_cycle: e.target.value })}
                  >
                    <option value="monthly">Monthly (INR)</option>
                    <option value="yearly">Yearly (INR)</option>
                  </select>
                </div>
              </div>
              <div style={{ display: 'grid', gridTemplateColumns: '1fr 1fr', gap: 10 }}>
                <div>
                  <label className="form-label">Initial / Target Status</label>
                  <select
                    className="form-control"
                    value={planModal.status}
                    onChange={(e) => setPlanModal({ ...planModal, status: e.target.value })}
                  >
                    <option value="active">Active (Paid)</option>
                    <option value="trialing">Free Trial</option>
                    <option value="past_due">Pending / Past Due</option>
                  </select>
                </div>
                <div>
                  <label className="form-label">Promo Discount Code</label>
                  <select
                    className="form-control"
                    value={planModal.discount_code}
                    onChange={(e) => setPlanModal({ ...planModal, discount_code: e.target.value })}
                  >
                    <option value="">None</option>
                    {discounts.map((d) => (
                      <option key={d.id} value={d.code}>
                        {d.code} ({d.discount_type === 'percent' ? `${d.discount_value}% off` : `${formatINR(d.discount_value)} off`})
                      </option>
                    ))}
                  </select>
                </div>
              </div>
              {selectedModalPlan?.is_custom_pricing ? (
                <div>
                  <label className="form-label">Custom Enterprise Quote (INR)</label>
                  <input
                    type="number"
                    min="0"
                    className="form-control"
                    placeholder="e.g. 15000"
                    value={planModal.custom_price_inr}
                    onChange={(e) => setPlanModal({ ...planModal, custom_price_inr: e.target.value })}
                  />
                </div>
              ) : null}
              <div>
                <label className="form-label">Change Note / Reason (optional)</label>
                <input
                  className="form-control"
                  placeholder="e.g. Annual upgrade approved by account lead"
                  value={planModal.reason}
                  onChange={(e) => setPlanModal({ ...planModal, reason: e.target.value })}
                />
              </div>
              <label style={{ display: 'flex', alignItems: 'center', gap: 8, fontSize: 12.5 }}>
                <input
                  type="checkbox"
                  checked={planModal.record_invoice}
                  onChange={(e) => setPlanModal({ ...planModal, record_invoice: e.target.checked })}
                />
                Generate pending INR invoice automatically
              </label>
              <label style={{ display: 'flex', alignItems: 'center', gap: 8, fontSize: 12.5 }}>
                <input
                  type="checkbox"
                  checked={planModal.force_downgrade}
                  onChange={(e) => setPlanModal({ ...planModal, force_downgrade: e.target.checked })}
                />
                Override downgrade usage limit check (admin override)
              </label>
            </div>
            <div style={{ display: 'flex', justifyContent: 'flex-end', gap: 8, marginTop: 18 }}>
              <button type="button" className="btn-secondary" disabled={busy} onClick={() => setPlanModal(null)}>Cancel</button>
              <button
                type="button"
                className="btn-primary"
                disabled={busy || !planModal.company_id || !planModal.plan_id}
                onClick={() => runAction(planModal.company_id, {
                  action: planModal.mode === 'assign' ? 'assign_plan' : 'change_plan',
                  plan_id: planModal.plan_id,
                  billing_cycle: planModal.billing_cycle,
                  status: planModal.status,
                  discount_code: planModal.discount_code || undefined,
                  custom_price_inr: planModal.custom_price_inr || undefined,
                  record_invoice: planModal.record_invoice,
                  force_downgrade: planModal.force_downgrade,
                  reason: planModal.reason || undefined,
                }, () => setPlanModal(null))}
              >
                {busy ? 'Saving...' : 'Save Subscription'}
              </button>
            </div>
          </div>
        </div>
      )}

      {/* MODAL: RENEW SUBSCRIPTION */}
      {renewModal && (
        <div className="saas-modal-backdrop show" role="dialog" aria-modal="true" onClick={(e) => { if (e.target === e.currentTarget && !busy) setRenewModal(null); }}>
          <div className="saas-modal-card" style={{ maxWidth: 440 }}>
            <h3 style={{ marginBottom: 6, fontSize: 17, fontWeight: 700 }}>Renew Subscription · {renewModal.company_name}</h3>
            <p className="muted-cell" style={{ marginBottom: 14 }}>Extend term duration or pick a specific expiry date.</p>
            <div style={{ display: 'grid', gap: 12 }}>
              <div>
                <label className="form-label">Extension Term (Days)</label>
                <div className="action-inline" style={{ marginBottom: 6 }}>
                  {[30, 90, 365].map((d) => (
                    <button
                      key={d}
                      type="button"
                      className={Number(renewModal.days) === d && !renewModal.ends_on ? 'btn-primary btn-sm' : 'btn-secondary btn-sm'}
                      onClick={() => setRenewModal({ ...renewModal, days: d, ends_on: '' })}
                    >
                      +{d} Days
                    </button>
                  ))}
                </div>
                <input
                  type="number"
                  min="1"
                  className="form-control"
                  value={renewModal.days}
                  onChange={(e) => setRenewModal({ ...renewModal, days: e.target.value, ends_on: '' })}
                />
              </div>
              <div>
                <label className="form-label">Or Set Exact Expiry Date</label>
                <input
                  type="date"
                  className="form-control"
                  value={renewModal.ends_on}
                  onChange={(e) => setRenewModal({ ...renewModal, ends_on: e.target.value })}
                />
              </div>
              <label style={{ display: 'flex', alignItems: 'center', gap: 8, fontSize: 12.5 }}>
                <input
                  type="checkbox"
                  checked={renewModal.record_invoice}
                  onChange={(e) => setRenewModal({ ...renewModal, record_invoice: e.target.checked })}
                />
                Create pending INR renewal invoice
              </label>
            </div>
            <div style={{ display: 'flex', justifyContent: 'flex-end', gap: 8, marginTop: 18 }}>
              <button type="button" className="btn-secondary" disabled={busy} onClick={() => setRenewModal(null)}>Cancel</button>
              <button
                type="button"
                className="btn-primary"
                disabled={busy}
                onClick={() => runAction(renewModal.company_id, {
                  action: 'renew',
                  days: renewModal.ends_on ? undefined : renewModal.days,
                  ends_on: renewModal.ends_on || undefined,
                  record_invoice: renewModal.record_invoice,
                }, () => setRenewModal(null))}
              >
                {busy ? 'Renewing...' : 'Confirm Renewal'}
              </button>
            </div>
          </div>
        </div>
      )}

      {/* MODAL: CANCEL SUBSCRIPTION */}
      {cancelModal && (
        <div className="saas-modal-backdrop show" role="dialog" aria-modal="true" onClick={(e) => { if (e.target === e.currentTarget && !busy) setCancelModal(null); }}>
          <div className="saas-modal-card" style={{ maxWidth: 460 }}>
            <h3 style={{ marginBottom: 6, fontSize: 17, fontWeight: 700, color: '#dc2626' }}>
              Cancel Subscription · {cancelModal.company_name}
            </h3>
            <p className="muted-cell" style={{ marginBottom: 14 }}>
              Historical invoices and audit records are preserved. Provide a reason and effective cancellation date.
            </p>
            <div style={{ display: 'grid', gap: 12 }}>
              <div>
                <label className="form-label">Cancellation Reason *</label>
                <textarea
                  className="form-control"
                  rows={3}
                  placeholder="e.g. Organization requested downgrade / contract ended"
                  value={cancelModal.reason}
                  onChange={(e) => setCancelModal({ ...cancelModal, reason: e.target.value })}
                />
              </div>
              <label style={{ display: 'flex', alignItems: 'center', gap: 8, fontSize: 12.5 }}>
                <input
                  type="checkbox"
                  checked={cancelModal.immediate}
                  onChange={(e) => setCancelModal({ ...cancelModal, immediate: e.target.checked })}
                />
                Cancel immediately (effective today)
              </label>
              {!cancelModal.immediate && (
                <div>
                  <label className="form-label">Effective Cancellation Date</label>
                  <input
                    type="date"
                    className="form-control"
                    value={cancelModal.effective_date}
                    onChange={(e) => setCancelModal({ ...cancelModal, effective_date: e.target.value })}
                  />
                </div>
              )}
            </div>
            <div style={{ display: 'flex', justifyContent: 'flex-end', gap: 8, marginTop: 18 }}>
              <button type="button" className="btn-secondary" disabled={busy} onClick={() => setCancelModal(null)}>Back</button>
              <button
                type="button"
                className="btn-danger"
                disabled={busy || !cancelModal.reason.trim()}
                onClick={() => runAction(cancelModal.company_id, {
                  action: 'cancel',
                  reason: cancelModal.reason,
                  immediate: cancelModal.immediate,
                  effective_date: cancelModal.immediate ? undefined : cancelModal.effective_date,
                }, () => setCancelModal(null))}
              >
                {busy ? 'Cancelling...' : 'Confirm Cancellation'}
              </button>
            </div>
          </div>
        </div>
      )}

      {/* MODAL: TRIAL MANAGEMENT */}
      {trialModal && (
        <div className="saas-modal-backdrop show" role="dialog" aria-modal="true" onClick={(e) => { if (e.target === e.currentTarget && !busy) setTrialModal(null); }}>
          <div className="saas-modal-card" style={{ maxWidth: 460 }}>
            <h3 style={{ marginBottom: 6, fontSize: 17, fontWeight: 700 }}>
              {trialModal.mode === 'start_trial' && `Start Free Trial · ${trialModal.company_name}`}
              {trialModal.mode === 'extend_trial' && `Extend Free Trial · ${trialModal.company_name}`}
              {trialModal.mode === 'convert_trial' && `Convert Trial to Paid · ${trialModal.company_name}`}
            </h3>
            <div style={{ display: 'grid', gap: 12, marginTop: 12 }}>
              {(trialModal.mode === 'start_trial' || trialModal.mode === 'convert_trial') && (
                <div>
                  <label className="form-label">Plan</label>
                  <select
                    className="form-control"
                    value={trialModal.plan_id}
                    onChange={(e) => setTrialModal({ ...trialModal, plan_id: e.target.value })}
                  >
                    {plans.filter((p) => p.is_active && (trialModal.mode !== 'start_trial' || p.trial_eligible)).map((p) => (
                      <option key={p.id} value={p.id}>{p.name}</option>
                    ))}
                  </select>
                </div>
              )}
              {(trialModal.mode === 'start_trial' || trialModal.mode === 'extend_trial') && (
                <div>
                  <label className="form-label">{trialModal.mode === 'start_trial' ? 'Trial Duration (Days)' : 'Additional Trial Days'}</label>
                  <input
                    type="number"
                    min="1"
                    className="form-control"
                    value={trialModal.days}
                    onChange={(e) => setTrialModal({ ...trialModal, days: e.target.value })}
                  />
                </div>
              )}
              {trialModal.mode === 'convert_trial' && (
                <>
                  <div>
                    <label className="form-label">Billing Cycle</label>
                    <select
                      className="form-control"
                      value={trialModal.billing_cycle}
                      onChange={(e) => setTrialModal({ ...trialModal, billing_cycle: e.target.value })}
                    >
                      <option value="monthly">Monthly</option>
                      <option value="yearly">Yearly</option>
                    </select>
                  </div>
                  <div>
                    <label className="form-label">Promo Discount Code (optional)</label>
                    <select
                      className="form-control"
                      value={trialModal.discount_code}
                      onChange={(e) => setTrialModal({ ...trialModal, discount_code: e.target.value })}
                    >
                      <option value="">None</option>
                      {discounts.map((d) => (
                        <option key={d.id} value={d.code}>{d.code} — {d.name}</option>
                      ))}
                    </select>
                  </div>
                  <label style={{ display: 'flex', alignItems: 'center', gap: 8, fontSize: 12.5 }}>
                    <input
                      type="checkbox"
                      checked={trialModal.record_invoice}
                      onChange={(e) => setTrialModal({ ...trialModal, record_invoice: e.target.checked })}
                    />
                    Generate pending INR invoice on conversion
                  </label>
                </>
              )}
            </div>
            <div style={{ display: 'flex', justifyContent: 'flex-end', gap: 8, marginTop: 18 }}>
              <button type="button" className="btn-secondary" disabled={busy} onClick={() => setTrialModal(null)}>Cancel</button>
              <button
                type="button"
                className="btn-primary"
                disabled={busy}
                onClick={() => runAction(trialModal.company_id, {
                  action: trialModal.mode,
                  plan_id: trialModal.plan_id,
                  days: trialModal.days,
                  billing_cycle: trialModal.billing_cycle,
                  discount_code: trialModal.discount_code || undefined,
                  record_invoice: trialModal.record_invoice,
                }, () => setTrialModal(null))}
              >
                {busy ? 'Processing...' : 'Confirm'}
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

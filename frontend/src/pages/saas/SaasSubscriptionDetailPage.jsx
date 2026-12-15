import React, { useCallback, useEffect, useState } from 'react';
import { Link, useParams } from 'react-router-dom';
import {
  ArrowLeft,
  Bell,
  Calendar,
  CheckCircle2,
  Clock,
  CreditCard,
  History,
  RefreshCw,
  ShieldAlert,
  TrendingUp,
  XCircle,
} from 'lucide-react';
import { apiGet, apiPost } from '../../api/client';
import { useAuth } from '../../context/AuthContext';
import SaasLayout from '../../components/SaasLayout';
import ConfirmModal from '../../components/ConfirmModal';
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
};

export default function SaasSubscriptionDetailPage() {
  const { companyId } = useParams();
  const { addToast } = useAuth();
  const [data, setData] = useState(null);
  const [loading, setLoading] = useState(true);
  const [busy, setBusy] = useState(false);

  const [planModal, setPlanModal] = useState(null);
  const [renewModal, setRenewModal] = useState(null);
  const [cancelModal, setCancelModal] = useState(null);
  const [trialDays, setTrialDays] = useState(7);
  const [confirmState, setConfirmState] = useState(null);

  const loadDetail = useCallback(() => {
    setLoading(true);
    apiGet(`/api/saas/subscriptions/${companyId}`)
      .then((res) => setData(res))
      .catch((e) => addToast(e.message, 'error'))
      .finally(() => setLoading(false));
  }, [companyId, addToast]);

  useEffect(() => {
    loadDetail();
  }, [loadDetail]);

  const runAction = async (payload, onDone) => {
    setBusy(true);
    try {
      const res = await apiPost(`/api/saas/subscriptions/${companyId}/action`, payload);
      addToast(res.message || 'Subscription updated.', 'success');
      if (onDone) onDone();
      loadDetail();
    } catch (err) {
      addToast(err.message, 'error');
    } finally {
      setBusy(false);
    }
  };

  const company = data?.company;
  const sub = data?.subscription;
  const plan = data?.plan;
  const usageMetrics = data?.usage_metrics || [];
  const billingRecords = data?.billing_records || [];
  const history = data?.history || [];
  const plans = data?.plans || [];
  const discounts = data?.discounts || [];

  const effStatus = sub?.effective_status || sub?.status || 'none';

  return (
    <SaasLayout breadcrumb={company ? `Subscriptions / ${company.name}` : 'Subscription Detail'}>
      <div className="page-header">
        <div>
          <p className="eyebrow">Organization Subscription Detail</p>
          <h1 className="page-title">{company ? company.name : `Organization #${companyId}`}</h1>
          <p className="page-subtitle">
            {company?.domain || company?.slug || 'Manage subscription plan, INR billing history, usage allowances, and lifecycle timeline.'}
          </p>
        </div>
        <div className="page-actions">
          <Link to="/saas/subscriptions" className="btn-secondary"><ArrowLeft size={14} /> All Subscriptions</Link>
          {sub && (
            <>
              <button
                type="button"
                className="btn-secondary"
                onClick={() => setConfirmState({
                  title: 'Send Renewal & Expiry Reminder',
                  message: `Dispatch a subscription notification alert to ${company?.name}?`,
                  confirmLabel: 'Send Reminder',
                  danger: false,
                  onConfirm: () => runAction({ action: 'send_reminder' }, () => setConfirmState(null)),
                })}
              >
                <Bell size={14} /> Send Reminder
              </button>
              <button
                type="button"
                className="btn-secondary"
                onClick={() => setRenewModal({ days: sub.billing_cycle === 'yearly' ? 365 : 30, ends_on: '', record_invoice: false })}
              >
                <RefreshCw size={14} /> Renew
              </button>
              <button
                type="button"
                className="btn-primary"
                onClick={() => setPlanModal({
                  plan_id: sub.plan_id,
                  billing_cycle: sub.billing_cycle || 'monthly',
                  status: ['active', 'trialing', 'past_due'].includes(sub.status) ? sub.status : 'active',
                  discount_code: sub.discount_code || '',
                  custom_price_inr: sub.custom_price_inr ?? '',
                  record_invoice: true,
                  force_downgrade: false,
                  reason: '',
                })}
              >
                <TrendingUp size={14} /> Upgrade / Change Plan
              </button>
            </>
          )}
        </div>
      </div>

      {loading && <section className="card panel">Loading subscription details...</section>}

      {!loading && company && !sub && (
        <section className="card panel" style={{ textAlign: 'center', padding: 32 }}>
          <h2 className="panel-title">No Subscription Assigned</h2>
          <p className="muted-cell" style={{ margin: '8px 0 16px' }}>
            {company.name} does not have an active or historical subscription record yet.
          </p>
          <button
            type="button"
            className="btn-primary"
            onClick={() => setPlanModal({
              plan_id: plans.find((p) => p.is_active && p.code !== 'legacy')?.id || plans[0]?.id || '',
              billing_cycle: 'monthly',
              status: 'active',
              discount_code: '',
              custom_price_inr: '',
              record_invoice: true,
              force_downgrade: false,
              reason: 'Initial plan assignment',
            })}
          >
            Assign Plan Now
          </button>
        </section>
      )}

      {!loading && sub && (
        <>
          {/* Summary KPI Grid */}
          <div className="stats-grid" style={{ marginBottom: 16 }}>
            <div className="stat-card">
              <span className="stat-label">Selected Plan</span>
              <span className="stat-value" style={{ fontSize: 20 }}>{sub.plan_name}</span>
              <span className="stat-note">
                {plan?.is_custom_pricing && !sub.custom_price_inr
                  ? (plan.custom_pricing_label || 'Custom INR Quote')
                  : `${formatINR(sub.renewal_amount_inr || 0)} / ${sub.billing_cycle === 'yearly' ? 'year' : 'month'}`}
              </span>
            </div>
            <div className="stat-card">
              <span className="stat-label">Subscription Status</span>
              <span style={{ marginTop: 4 }}>
                <span className={`badge-pill ${STATUS_BADGE[effStatus] || 'status-pending'}`} style={{ fontSize: 13 }}>
                  {effStatus === 'trialing' ? 'Trial' : effStatus === 'canceled' ? 'Cancelled' : effStatus.replace('_', ' ')}
                </span>
              </span>
              <span className="stat-note" style={{ marginTop: 6 }}>
                {sub.days_to_expiry !== null && sub.days_to_expiry !== undefined
                  ? (sub.days_to_expiry < 0 ? `Expired ${Math.abs(sub.days_to_expiry)} day(s) ago` : `${sub.days_to_expiry} day(s) remaining`)
                  : 'Ongoing term'}
              </span>
            </div>
            <div className="stat-card">
              <span className="stat-label">Collected INR</span>
              <span className="stat-value" style={{ color: '#16a34a' }}>{formatINR(sub.paid_revenue_inr || 0)}</span>
              <span className="stat-note">Latest: {sub.latest_payment_status === 'none' ? 'No invoices' : sub.latest_payment_status}</span>
            </div>
            <div className="stat-card">
              <span className="stat-label">Outstanding INR</span>
              <span className="stat-value" style={{ color: Number(sub.outstanding_inr) > 0 ? '#d97706' : 'var(--saas-ink)' }}>
                {formatINR(sub.outstanding_inr || 0)}
              </span>
              <span className="stat-note">Pending / overdue balance</span>
            </div>
          </div>

          <div className="saas-grid-2" style={{ marginBottom: 16 }}>
            {/* Subscription Metadata & Quick Lifecycle Controls */}
            <section className="card panel">
              <h2 className="panel-title" style={{ marginBottom: 12 }}>Subscription Terms &amp; Lifecycle Controls</h2>
              <div className="sub-meta-list">
                <div><span>Organization</span><strong>{company.name} ({company.status})</strong></div>
                <div><span>Billing Cycle</span><strong style={{ textTransform: 'capitalize' }}>{sub.billing_cycle || 'monthly'}</strong></div>
                <div><span>Start Date</span><strong>{sub.starts_on || '-'}</strong></div>
                <div><span>Last Renewed</span><strong>{sub.renewed_at || '-'}</strong></div>
                <div><span>Expiry / Renewal Date</span><strong>{sub.ends_on || 'Ongoing'}</strong></div>
                <div><span>Trial Ends On</span><strong>{sub.trial_ends_on || 'N/A'}</strong></div>
                <div><span>Promo Discount</span><strong>{sub.discount_code ? <code>{sub.discount_code}</code> : 'None'}</strong></div>
                {sub.cancellation_reason && (
                  <>
                    <div><span>Cancellation Reason</span><strong style={{ color: '#dc2626' }}>{sub.cancellation_reason}</strong></div>
                    <div><span>Canceled Effective Date</span><strong>{sub.canceled_effective_on || '-'}</strong></div>
                  </>
                )}
              </div>

              <div style={{ borderTop: '1px solid var(--saas-border)', marginTop: 14, paddingTop: 14, display: 'flex', flexWrap: 'wrap', gap: 8 }}>
                {sub.status !== 'active' && (
                  <button type="button" className="btn-primary btn-sm" onClick={() => runAction({ action: 'activate', plan_id: sub.plan_id })}>
                    <CheckCircle2 size={13} /> Activate Subscription
                  </button>
                )}
                {sub.status === 'active' && (
                  <button
                    type="button"
                    className="btn-secondary btn-sm"
                    onClick={() => setConfirmState({
                      title: 'Suspend Organization Subscription',
                      message: `Suspend ${company.name}'s active subscription? Access to paid features will be restricted until reactivated.`,
                      confirmLabel: 'Suspend',
                      danger: true,
                      onConfirm: () => runAction({ action: 'suspend', plan_id: sub.plan_id }, () => setConfirmState(null)),
                    })}
                  >
                    <ShieldAlert size={13} /> Suspend
                  </button>
                )}
                {sub.status === 'trialing' ? (
                  <>
                    <div className="action-inline">
                      <input
                        type="number"
                        min="1"
                        className="form-control"
                        style={{ width: 68, padding: '4px 8px' }}
                        value={trialDays}
                        onChange={(e) => setTrialDays(e.target.value)}
                      />
                      <button
                        type="button"
                        className="btn-secondary btn-sm"
                        onClick={() => runAction({ action: 'extend_trial', days: trialDays })}
                      >
                        + Extend Trial (d)
                      </button>
                    </div>
                    <button
                      type="button"
                      className="btn-primary btn-sm"
                      onClick={() => runAction({ action: 'convert_trial', plan_id: sub.plan_id, billing_cycle: sub.billing_cycle, record_invoice: true })}
                    >
                      Convert Trial to Paid
                    </button>
                    <button
                      type="button"
                      className="btn-danger-sm"
                      onClick={() => setConfirmState({
                        title: 'Expire Trial',
                        message: `Immediately expire the trial for ${company.name}?`,
                        confirmLabel: 'Expire Trial',
                        danger: true,
                        onConfirm: () => runAction({ action: 'expire_trial' }, () => setConfirmState(null)),
                      })}
                    >
                      Expire Trial
                    </button>
                  </>
                ) : (
                  <button
                    type="button"
                    className="btn-secondary btn-sm"
                    onClick={() => runAction({ action: 'start_trial', plan_id: sub.plan_id, days: plan?.trial_days || 14 })}
                  >
                    <Clock size={13} /> Start Trial
                  </button>
                )}
                {sub.status !== 'canceled' && (
                  <button
                    type="button"
                    className="btn-danger-sm"
                    onClick={() => setCancelModal({
                      reason: '',
                      immediate: true,
                      effective_date: new Date().toISOString().slice(0, 10),
                    })}
                  >
                    <XCircle size={13} /> Cancel Subscription
                  </button>
                )}
              </div>
            </section>

            {/* Usage Monitoring vs Plan Limits */}
            <section className="card panel">
              <h2 className="panel-title" style={{ marginBottom: 12 }}>Usage Monitoring vs Plan Allowances</h2>
              <div style={{ display: 'grid', gap: 12 }}>
                {usageMetrics.map((m) => (
                  <div key={m.label}>
                    <div style={{ display: 'flex', justifyContent: 'space-between', fontSize: 12.5, marginBottom: 4 }}>
                      <strong>{m.label}</strong>
                      <span>
                        {m.used === null ? `${m.limit} ${m.unit}` : `${m.used} / ${m.limit} ${m.unit} (${m.percent}%)`}
                      </span>
                    </div>
                    {m.used !== null && (
                      <div className="sub-progress-track">
                        <div
                          className={`sub-progress-fill ${m.percent >= 90 ? 'danger' : m.percent >= 70 ? 'warn' : ''}`}
                          style={{ width: `${m.percent}%` }}
                        />
                      </div>
                    )}
                  </div>
                ))}
              </div>
            </section>
          </div>

          <div className="saas-grid-2">
            {/* Payment & Invoice History */}
            <section className="card saas-table-card">
              <div className="panel-head" style={{ padding: '14px 18px', borderBottom: '1px solid var(--saas-border)', display: 'flex', justifyContent: 'space-between', alignItems: 'center' }}>
                <h2 className="panel-title"><CreditCard size={15} style={{ marginRight: 6, verticalAlign: '-2px' }} />Payment &amp; Invoice History</h2>
                <Link to="/saas/billing" className="btn-secondary btn-sm">Open Billing Ledger</Link>
              </div>
              <div className="table-responsive">
                <table className="data-table">
                  <thead>
                    <tr>
                      <th>Invoice</th>
                      <th>Description</th>
                      <th>Amount (INR)</th>
                      <th>Status</th>
                      <th>Issued / Due</th>
                    </tr>
                  </thead>
                  <tbody>
                    {billingRecords.length === 0 && (
                      <tr><td colSpan={5} className="empty-cell">No invoices recorded for this organization.</td></tr>
                    )}
                    {billingRecords.map((b) => (
                      <tr key={b.id}>
                        <td><Link to={`/saas/invoices/${b.id}`}><strong>INV-{b.id}</strong></Link></td>
                        <td>{b.description || 'Platform Subscription'}</td>
                        <td><strong>{formatINR(b.amount)}</strong></td>
                        <td><span className={`badge-pill ${PAY_BADGE[b.status] || 'status-pending'}`}>{b.status}</span></td>
                        <td>{b.issued_on || '-'}{b.due_on ? <div className="muted-cell">Due {b.due_on}</div> : null}</td>
                      </tr>
                    ))}
                  </tbody>
                </table>
              </div>
            </section>

            {/* Subscription History Timeline */}
            <section className="card panel">
              <h2 className="panel-title" style={{ marginBottom: 14 }}>
                <History size={15} style={{ marginRight: 6, verticalAlign: '-2px' }} />Subscription History Timeline
              </h2>
              {history.length === 0 ? (
                <p className="muted-cell">No subscription lifecycle events recorded yet for this organization.</p>
              ) : (
                <div className="sub-timeline">
                  {history.map((h) => (
                    <div key={h.id} className="sub-timeline-item">
                      <div className="sub-timeline-dot" />
                      <div className="sub-timeline-body">
                        <div style={{ display: 'flex', justifyContent: 'space-between', gap: 8, flexWrap: 'wrap' }}>
                          <strong style={{ textTransform: 'capitalize' }}>{(h.event_type || '').replace(/_/g, ' ')}</strong>
                          <span className="muted-cell">{formatDateTime(h.created_at)}</span>
                        </div>
                        <div style={{ fontSize: 12.5, marginTop: 3 }}>{h.details}</div>
                        {h.reason && <div className="muted-cell">Reason: {h.reason}</div>}
                        <div className="muted-cell" style={{ marginTop: 2 }}>
                          By {h.changed_by || 'Super Admin'}
                          {h.amount_inr != null && Number(h.amount_inr) > 0 && ` · ${formatINR(h.amount_inr)}`}
                        </div>
                      </div>
                    </div>
                  ))}
                </div>
              )}
            </section>
          </div>
        </>
      )}

      {/* Plan Change Modal */}
      {planModal && (
        <div className="saas-modal-backdrop show" role="dialog" aria-modal="true" onClick={(e) => { if (e.target === e.currentTarget && !busy) setPlanModal(null); }}>
          <div className="saas-modal-card" style={{ maxWidth: 500 }}>
            <h3 style={{ marginBottom: 8, fontSize: 17, fontWeight: 700 }}>Change Subscription Plan</h3>
            <div style={{ display: 'grid', gap: 12 }}>
              <div style={{ display: 'grid', gridTemplateColumns: '1fr 1fr', gap: 10 }}>
                <div>
                  <label className="form-label">Plan</label>
                  <select className="form-control" value={planModal.plan_id} onChange={(e) => setPlanModal({ ...planModal, plan_id: e.target.value })}>
                    {plans.filter((p) => p.is_active || String(p.id) === String(planModal.plan_id)).map((p) => (
                      <option key={p.id} value={p.id}>{p.name} ({p.is_custom_pricing ? 'Custom' : formatINR(p.price)})</option>
                    ))}
                  </select>
                </div>
                <div>
                  <label className="form-label">Cycle</label>
                  <select className="form-control" value={planModal.billing_cycle} onChange={(e) => setPlanModal({ ...planModal, billing_cycle: e.target.value })}>
                    <option value="monthly">Monthly</option>
                    <option value="yearly">Yearly</option>
                  </select>
                </div>
              </div>
              <div style={{ display: 'grid', gridTemplateColumns: '1fr 1fr', gap: 10 }}>
                <div>
                  <label className="form-label">Status</label>
                  <select className="form-control" value={planModal.status} onChange={(e) => setPlanModal({ ...planModal, status: e.target.value })}>
                    <option value="active">Active</option>
                    <option value="trialing">Free Trial</option>
                    <option value="past_due">Past Due</option>
                  </select>
                </div>
                <div>
                  <label className="form-label">Promo Code</label>
                  <select className="form-control" value={planModal.discount_code} onChange={(e) => setPlanModal({ ...planModal, discount_code: e.target.value })}>
                    <option value="">None</option>
                    {discounts.map((d) => <option key={d.id} value={d.code}>{d.code}</option>)}
                  </select>
                </div>
              </div>
              {plans.find((p) => String(p.id) === String(planModal.plan_id))?.is_custom_pricing ? (
                <div>
                  <label className="form-label">Custom Enterprise Quote (INR)</label>
                  <input type="number" className="form-control" value={planModal.custom_price_inr} onChange={(e) => setPlanModal({ ...planModal, custom_price_inr: e.target.value })} />
                </div>
              ) : null}
              <div>
                <label className="form-label">Reason (optional)</label>
                <input className="form-control" value={planModal.reason} onChange={(e) => setPlanModal({ ...planModal, reason: e.target.value })} />
              </div>
              <label style={{ display: 'flex', alignItems: 'center', gap: 8, fontSize: 12.5 }}>
                <input type="checkbox" checked={planModal.record_invoice} onChange={(e) => setPlanModal({ ...planModal, record_invoice: e.target.checked })} />
                Record pending INR invoice
              </label>
              <label style={{ display: 'flex', alignItems: 'center', gap: 8, fontSize: 12.5 }}>
                <input type="checkbox" checked={planModal.force_downgrade} onChange={(e) => setPlanModal({ ...planModal, force_downgrade: e.target.checked })} />
                Override downgrade usage limit check
              </label>
            </div>
            <div style={{ display: 'flex', justifyContent: 'flex-end', gap: 8, marginTop: 18 }}>
              <button type="button" className="btn-secondary" disabled={busy} onClick={() => setPlanModal(null)}>Cancel</button>
              <button
                type="button"
                className="btn-primary"
                disabled={busy}
                onClick={() => runAction({
                  action: 'change_plan',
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
                {busy ? 'Saving...' : 'Apply Change'}
              </button>
            </div>
          </div>
        </div>
      )}

      {/* Renew Modal */}
      {renewModal && (
        <div className="saas-modal-backdrop show" role="dialog" aria-modal="true" onClick={(e) => { if (e.target === e.currentTarget && !busy) setRenewModal(null); }}>
          <div className="saas-modal-card" style={{ maxWidth: 420 }}>
            <h3 style={{ marginBottom: 8, fontSize: 17, fontWeight: 700 }}>Renew Subscription</h3>
            <div style={{ display: 'grid', gap: 12 }}>
              <div>
                <label className="form-label">Extension Days</label>
                <input type="number" min="1" className="form-control" value={renewModal.days} onChange={(e) => setRenewModal({ ...renewModal, days: e.target.value, ends_on: '' })} />
              </div>
              <div>
                <label className="form-label">Or Exact End Date</label>
                <input type="date" className="form-control" value={renewModal.ends_on} onChange={(e) => setRenewModal({ ...renewModal, ends_on: e.target.value })} />
              </div>
              <label style={{ display: 'flex', alignItems: 'center', gap: 8, fontSize: 12.5 }}>
                <input type="checkbox" checked={renewModal.record_invoice} onChange={(e) => setRenewModal({ ...renewModal, record_invoice: e.target.checked })} />
                Generate pending INR invoice
              </label>
            </div>
            <div style={{ display: 'flex', justifyContent: 'flex-end', gap: 8, marginTop: 18 }}>
              <button type="button" className="btn-secondary" disabled={busy} onClick={() => setRenewModal(null)}>Cancel</button>
              <button
                type="button"
                className="btn-primary"
                disabled={busy}
                onClick={() => runAction({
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

      {/* Cancel Modal */}
      {cancelModal && (
        <div className="saas-modal-backdrop show" role="dialog" aria-modal="true" onClick={(e) => { if (e.target === e.currentTarget && !busy) setCancelModal(null); }}>
          <div className="saas-modal-card" style={{ maxWidth: 440 }}>
            <h3 style={{ marginBottom: 8, fontSize: 17, fontWeight: 700, color: '#dc2626' }}>Cancel Subscription</h3>
            <div style={{ display: 'grid', gap: 12 }}>
              <div>
                <label className="form-label">Cancellation Reason *</label>
                <textarea className="form-control" rows={3} value={cancelModal.reason} onChange={(e) => setCancelModal({ ...cancelModal, reason: e.target.value })} />
              </div>
              <label style={{ display: 'flex', alignItems: 'center', gap: 8, fontSize: 12.5 }}>
                <input type="checkbox" checked={cancelModal.immediate} onChange={(e) => setCancelModal({ ...cancelModal, immediate: e.target.checked })} />
                Cancel immediately (effective today)
              </label>
              {!cancelModal.immediate && (
                <div>
                  <label className="form-label">Effective Date</label>
                  <input type="date" className="form-control" value={cancelModal.effective_date} onChange={(e) => setCancelModal({ ...cancelModal, effective_date: e.target.value })} />
                </div>
              )}
            </div>
            <div style={{ display: 'flex', justifyContent: 'flex-end', gap: 8, marginTop: 18 }}>
              <button type="button" className="btn-secondary" disabled={busy} onClick={() => setCancelModal(null)}>Back</button>
              <button
                type="button"
                className="btn-danger"
                disabled={busy || !cancelModal.reason.trim()}
                onClick={() => runAction({
                  action: 'cancel',
                  reason: cancelModal.reason,
                  immediate: cancelModal.immediate,
                  effective_date: cancelModal.immediate ? undefined : cancelModal.effective_date,
                }, () => setCancelModal(null))}
              >
                {busy ? 'Cancelling...' : 'Confirm Cancel'}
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

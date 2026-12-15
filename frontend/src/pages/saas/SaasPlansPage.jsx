import React, { useCallback, useEffect, useMemo, useState } from 'react';
import {
  ArrowRightLeft,
  Banknote,
  Check,
  ChevronLeft,
  ChevronRight,
  Clock,
  Edit3,
  History,
  Layers,
  Package,
  Percent,
  Plus,
  Sparkles,
  Trash2,
  X,
} from 'lucide-react';
import { apiDelete, apiGet, apiPost } from '../../api/client';
import { useAuth } from '../../context/AuthContext';
import SaasLayout from '../../components/SaasLayout';
import ChartBox from '../../components/ChartBox';
import ConfirmModal from '../../components/ConfirmModal';
import { formatDateTime, formatINR } from '../../utils/format';

const EMPTY_PLAN_FORM = {
  plan_id: null,
  name: '',
  code: '',
  description: '',
  price: '999',
  yearly_price: '9990',
  is_custom_pricing: false,
  custom_pricing_label: 'Custom Pricing',
  billing_interval: 'monthly',
  seat_limit: '25',
  employee_limit: '20',
  technician_limit: '5',
  ticket_limit: '1000',
  attachment_limit_mb: '10',
  ai_chatbot_limit: '500',
  trial_days: '14',
  trial_eligible: true,
  features: '',
  included_features: [],
  display_order: '10',
  is_active: true,
};

const EMPTY_DISCOUNT_FORM = {
  discount_id: null,
  code: '',
  name: '',
  discount_type: 'percent',
  discount_value: '20',
  applicable_plan_codes: [],
  valid_from: '',
  valid_until: '',
  max_redemptions: '',
  is_active: true,
};

export default function SaasPlansPage() {
  const { addToast } = useAuth();
  const [data, setData] = useState({
    plans: [],
    features: [],
    discounts: [],
    history: [],
    analytics: { breakdown: [], per_plan: {}, total_active_subscriptions: 0, estimated_mrr_inr: 0, collected_revenue_inr: 0 },
    subscriptions: [],
    companies: [],
  });
  const [loading, setLoading] = useState(true);
  const [tab, setTab] = useState('plans');
  const [cyclePreview, setCyclePreview] = useState('monthly');

  // Search / filters / pagination
  const [search, setSearch] = useState('');
  const [statusFilter, setStatusFilter] = useState('all');
  const [pricingFilter, setPricingFilter] = useState('all');
  const [page, setPage] = useState(1);
  const pageSize = 6;

  // Plan editor modal/panel
  const [planFormOpen, setPlanFormOpen] = useState(false);
  const [planForm, setPlanForm] = useState(EMPTY_PLAN_FORM);
  const [savingPlan, setSavingPlan] = useState(false);

  // Discount editor
  const [discForm, setDiscForm] = useState(EMPTY_DISCOUNT_FORM);
  const [savingDisc, setSavingDisc] = useState(false);

  // Org plan assignment state
  const [assignCid, setAssignCid] = useState('');
  const [assignPlanId, setAssignPlanId] = useState('');
  const [assignCycle, setAssignCycle] = useState('monthly');
  const [assignStatus, setAssignStatus] = useState('active');
  const [assignDiscount, setAssignDiscount] = useState('');
  const [assignCustomInr, setAssignCustomInr] = useState('');
  const [assignRecordInvoice, setAssignRecordInvoice] = useState(false);
  const [assignForceDowngrade, setAssignForceDowngrade] = useState(false);
  const [discountPreview, setDiscountPreview] = useState(null);
  const [assignBusy, setAssignBusy] = useState(false);

  // Confirmation modal
  const [confirmState, setConfirmState] = useState(null);

  const loadAll = useCallback(async () => {
    setLoading(true);
    try {
      const res = await apiGet('/api/saas/plans');
      setData((prev) => ({ ...prev, ...res }));
      if (!assignCid && res.companies?.length) setAssignCid(String(res.companies[0].id));
      const nonLegacy = (res.plans || []).filter((p) => p.code !== 'legacy' && p.is_active);
      if (!assignPlanId && nonLegacy.length) setAssignPlanId(String(nonLegacy[0].id));
    } catch (err) {
      addToast(err.message || 'Unable to load subscription plans.', 'error');
    } finally {
      setLoading(false);
    }
  }, [addToast, assignCid, assignPlanId]);

  useEffect(() => {
    loadAll();
  }, [loadAll]);

  const visiblePlans = useMemo(() => {
    const q = search.trim().toLowerCase();
    return (data.plans || []).filter((p) => {
      if (p.code === 'legacy') return false;
      if (statusFilter === 'active' && !p.is_active) return false;
      if (statusFilter === 'inactive' && p.is_active) return false;
      if (pricingFilter === 'fixed' && p.is_custom_pricing) return false;
      if (pricingFilter === 'custom' && !p.is_custom_pricing) return false;
      if (!q) return true;
      return (
        (p.name || '').toLowerCase().includes(q) ||
        (p.code || '').toLowerCase().includes(q) ||
        (p.description || '').toLowerCase().includes(q)
      );
    });
  }, [data.plans, search, statusFilter, pricingFilter]);

  const totalPages = Math.max(1, Math.ceil(visiblePlans.length / pageSize));
  const safePage = Math.min(page, totalPages);
  const pagedPlans = visiblePlans.slice((safePage - 1) * pageSize, safePage * pageSize);

  const activePlansForCompare = useMemo(
    () => (data.plans || []).filter((p) => p.code !== 'legacy' && p.is_active),
    [data.plans]
  );

  const openNewPlan = () => {
    setPlanForm(EMPTY_PLAN_FORM);
    setPlanFormOpen(true);
  };

  const openEditPlan = (p) => {
    setPlanForm({
      plan_id: p.id,
      name: p.name || '',
      code: p.code || '',
      description: p.description || '',
      price: String(p.price ?? 0),
      yearly_price: String(p.yearly_price ?? 0),
      is_custom_pricing: Boolean(p.is_custom_pricing),
      custom_pricing_label: p.custom_pricing_label || 'Custom Pricing',
      billing_interval: p.billing_interval || 'monthly',
      seat_limit: String(p.seat_limit ?? 25),
      employee_limit: String(p.employee_limit ?? p.seat_limit ?? 20),
      technician_limit: String(p.technician_limit ?? 5),
      ticket_limit: String(p.ticket_limit ?? 1000),
      attachment_limit_mb: String(p.attachment_limit_mb ?? 10),
      ai_chatbot_limit: String(p.ai_chatbot_limit ?? 500),
      trial_days: String(p.trial_days ?? 14),
      trial_eligible: Boolean(p.trial_eligible ?? true),
      features: p.features || '',
      included_features: String(p.included_features || '')
        .split(',')
        .map((s) => s.trim())
        .filter(Boolean),
      display_order: String(p.display_order ?? 10),
      is_active: Boolean(p.is_active),
    });
    setPlanFormOpen(true);
  };

  const handleSavePlan = async (e) => {
    e.preventDefault();
    setSavingPlan(true);
    try {
      const res = await apiPost('/api/saas/plans', planForm);
      addToast(res.message || 'Plan saved.', 'success');
      setPlanFormOpen(false);
      setPlanForm(EMPTY_PLAN_FORM);
      loadAll();
    } catch (err) {
      addToast(err.message || 'Could not save plan.', 'error');
    } finally {
      setSavingPlan(false);
    }
  };

  const handleTogglePlan = async (plan) => {
    try {
      const res = await apiPost(`/api/saas/plans/${plan.id}/toggle`, {});
      addToast(res.message || 'Plan state updated.', 'success');
      loadAll();
    } catch (err) {
      addToast(err.message || 'Failed to toggle plan.', 'error');
    }
  };

  const handleSeedDefaults = async () => {
    try {
      const res = await apiPost('/api/saas/plans/seed-defaults', {});
      addToast(res.message || 'Default INR plans ensured.', 'success');
      loadAll();
    } catch (err) {
      addToast(err.message || 'Unable to seed default plans.', 'error');
    }
  };

  const handleSaveDiscount = async (e) => {
    e.preventDefault();
    setSavingDisc(true);
    try {
      const res = await apiPost('/api/saas/discounts', discForm);
      addToast(res.message || 'Discount coupon saved.', 'success');
      setDiscForm(EMPTY_DISCOUNT_FORM);
      loadAll();
    } catch (err) {
      addToast(err.message || 'Could not save discount.', 'error');
    } finally {
      setSavingDisc(false);
    }
  };

  const handlePreviewDiscount = async () => {
    if (!assignDiscount.trim() || !assignPlanId) {
      setDiscountPreview(null);
      return;
    }
    try {
      const res = await apiPost('/api/saas/discounts/validate', {
        code: assignDiscount.trim(),
        plan_id: assignPlanId,
        billing_cycle: assignCycle,
      });
      setDiscountPreview(res);
      addToast(`Coupon applied: Final price ${formatINR(res.final_inr)}`, 'success');
    } catch (err) {
      setDiscountPreview(null);
      addToast(err.message || 'Invalid coupon.', 'error');
    }
  };

  const handleAssignOrgPlan = async (e) => {
    e.preventDefault();
    if (!assignCid || !assignPlanId) return;
    setAssignBusy(true);
    try {
      const res = await apiPost(`/api/saas/subscriptions/${assignCid}/action`, {
        action: 'assign_plan',
        plan_id: assignPlanId,
        billing_cycle: assignCycle,
        status: assignStatus,
        discount_code: assignDiscount.trim() || null,
        custom_price_inr: assignCustomInr.trim() || null,
        record_invoice: assignRecordInvoice,
        force_downgrade: assignForceDowngrade,
      });
      addToast(res.message || 'Organization plan updated.', 'success');
      setDiscountPreview(null);
      setAssignDiscount('');
      loadAll();
    } catch (err) {
      addToast(err.message || 'Unable to assign plan.', 'error');
    } finally {
      setAssignBusy(false);
    }
  };

  const selectedAssignPlan = (data.plans || []).find((p) => String(p.id) === String(assignPlanId));
  const analytics = data.analytics || {};
  const perPlan = analytics.per_plan || {};
  const breakdown = (analytics.breakdown || []).filter((b) => b.plan_code !== 'legacy' || b.total_count > 0);

  const subChart = useMemo(
    () => ({
      labels: breakdown.map((b) => b.plan_name),
      datasets: [
        {
          label: 'Active Subscriptions',
          data: breakdown.map((b) => b.active_count),
          backgroundColor: ['#5268e8', '#138a68', '#d97706', '#8253c7'],
          borderRadius: 6,
        },
      ],
    }),
    [breakdown]
  );

  const revChart = useMemo(
    () => ({
      labels: breakdown.map((b) => b.plan_name),
      datasets: [
        {
          label: 'Revenue Collected (INR)',
          data: breakdown.map((b) => b.collected_revenue_inr),
          backgroundColor: '#138a68',
          borderRadius: 6,
        },
      ],
    }),
    [breakdown]
  );

  return (
    <SaasLayout breadcrumb="Plans & Pricing" searchQuery={search} onSearchChange={setSearch}>
      <div className="page-header">
        <div>
          <p className="eyebrow">Revenue &amp; Plan Governance</p>
          <h1 className="page-title">Subscription Plans &amp; Pricing (INR)</h1>
          <p className="page-subtitle">
            Configure INR tiers, usage quotas, module entitlements, free trials, promo coupons, and organization plan assignments.
          </p>
        </div>
        <div className="page-actions">
          <button type="button" className="btn-secondary" onClick={handleSeedDefaults}>
            <Sparkles size={14} /> Ensure Starter / Pro / Enterprise
          </button>
          <button type="button" className="btn-primary" onClick={openNewPlan}>
            <Plus size={14} /> New Plan
          </button>
        </div>
      </div>

      {/* SUMMARY CARDS */}
      <div className="stats-grid" style={{ gridTemplateColumns: 'repeat(auto-fit, minmax(180px, 1fr))', marginBottom: 16 }}>
        <div className="stat-card">
          <div className="stat-top"><span className="stat-label">Active Plans</span><span className="stat-icon blue"><Package size={14} /></span></div>
          <span className="stat-value">{activePlansForCompare.length}</span>
          <span className="stat-meta">{(data.plans || []).filter((p) => p.code !== 'legacy').length} total configured</span>
        </div>
        <div className="stat-card">
          <div className="stat-top"><span className="stat-label">Active Subscriptions</span><span className="stat-icon green"><Layers size={14} /></span></div>
          <span className="stat-value">{analytics.total_active_subscriptions ?? 0}</span>
          <span className="stat-meta">Orgs on paid or trial plans</span>
        </div>
        <div className="stat-card">
          <div className="stat-top"><span className="stat-label">Estimated Monthly Recurring (INR)</span><span className="stat-icon amber"><Banknote size={14} /></span></div>
          <span className="stat-value">{formatINR(analytics.estimated_mrr_inr ?? 0)}</span>
          <span className="stat-meta">{formatINR(analytics.collected_revenue_inr ?? 0)} paid collected</span>
        </div>
        <div className="stat-card">
          <div className="stat-top"><span className="stat-label">Active Promo Coupons</span><span className="stat-icon violet"><Percent size={14} /></span></div>
          <span className="stat-value">{(data.discounts || []).filter((d) => d.is_active).length}</span>
          <span className="stat-meta">{(data.history || []).length} recorded plan changes</span>
        </div>
      </div>

      {/* MODULE TABS */}
      <div className="saas-toolbar" style={{ justifyContent: 'space-between' }}>
        <div className="action-inline">
          <button type="button" className={tab === 'plans' ? 'btn-primary' : 'btn-secondary'} onClick={() => setTab('plans')}>Plans &amp; Pricing</button>
          <button type="button" className={tab === 'comparison' ? 'btn-primary' : 'btn-secondary'} onClick={() => setTab('comparison')}>Feature Comparison</button>
          <button type="button" className={tab === 'discounts' ? 'btn-primary' : 'btn-secondary'} onClick={() => setTab('discounts')}>Discounts &amp; Coupons</button>
          <button type="button" className={tab === 'assign' ? 'btn-primary' : 'btn-secondary'} onClick={() => setTab('assign')}><ArrowRightLeft size={13} /> Org Assignment &amp; Usage</button>
          <button type="button" className={tab === 'history' ? 'btn-primary' : 'btn-secondary'} onClick={() => setTab('history')}><History size={13} /> Plan History</button>
          <button type="button" className={tab === 'analytics' ? 'btn-primary' : 'btn-secondary'} onClick={() => setTab('analytics')}>Analytics</button>
        </div>

        {tab === 'plans' && (
          <div className="action-inline">
            <button type="button" className={cyclePreview === 'monthly' ? 'btn-primary btn-sm' : 'btn-secondary btn-sm'} onClick={() => setCyclePreview('monthly')}>Monthly (INR)</button>
            <button type="button" className={cyclePreview === 'yearly' ? 'btn-primary btn-sm' : 'btn-secondary btn-sm'} onClick={() => setCyclePreview('yearly')}>Yearly (INR)</button>
          </div>
        )}
      </div>

      {/* PLAN CREATE / EDIT MODAL OR INLINE DRAWER */}
      {planFormOpen && (
        <section className="card panel" style={{ marginBottom: 18 }}>
          <div className="panel-header">
            <div>
              <h2 className="panel-title">{planForm.plan_id ? `Edit Plan: ${planForm.name}` : 'Create Subscription Plan (INR)'}</h2>
              <p className="panel-caption">Configure INR pricing, usage quotas, free trial rules, and module entitlements.</p>
            </div>
            <button type="button" className="btn-secondary btn-sm" onClick={() => setPlanFormOpen(false)}><X size={14} /> Close</button>
          </div>

          <form onSubmit={handleSavePlan}>
            <div className="form-grid" style={{ gridTemplateColumns: 'repeat(auto-fit, minmax(210px, 1fr))' }}>
              <div className="form-group">
                <label className="form-label">Plan Name *</label>
                <input className="form-control" value={planForm.name} onChange={(e) => setPlanForm((p) => ({ ...p, name: e.target.value }))} required placeholder="Professional" />
              </div>
              <div className="form-group">
                <label className="form-label">Plan Code *</label>
                <input className="form-control" value={planForm.code} onChange={(e) => setPlanForm((p) => ({ ...p, code: e.target.value }))} required placeholder="professional" disabled={Boolean(planForm.plan_id)} />
              </div>
              <div className="form-group">
                <label className="form-label">Default Cycle</label>
                <select className="form-control" value={planForm.billing_interval} onChange={(e) => setPlanForm((p) => ({ ...p, billing_interval: e.target.value }))}>
                  <option value="monthly">Monthly</option>
                  <option value="yearly">Yearly</option>
                </select>
              </div>
              <div className="form-group">
                <label className="form-label">Display Order</label>
                <input type="number" className="form-control" value={planForm.display_order} onChange={(e) => setPlanForm((p) => ({ ...p, display_order: e.target.value }))} />
              </div>
            </div>

            <div className="form-group">
              <label className="form-label">Description</label>
              <input className="form-control" value={planForm.description} onChange={(e) => setPlanForm((p) => ({ ...p, description: e.target.value }))} placeholder="Short positioning statement for this plan..." />
            </div>

            <div style={{ display: 'flex', flexWrap: 'wrap', gap: 16, marginBottom: 12 }}>
              <label className="check-row" style={{ marginBottom: 0 }}>
                <input type="checkbox" checked={planForm.is_custom_pricing} onChange={(e) => setPlanForm((p) => ({ ...p, is_custom_pricing: e.target.checked }))} />
                <span>Custom Enterprise Pricing (quote-based instead of fixed INR rate)</span>
              </label>
              <label className="check-row" style={{ marginBottom: 0 }}>
                <input type="checkbox" checked={planForm.trial_eligible} onChange={(e) => setPlanForm((p) => ({ ...p, trial_eligible: e.target.checked }))} />
                <span>Eligible for Free Trial</span>
              </label>
              <label className="check-row" style={{ marginBottom: 0 }}>
                <input type="checkbox" checked={planForm.is_active} onChange={(e) => setPlanForm((p) => ({ ...p, is_active: e.target.checked }))} />
                <span>Plan Active (available for assignment)</span>
              </label>
            </div>

            <div className="form-grid" style={{ gridTemplateColumns: 'repeat(auto-fit, minmax(190px, 1fr))' }}>
              {planForm.is_custom_pricing ? (
                <div className="form-group">
                  <label className="form-label">Custom Pricing Label</label>
                  <input className="form-control" value={planForm.custom_pricing_label} onChange={(e) => setPlanForm((p) => ({ ...p, custom_pricing_label: e.target.value }))} placeholder="Custom Pricing" />
                </div>
              ) : (
                <>
                  <div className="form-group">
                    <label className="form-label">Monthly Price (INR ₹) *</label>
                    <input type="number" step="0.01" min={0} className="form-control" value={planForm.price} onChange={(e) => setPlanForm((p) => ({ ...p, price: e.target.value }))} required />
                  </div>
                  <div className="form-group">
                    <label className="form-label">Yearly Price (INR ₹) *</label>
                    <input type="number" step="0.01" min={0} className="form-control" value={planForm.yearly_price} onChange={(e) => setPlanForm((p) => ({ ...p, yearly_price: e.target.value }))} required />
                  </div>
                </>
              )}
              <div className="form-group">
                <label className="form-label">Free Trial Duration (Days)</label>
                <input type="number" min={0} className="form-control" value={planForm.trial_days} onChange={(e) => setPlanForm((p) => ({ ...p, trial_days: e.target.value }))} disabled={!planForm.trial_eligible} />
              </div>
            </div>

            <hr className="form-divider" />
            <h3 className="section-subtitle">Enforced Usage Limits</h3>
            <div className="form-grid" style={{ gridTemplateColumns: 'repeat(auto-fit, minmax(160px, 1fr))' }}>
              <div className="form-group"><label className="form-label">Total Seat Limit</label><input type="number" min={1} className="form-control" value={planForm.seat_limit} onChange={(e) => setPlanForm((p) => ({ ...p, seat_limit: e.target.value }))} required /></div>
              <div className="form-group"><label className="form-label">Employee Limit</label><input type="number" min={1} className="form-control" value={planForm.employee_limit} onChange={(e) => setPlanForm((p) => ({ ...p, employee_limit: e.target.value }))} required /></div>
              <div className="form-group"><label className="form-label">Technician Limit</label><input type="number" min={1} className="form-control" value={planForm.technician_limit} onChange={(e) => setPlanForm((p) => ({ ...p, technician_limit: e.target.value }))} required /></div>
              <div className="form-group"><label className="form-label">Ticket Limit</label><input type="number" min={1} className="form-control" value={planForm.ticket_limit} onChange={(e) => setPlanForm((p) => ({ ...p, ticket_limit: e.target.value }))} required /></div>
              <div className="form-group"><label className="form-label">Attachment Limit (MB)</label><input type="number" min={1} className="form-control" value={planForm.attachment_limit_mb} onChange={(e) => setPlanForm((p) => ({ ...p, attachment_limit_mb: e.target.value }))} required /></div>
              <div className="form-group"><label className="form-label">AI / Chatbot Calls Limit</label><input type="number" min={0} className="form-control" value={planForm.ai_chatbot_limit} onChange={(e) => setPlanForm((p) => ({ ...p, ai_chatbot_limit: e.target.value }))} required /></div>
            </div>

            <div className="form-group">
              <label className="form-label">Enabled Platform Modules (automatically enforced in organization workspaces)</label>
              <div className="ann-picker-grid">
                {(data.features || []).map((f) => {
                  const checked = (planForm.included_features || []).includes(f.feature_key);
                  return (
                    <label key={f.feature_key} className="ann-picker-chip">
                      <input
                        type="checkbox"
                        checked={checked}
                        onChange={() =>
                          setPlanForm((prev) => ({
                            ...prev,
                            included_features: checked
                              ? prev.included_features.filter((k) => k !== f.feature_key)
                              : [...prev.included_features, f.feature_key],
                          }))
                        }
                      />
                      <span>{f.name}</span>
                    </label>
                  );
                })}
              </div>
            </div>

            <div className="form-group">
              <label className="form-label">Highlight Features Summary</label>
              <input className="form-control" value={planForm.features} onChange={(e) => setPlanForm((p) => ({ ...p, features: e.target.value }))} placeholder="AI triage, SLA escalation, Knowledge Base" />
            </div>

            <div className="action-inline" style={{ justifyContent: 'flex-end' }}>
              <button type="button" className="btn-secondary" onClick={() => setPlanFormOpen(false)}>Cancel</button>
              <button type="submit" className="btn-primary" disabled={savingPlan}><Check size={14} /> {savingPlan ? 'Saving...' : 'Save Plan'}</button>
            </div>
          </form>
        </section>
      )}

      {/* TAB 1: PLANS & PRICING */}
      {tab === 'plans' && (
        <>
          <div className="saas-toolbar">
            <input
              type="search"
              className="form-control search-flex"
              placeholder="Search plan name, code, or description..."
              value={search}
              onChange={(e) => { setSearch(e.target.value); setPage(1); }}
            />
            <select className="form-control" value={statusFilter} onChange={(e) => { setStatusFilter(e.target.value); setPage(1); }}>
              <option value="all">All Statuses</option>
              <option value="active">Active Only</option>
              <option value="inactive">Inactive / Archived</option>
            </select>
            <select className="form-control" value={pricingFilter} onChange={(e) => { setPricingFilter(e.target.value); setPage(1); }}>
              <option value="all">All Pricing Types</option>
              <option value="fixed">Fixed INR Plans</option>
              <option value="custom">Custom Enterprise Pricing</option>
            </select>
          </div>

          {loading ? (
            <div className="panel">Loading subscription plans...</div>
          ) : pagedPlans.length === 0 ? (
            <div className="card panel empty-state">
              No subscription plans match these criteria. Click &quot;Ensure Starter / Pro / Enterprise&quot; or &quot;New Plan&quot;.
            </div>
          ) : (
            <div className="saas-grid-3" style={{ marginBottom: 16 }}>
              {pagedPlans.map((p) => {
                const stats = perPlan[p.id] || {};
                const shownPrice = cyclePreview === 'yearly' ? (p.yearly_price || p.price * 10) : p.price;
                const incList = String(p.included_features || '').split(',').filter(Boolean);
                return (
                  <article className="card panel plan-tier-card" key={p.id}>
                    <div style={{ display: 'flex', justifyContent: 'space-between', alignItems: 'flex-start', gap: 8 }}>
                      <div>
                        <span className="plan-code">{p.code}</span>
                        <h3 style={{ margin: '2px 0 4px', fontSize: 17 }}>{p.name}</h3>
                      </div>
                      <span className={`badge-pill ${p.is_active ? 'status-resolved' : 'status-closed'}`}>
                        {p.is_active ? 'Active' : 'Inactive'}
                      </span>
                    </div>

                    <p style={{ fontSize: 12, color: 'var(--saas-muted)', minHeight: 34 }}>{p.description || p.features}</p>

                    <div className="plan-price-hero">
                      {p.is_custom_pricing ? (
                        <>
                          <span className="plan-price-amount">{p.custom_pricing_label || 'Custom Pricing'}</span>
                          <span className="badge-pill">Negotiated Enterprise Quote</span>
                        </>
                      ) : (
                        <>
                          <span className="plan-price-amount">{formatINR(shownPrice)}</span>
                          <span className="muted-cell">/{cyclePreview === 'yearly' ? 'year' : 'month'}</span>
                        </>
                      )}
                    </div>

                    <div className="plan-trial-line">
                      <Clock size={12} />
                      <span>
                        {p.trial_eligible ? `${p.trial_days || 14}-day free trial eligible` : 'No free trial'}
                      </span>
                    </div>

                    <div className="plan-quota-grid">
                      <div><span>Employees</span><strong>{p.employee_limit ?? p.seat_limit}</strong></div>
                      <div><span>Technicians</span><strong>{p.technician_limit ?? 5}</strong></div>
                      <div><span>Tickets</span><strong>{p.ticket_limit}</strong></div>
                      <div><span>Attach Max</span><strong>{p.attachment_limit_mb ?? 10} MB</strong></div>
                      <div><span>AI Calls</span><strong>{p.ai_chatbot_limit ?? 500}</strong></div>
                      <div><span>Active Orgs</span><strong>{stats.active_count || 0}</strong></div>
                    </div>

                    <div style={{ fontSize: 11, color: 'var(--saas-muted)', marginTop: 8 }}>
                      Modules included: <strong>{incList.length}</strong> &bull; Revenue: <strong>{formatINR(stats.collected_revenue_inr || 0)}</strong>
                    </div>

                    <div className="action-inline" style={{ marginTop: 14, paddingTop: 12, borderTop: '1px solid var(--saas-border)' }}>
                      <button type="button" className="btn-secondary btn-sm" onClick={() => openEditPlan(p)}>
                        <Edit3 size={12} /> Edit
                      </button>
                      <button type="button" className="btn-secondary btn-sm" onClick={() => handleTogglePlan(p)}>
                        {p.is_active ? 'Deactivate' : 'Activate'}
                      </button>
                      <button
                        type="button"
                        className="btn-danger-sm"
                        onClick={() => setConfirmState({ type: 'delete_plan', target: p })}
                      >
                        <Trash2 size={12} /> Delete
                      </button>
                    </div>
                  </article>
                );
              })}
            </div>
          )}

          {totalPages > 1 && (
            <div className="saas-pagination">
              <span>Page {safePage} of {totalPages} ({visiblePlans.length} plans)</span>
              <div className="action-inline">
                <button type="button" className="btn-secondary btn-sm" disabled={safePage <= 1} onClick={() => setPage(safePage - 1)}><ChevronLeft size={13} /> Prev</button>
                <button type="button" className="btn-secondary btn-sm" disabled={safePage >= totalPages} onClick={() => setPage(safePage + 1)}>Next <ChevronRight size={13} /></button>
              </div>
            </div>
          )}
        </>
      )}

      {/* TAB 2: FEATURE & LIMIT COMPARISON TABLE */}
      {tab === 'comparison' && (
        <section className="card saas-table-card">
          <div className="panel-header">
            <div>
              <h2 className="panel-title">Plan Features &amp; Limits Comparison</h2>
              <p className="panel-caption">Side-by-side matrix of INR pricing, quotas, and enabled modules across active plans.</p>
            </div>
          </div>
          <div className="table-responsive">
            <table className="data-table">
              <thead>
                <tr>
                  <th>Capability / Limit</th>
                  {activePlansForCompare.map((p) => (
                    <th key={p.id}>{p.name}</th>
                  ))}
                </tr>
              </thead>
              <tbody>
                <tr>
                  <td><strong>Monthly Price (INR)</strong></td>
                  {activePlansForCompare.map((p) => <td key={p.id}>{p.is_custom_pricing ? (p.custom_pricing_label || 'Custom Pricing') : formatINR(p.price)}</td>)}
                </tr>
                <tr>
                  <td><strong>Yearly Price (INR)</strong></td>
                  {activePlansForCompare.map((p) => <td key={p.id}>{p.is_custom_pricing ? 'Custom Quote' : formatINR(p.yearly_price || p.price * 10)}</td>)}
                </tr>
                <tr>
                  <td><strong>Free Trial Duration</strong></td>
                  {activePlansForCompare.map((p) => <td key={p.id}>{p.trial_eligible ? `${p.trial_days || 14} days` : 'Not included'}</td>)}
                </tr>
                <tr>
                  <td><strong>Total Seats Limit</strong></td>
                  {activePlansForCompare.map((p) => <td key={p.id}>{p.seat_limit}</td>)}
                </tr>
                <tr>
                  <td><strong>Employees Limit</strong></td>
                  {activePlansForCompare.map((p) => <td key={p.id}>{p.employee_limit ?? p.seat_limit}</td>)}
                </tr>
                <tr>
                  <td><strong>Technicians Limit</strong></td>
                  {activePlansForCompare.map((p) => <td key={p.id}>{p.technician_limit ?? 5}</td>)}
                </tr>
                <tr>
                  <td><strong>Ticket Limit</strong></td>
                  {activePlansForCompare.map((p) => <td key={p.id}>{p.ticket_limit}</td>)}
                </tr>
                <tr>
                  <td><strong>File Attachment Size Limit</strong></td>
                  {activePlansForCompare.map((p) => <td key={p.id}>{p.attachment_limit_mb ?? 10} MB</td>)}
                </tr>
                <tr>
                  <td><strong>AI &amp; Chatbot Calls Limit</strong></td>
                  {activePlansForCompare.map((p) => <td key={p.id}>{p.ai_chatbot_limit ?? 500}</td>)}
                </tr>
                {(data.features || []).map((f) => (
                  <tr key={f.feature_key}>
                    <td><strong>{f.name}</strong><div className="muted-cell">{f.category}</div></td>
                    {activePlansForCompare.map((p) => {
                      const has = String(p.included_features || '').split(',').map((s) => s.trim()).includes(f.feature_key);
                      return (
                        <td key={p.id}>
                          {has ? <span className="badge-pill status-resolved">Included</span> : <span className="muted-cell">—</span>}
                        </td>
                      );
                    })}
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        </section>
      )}

      {/* TAB 3: PROMOTIONAL DISCOUNTS & COUPONS */}
      {tab === 'discounts' && (
        <div className="saas-two-col">
          <section className="card panel">
            <h2 className="panel-title" style={{ marginBottom: 12 }}>Create Promotional Discount</h2>
            <form onSubmit={handleSaveDiscount}>
              <div className="form-grid">
                <div className="form-group"><label className="form-label">Coupon Code *</label><input className="form-control" value={discForm.code} onChange={(e) => setDiscForm((p) => ({ ...p, code: e.target.value.toUpperCase() }))} required placeholder="WELCOME20" /></div>
                <div className="form-group"><label className="form-label">Campaign Title *</label><input className="form-control" value={discForm.name} onChange={(e) => setDiscForm((p) => ({ ...p, name: e.target.value }))} required placeholder="Launch Offer 20% Off" /></div>
              </div>
              <div className="form-grid">
                <div className="form-group">
                  <label className="form-label">Discount Type</label>
                  <select className="form-control" value={discForm.discount_type} onChange={(e) => setDiscForm((p) => ({ ...p, discount_type: e.target.value }))}>
                    <option value="percent">Percentage (%)</option>
                    <option value="fixed">Flat INR Off (₹)</option>
                  </select>
                </div>
                <div className="form-group">
                  <label className="form-label">Value ({discForm.discount_type === 'percent' ? '%' : '₹'}) *</label>
                  <input type="number" step="0.01" min={1} className="form-control" value={discForm.discount_value} onChange={(e) => setDiscForm((p) => ({ ...p, discount_value: e.target.value }))} required />
                </div>
              </div>
              <div className="form-grid">
                <div className="form-group"><label className="form-label">Valid From</label><input type="date" className="form-control" value={discForm.valid_from} onChange={(e) => setDiscForm((p) => ({ ...p, valid_from: e.target.value }))} /></div>
                <div className="form-group"><label className="form-label">Valid Until</label><input type="date" className="form-control" value={discForm.valid_until} onChange={(e) => setDiscForm((p) => ({ ...p, valid_until: e.target.value }))} /></div>
              </div>
              <div className="form-group"><label className="form-label">Max Redemptions (Optional)</label><input type="number" min={1} className="form-control" value={discForm.max_redemptions} onChange={(e) => setDiscForm((p) => ({ ...p, max_redemptions: e.target.value }))} /></div>
              <div className="form-group">
                <label className="form-label">Applicable Plans (Leave empty for all)</label>
                <div className="ann-picker-grid">
                  {activePlansForCompare.map((p) => {
                    const checked = discForm.applicable_plan_codes.includes(p.code);
                    return (
                      <label key={p.id} className="ann-picker-chip">
                        <input
                          type="checkbox"
                          checked={checked}
                          onChange={() =>
                            setDiscForm((prev) => ({
                              ...prev,
                              applicable_plan_codes: checked ? prev.applicable_plan_codes.filter((c) => c !== p.code) : [...prev.applicable_plan_codes, p.code],
                            }))
                          }
                        />
                        <span>{p.name}</span>
                      </label>
                    );
                  })}
                </div>
              </div>
              <label className="check-row"><input type="checkbox" checked={discForm.is_active} onChange={(e) => setDiscForm((p) => ({ ...p, is_active: e.target.checked }))} /> Coupon Active</label>
              <button type="submit" className="btn-primary" disabled={savingDisc}><Plus size={14} /> {savingDisc ? 'Saving...' : 'Save Coupon'}</button>
            </form>
          </section>

          <section className="card saas-table-card">
            <h2 className="panel-title" style={{ marginBottom: 12 }}>Configured Discounts ({(data.discounts || []).length})</h2>
            <div className="table-responsive">
              <table className="data-table">
                <thead><tr><th>Code</th><th>Offer</th><th>Validity</th><th>Redemptions</th><th>Status</th><th>Action</th></tr></thead>
                <tbody>
                  {(data.discounts || []).length === 0 ? (
                    <tr><td colSpan={6} className="empty-state">No discount coupons configured yet.</td></tr>
                  ) : (
                    data.discounts.map((d) => (
                      <tr key={d.id}>
                        <td><strong><code>{d.code}</code></strong><div className="muted-cell">{d.name}</div></td>
                        <td>{d.discount_type === 'percent' ? `${d.discount_value}% Off` : `${formatINR(d.discount_value)} Off`}<div className="muted-cell">{d.applicable_plan_codes || 'All plans'}</div></td>
                        <td style={{ fontSize: 11.5 }}>{d.valid_from || 'Now'} &rarr; {d.valid_until || 'No expiry'}</td>
                        <td>{d.redemption_count || 0}{d.max_redemptions ? ` / ${d.max_redemptions}` : ''}</td>
                        <td><span className={`badge-pill ${d.is_active ? 'status-resolved' : 'status-closed'}`}>{d.is_active ? 'Active' : 'Inactive'}</span></td>
                        <td>
                          <button
                            type="button"
                            className="btn-danger-sm"
                            onClick={async () => {
                              await apiDelete(`/api/saas/discounts/${d.id}`);
                              addToast('Coupon deleted.', 'success');
                              loadAll();
                            }}
                          >
                            <Trash2 size={12} />
                          </button>
                        </td>
                      </tr>
                    ))
                  )}
                </tbody>
              </table>
            </div>
          </section>
        </div>
      )}

      {/* TAB 4: ORGANIZATION PLAN ASSIGNMENT & USAGE */}
      {tab === 'assign' && (
        <div className="saas-two-col">
          <section className="card panel">
            <h2 className="panel-title" style={{ marginBottom: 12 }}>Assign / Upgrade / Downgrade Plan</h2>
            <form onSubmit={handleAssignOrgPlan}>
              <div className="form-group">
                <label className="form-label">Organization *</label>
                <select className="form-control" value={assignCid} onChange={(e) => setAssignCid(e.target.value)} required>
                  {(data.companies || []).map((c) => <option key={c.id} value={c.id}>{c.name} (Current: {c.plan_name || 'None'})</option>)}
                </select>
              </div>
              <div className="form-grid">
                <div className="form-group">
                  <label className="form-label">Target Plan *</label>
                  <select className="form-control" value={assignPlanId} onChange={(e) => { setAssignPlanId(e.target.value); setDiscountPreview(null); }} required>
                    {activePlansForCompare.map((p) => (
                      <option key={p.id} value={p.id}>
                        {p.name} ({p.is_custom_pricing ? 'Custom Pricing' : formatINR(assignCycle === 'yearly' ? (p.yearly_price || p.price * 10) : p.price)})
                      </option>
                    ))}
                  </select>
                </div>
                <div className="form-group">
                  <label className="form-label">Billing Cycle</label>
                  <select className="form-control" value={assignCycle} onChange={(e) => { setAssignCycle(e.target.value); setDiscountPreview(null); }}>
                    <option value="monthly">Monthly</option>
                    <option value="yearly">Yearly</option>
                  </select>
                </div>
              </div>
              <div className="form-grid">
                <div className="form-group">
                  <label className="form-label">Subscription State</label>
                  <select className="form-control" value={assignStatus} onChange={(e) => setAssignStatus(e.target.value)}>
                    <option value="active">Active Paid</option>
                    <option value="trialing">Free Trial (Auto-sets Trial Expiry)</option>
                    <option value="suspended">Suspended</option>
                  </select>
                </div>
                {selectedAssignPlan?.is_custom_pricing && (
                  <div className="form-group">
                    <label className="form-label">Negotiated Enterprise Price (INR)</label>
                    <input type="number" step="0.01" min={0} className="form-control" value={assignCustomInr} onChange={(e) => setAssignCustomInr(e.target.value)} placeholder="e.g., 14999" />
                  </div>
                )}
              </div>
              <div className="form-group">
                <label className="form-label">Promotional Coupon Code (Optional)</label>
                <div style={{ display: 'flex', gap: 8 }}>
                  <input className="form-control" value={assignDiscount} onChange={(e) => setAssignDiscount(e.target.value.toUpperCase())} placeholder="WELCOME20" />
                  <button type="button" className="btn-secondary" onClick={handlePreviewDiscount}>Apply</button>
                </div>
                {discountPreview && (
                  <div className="alert alert-success" style={{ marginTop: 8 }}>
                    Original: {formatINR(discountPreview.original_inr)} &minus; Discount: {formatINR(discountPreview.discount_inr)} = <strong>{formatINR(discountPreview.final_inr)}</strong>
                  </div>
                )}
              </div>
              <label className="check-row"><input type="checkbox" checked={assignRecordInvoice} onChange={(e) => setAssignRecordInvoice(e.target.checked)} /> Generate pending INR invoice automatically</label>
              <label className="check-row"><input type="checkbox" checked={assignForceDowngrade} onChange={(e) => setAssignForceDowngrade(e.target.checked)} /> Override usage downgrade safety block</label>
              <button type="submit" className="btn-primary" disabled={assignBusy}><Check size={14} /> {assignBusy ? 'Assigning...' : 'Save Plan Assignment'}</button>
            </form>
          </section>

          <section className="card saas-table-card">
            <h2 className="panel-title" style={{ marginBottom: 12 }}>Organization Subscriptions &amp; Live Usage</h2>
            <div className="table-responsive">
              <table className="data-table">
                <thead><tr><th>Organization</th><th>Plan / Cycle</th><th>Status / Trial</th><th>Usage Quotas</th></tr></thead>
                <tbody>
                  {(data.subscriptions || []).map((s) => (
                    <tr key={s.id}>
                      <td><strong>{s.company_name}</strong>{s.discount_code && <div className="muted-cell">Coupon: <code>{s.discount_code}</code></div>}</td>
                      <td>
                        <strong>{s.plan_name}</strong> ({s.billing_cycle || 'monthly'})
                        <div className="muted-cell">{s.is_custom_pricing ? (s.custom_price_inr ? formatINR(s.custom_price_inr) : 'Custom Pricing') : formatINR(s.billing_cycle === 'yearly' ? (s.yearly_price || s.plan_price * 10) : s.plan_price)}</div>
                      </td>
                      <td>
                        <span className={`badge-pill ${s.status === 'active' ? 'status-resolved' : 'status-pending'}`}>{s.status}</span>
                        {s.trial_ends_on && <div className="muted-cell">Trial ends {s.trial_ends_on}</div>}
                      </td>
                      <td style={{ fontSize: 11.5 }}>
                        <div>Seats: <strong>{s.used_seats}</strong> / {s.seat_limit} (Emp {s.used_employees}/{s.employee_limit}, Tech {s.used_technicians}/{s.technician_limit})</div>
                        <div>Tickets: <strong>{s.used_tickets}</strong> / {s.ticket_limit} &bull; AI Calls: <strong>{s.used_ai_calls}</strong> / {s.ai_chatbot_limit}</div>
                      </td>
                    </tr>
                  ))}
                </tbody>
              </table>
            </div>
          </section>
        </div>
      )}

      {/* TAB 5: PLAN HISTORY */}
      {tab === 'history' && (
        <section className="card saas-table-card">
          <div className="panel-header">
            <div>
              <h2 className="panel-title">Plan Pricing &amp; Configuration History ({(data.history || []).length})</h2>
              <p className="panel-caption">Audit log of all plan creations, INR pricing updates, and activations.</p>
            </div>
          </div>
          <div className="table-responsive">
            <table className="data-table">
              <thead><tr><th>Plan</th><th>Change Type</th><th>Summary</th><th>Changed By</th><th>Timestamp</th></tr></thead>
              <tbody>
                {(data.history || []).length === 0 ? (
                  <tr><td colSpan={5} className="empty-state">No plan changes recorded yet.</td></tr>
                ) : (
                  data.history.map((h) => (
                    <tr key={h.id}>
                      <td><strong>{h.plan_name}</strong> <span className="plan-code">{h.plan_code}</span></td>
                      <td><span className="badge-pill">{h.change_type}</span></td>
                      <td>{h.summary}</td>
                      <td>{h.changed_by || 'Super Admin'}</td>
                      <td>{formatDateTime(h.created_at)}</td>
                    </tr>
                  ))
                )}
              </tbody>
            </table>
          </div>
        </section>
      )}

      {/* TAB 6: SUBSCRIPTION ANALYTICS */}
      {tab === 'analytics' && (
        <div style={{ display: 'flex', flexDirection: 'column', gap: 16 }}>
          <div className="saas-charts-grid">
            <section className="chart-box-saas">
              <h2 className="panel-title">Active Subscriptions by Plan</h2>
              <div className="chart-wrap-saas"><ChartBox type="bar" data={subChart} height={220} /></div>
            </section>
            <section className="chart-box-saas">
              <h2 className="panel-title">Collected Revenue by Plan (INR)</h2>
              <div className="chart-wrap-saas"><ChartBox type="bar" data={revChart} height={220} /></div>
            </section>
          </div>
          <section className="card saas-table-card">
            <h2 className="panel-title" style={{ marginBottom: 10 }}>Plan Performance Summary (INR)</h2>
            <div className="table-responsive">
              <table className="data-table">
                <thead><tr><th>Plan</th><th>Active Orgs</th><th>Trial Orgs</th><th>Estimated MRR</th><th>Collected Revenue</th></tr></thead>
                <tbody>
                  {breakdown.map((b) => (
                    <tr key={b.plan_id}>
                      <td><strong>{b.plan_name}</strong> <span className="plan-code">{b.plan_code}</span></td>
                      <td>{b.active_count}</td>
                      <td>{b.trial_count}</td>
                      <td>{formatINR(b.estimated_mrr_inr)}</td>
                      <td><strong>{formatINR(b.collected_revenue_inr)}</strong></td>
                    </tr>
                  ))}
                </tbody>
              </table>
            </div>
          </section>
        </div>
      )}

      <ConfirmModal
        open={Boolean(confirmState)}
        title="Delete Subscription Plan"
        message={`Attempt to permanently delete "${confirmState?.target?.name}"? Plans linked to active or historical subscriptions cannot be deleted and should be deactivated instead.`}
        confirmLabel="Delete Plan"
        onCancel={() => setConfirmState(null)}
        onConfirm={async () => {
          try {
            await apiDelete(`/api/saas/plans/${confirmState.target.id}`);
            addToast('Plan deleted.', 'success');
            setConfirmState(null);
            loadAll();
          } catch (err) {
            addToast(err.message || 'Cannot delete active plan.', 'error');
            setConfirmState(null);
          }
        }}
      />
    </SaasLayout>
  );
}

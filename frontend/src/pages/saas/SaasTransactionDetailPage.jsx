import React, { useCallback, useEffect, useState } from 'react';
import { Link, useParams } from 'react-router-dom';
import {
  ArrowLeft,
  Bell,
  CheckCircle2,
  CreditCard,
  RotateCcw,
  ShieldCheck,
  XCircle,
} from 'lucide-react';
import { apiGet, apiPost } from '../../api/client';
import { useAuth } from '../../context/AuthContext';
import SaasLayout from '../../components/SaasLayout';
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

export default function SaasTransactionDetailPage() {
  const { txnId } = useParams();
  const { addToast } = useAuth();
  const [data, setData] = useState(null);
  const [loading, setLoading] = useState(true);
  const [busy, setBusy] = useState(false);

  const [refundOpen, setRefundOpen] = useState(false);
  const [refundAmount, setRefundAmount] = useState('');
  const [refundReason, setRefundReason] = useState('');

  const [verifyOpen, setVerifyOpen] = useState(false);
  const [verifyOrder, setVerifyOrder] = useState('');
  const [verifyPayment, setVerifyPayment] = useState('');
  const [verifySig, setVerifySig] = useState('');

  const loadTxn = useCallback(() => {
    setLoading(true);
    apiGet(`/api/saas/billing/transactions/${txnId}`)
      .then((res) => {
        setData(res);
        setRefundAmount(String(res.refundable_remaining_inr ?? res.transaction?.amount_inr ?? ''));
        setVerifyOrder(res.transaction?.gateway_order_id || '');
        setVerifyPayment(res.transaction?.gateway_payment_id || '');
      })
      .catch((e) => addToast(e.message, 'error'))
      .finally(() => setLoading(false));
  }, [txnId, addToast]);

  useEffect(() => {
    loadTxn();
  }, [loadTxn]);

  const txn = data?.transaction;
  const refunds = data?.refunds || [];
  const taxCfg = data?.tax_config || {};

  const runAction = async (url, payload, onDone) => {
    setBusy(true);
    try {
      const res = await apiPost(url, payload);
      addToast(res.message || 'Updated.', 'success');
      if (onDone) onDone();
      loadTxn();
    } catch (err) {
      addToast(err.message, 'error');
    } finally {
      setBusy(false);
    }
  };

  return (
    <SaasLayout breadcrumb={txn ? `Billing / ${txn.transaction_ref}` : 'Transaction Detail'}>
      <div className="page-header">
        <div>
          <p className="eyebrow">Payment Transaction Detail</p>
          <h1 className="page-title">{txn ? txn.transaction_ref : `Transaction #${txnId}`}</h1>
          <p className="page-subtitle">Immutable INR payment ledger record, GST breakdown, gateway verification state, and refund tracking.</p>
        </div>
        <div className="page-actions">
          <Link to="/saas/billing" className="btn-secondary"><ArrowLeft size={14} /> Billing &amp; Payments</Link>
          {txn?.billing_record_id && (
            <Link to={`/saas/invoices/${txn.billing_record_id}`} className="btn-secondary">
              View INV-{txn.billing_record_id}
            </Link>
          )}
          {txn?.status === 'successful' && Number(data?.refundable_remaining_inr || 0) > 0 && (
            <button type="button" className="btn-danger" onClick={() => setRefundOpen(true)}>
              <XCircle size={14} /> Initiate Refund
            </button>
          )}
        </div>
      </div>

      {loading && <section className="card panel">Loading transaction details...</section>}

      {!loading && txn && (
        <>
          <div className="stats-grid" style={{ marginBottom: 16 }}>
            <div className="stat-card">
              <span className="stat-label">Total Amount (INR)</span>
              <span className="stat-value">{formatINR(txn.amount_inr)}</span>
              <span className="stat-note">
                Subtotal {formatINR(txn.subtotal_inr ?? txn.amount_inr)} · GST {txn.gst_rate ?? 0}% ({formatINR(txn.gst_amount_inr || 0)})
              </span>
            </div>
            <div className="stat-card">
              <span className="stat-label">Payment Status</span>
              <span style={{ marginTop: 4 }}>
                <span className={`badge-pill ${TXN_BADGE[txn.status] || 'status-pending'}`} style={{ fontSize: 13 }}>
                  {txn.status}
                </span>
              </span>
              <span className="stat-note" style={{ marginTop: 6 }}>{formatDateTime(txn.paid_at || txn.created_at)}</span>
            </div>
            <div className="stat-card">
              <span className="stat-label">Verification &amp; Security</span>
              <span className="stat-value" style={{ fontSize: 16 }}>
                {txn.gateway_signature_verified ? 'HMAC Signature Verified' : (txn.verification_source || 'unverified').replace(/_/g, ' ')}
              </span>
              <span className="stat-note">Provider: {txn.gateway_provider}</span>
            </div>
            <div className="stat-card">
              <span className="stat-label">Refundable Balance</span>
              <span className="stat-value">{formatINR(data.refundable_remaining_inr || 0)}</span>
              <span className="stat-note">Total refunded/pending: {formatINR(data.refunded_total_inr || 0)}</span>
            </div>
          </div>

          <div className="saas-grid-2" style={{ marginBottom: 16 }}>
            <section className="card panel">
              <h2 className="panel-title" style={{ marginBottom: 12 }}>
                <CreditCard size={15} style={{ marginRight: 6, verticalAlign: '-2px' }} />Transaction &amp; Subscription References
              </h2>
              <div className="sub-meta-list">
                <div><span>Transaction Reference</span><strong><code>{txn.transaction_ref}</code></strong></div>
                <div><span>Organization</span><strong><Link to={`/saas/subscriptions/${txn.company_id}`}>{txn.company_name}</Link></strong></div>
                <div><span>Subscription Plan</span><strong>{txn.plan_name || 'Platform Charge'} ({txn.subscription_status || 'N/A'})</strong></div>
                <div><span>Payment Method</span><strong style={{ textTransform: 'uppercase' }}>{(txn.payment_method || '').replace('_', ' ')}</strong></div>
                <div><span>Masked Reference / UTR</span><strong>{txn.payment_method_hint || '-'}</strong></div>
                <div><span>Gateway Payment ID</span><strong>{txn.gateway_payment_id || '-'}</strong></div>
                <div><span>Gateway Order ID</span><strong>{txn.gateway_order_id || '-'}</strong></div>
                <div><span>Reconciliation</span><strong>{txn.reconciliation_status || 'unmatched'}</strong></div>
                <div><span>Tax Mode / SAC</span><strong>{(taxCfg.tax_mode || 'cgst_sgst').toUpperCase()} · SAC {taxCfg.sac_code || '998314'}</strong></div>
                <div><span>Created By</span><strong>{txn.created_by || 'System'}</strong></div>
              </div>

              {(txn.status === 'failed' || txn.status === 'overdue' || txn.status === 'pending') && (
                <div style={{ display: 'flex', flexWrap: 'wrap', gap: 8, marginTop: 14, paddingTop: 14, borderTop: '1px solid var(--saas-border)' }}>
                  {txn.status === 'pending' && txn.gateway_provider === 'razorpay' && (
                    <button type="button" className="btn-primary btn-sm" onClick={() => setVerifyOpen(true)}>
                      <ShieldCheck size={13} /> Verify Gateway Signature
                    </button>
                  )}
                  <button
                    type="button"
                    className="btn-secondary btn-sm"
                    disabled={busy}
                    onClick={() => runAction(`/api/saas/billing/transactions/${txn.id}/retry`, { action: 'send_retry_notice' })}
                  >
                    <Bell size={13} /> Send Payment Alert
                  </button>
                  <button
                    type="button"
                    className="btn-secondary btn-sm"
                    disabled={busy}
                    onClick={() => runAction(`/api/saas/billing/transactions/${txn.id}/retry`, { action: 'queue_retry' })}
                  >
                    <RotateCcw size={13} /> Queue Retry ({txn.retry_count || 0})
                  </button>
                </div>
              )}
            </section>

            <section className="card saas-table-card">
              <h2 className="panel-title" style={{ marginBottom: 12 }}>Refund History for {txn.transaction_ref}</h2>
              <div className="table-responsive">
                <table className="data-table">
                  <thead><tr><th>Refund Ref</th><th>Amount (INR)</th><th>Reason</th><th>Status</th><th>Date</th></tr></thead>
                  <tbody>
                    {refunds.length === 0 && (
                      <tr><td colSpan={5} className="empty-cell">No refund requests submitted for this transaction.</td></tr>
                    )}
                    {refunds.map((rf) => (
                      <tr key={rf.id}>
                        <td><code>{rf.refund_ref}</code></td>
                        <td><strong>{formatINR(rf.amount_inr)}</strong></td>
                        <td>{rf.reason}</td>
                        <td><span className={`badge-pill ${REFUND_BADGE[rf.status] || 'status-pending'}`}>{rf.status}</span></td>
                        <td>{formatDateTime(rf.created_at)}</td>
                      </tr>
                    ))}
                  </tbody>
                </table>
              </div>
            </section>
          </div>
        </>
      )}

      {refundOpen && txn && (
        <div className="saas-modal-backdrop show" role="dialog" aria-modal="true" onClick={(e) => { if (e.target === e.currentTarget && !busy) setRefundOpen(false); }}>
          <div className="saas-modal-card" style={{ maxWidth: 440 }}>
            <h3 style={{ marginBottom: 8, fontSize: 17, fontWeight: 700 }}>Initiate Refund Request</h3>
            <div style={{ display: 'grid', gap: 10 }}>
              <div>
                <label className="form-label">Refund Amount (INR · Max {formatINR(data.refundable_remaining_inr)})</label>
                <input type="number" step="0.01" min="1" max={data.refundable_remaining_inr} className="form-control" value={refundAmount} onChange={(e) => setRefundAmount(e.target.value)} />
              </div>
              <div>
                <label className="form-label">Reason *</label>
                <textarea className="form-control" rows={3} value={refundReason} onChange={(e) => setRefundReason(e.target.value)} />
              </div>
            </div>
            <div style={{ display: 'flex', justifyContent: 'flex-end', gap: 8, marginTop: 18 }}>
              <button type="button" className="btn-secondary" disabled={busy} onClick={() => setRefundOpen(false)}>Cancel</button>
              <button
                type="button"
                className="btn-danger"
                disabled={busy || !refundReason.trim()}
                onClick={() => runAction(`/api/saas/billing/transactions/${txn.id}/refund`, { amount_inr: refundAmount, reason: refundReason }, () => { setRefundOpen(false); setRefundReason(''); })}
              >
                Submit Refund
              </button>
            </div>
          </div>
        </div>
      )}

      {verifyOpen && txn && (
        <div className="saas-modal-backdrop show" role="dialog" aria-modal="true" onClick={(e) => { if (e.target === e.currentTarget && !busy) setVerifyOpen(false); }}>
          <div className="saas-modal-card" style={{ maxWidth: 460 }}>
            <h3 style={{ marginBottom: 8, fontSize: 17, fontWeight: 700 }}>Verify Gateway Payment Signature</h3>
            <div style={{ display: 'grid', gap: 10 }}>
              <div><label className="form-label">Gateway Order ID</label><input className="form-control" value={verifyOrder} onChange={(e) => setVerifyOrder(e.target.value)} /></div>
              <div><label className="form-label">Gateway Payment ID</label><input className="form-control" value={verifyPayment} onChange={(e) => setVerifyPayment(e.target.value)} /></div>
              <div><label className="form-label">HMAC Signature</label><input className="form-control" value={verifySig} onChange={(e) => setVerifySig(e.target.value)} /></div>
            </div>
            <div style={{ display: 'flex', justifyContent: 'flex-end', gap: 8, marginTop: 18 }}>
              <button type="button" className="btn-secondary" disabled={busy} onClick={() => setVerifyOpen(false)}>Cancel</button>
              <button
                type="button"
                className="btn-primary"
                disabled={busy}
                onClick={() => runAction('/api/saas/billing/verify-gateway', {
                  transaction_id: txn.id,
                  billing_record_id: txn.billing_record_id || undefined,
                  razorpay_order_id: verifyOrder,
                  razorpay_payment_id: verifyPayment,
                  razorpay_signature: verifySig,
                }, () => setVerifyOpen(false))}
              >
                <CheckCircle2 size={13} /> Verify
              </button>
            </div>
          </div>
        </div>
      )}
    </SaasLayout>
  );
}

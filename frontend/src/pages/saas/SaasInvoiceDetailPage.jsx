import React, { useCallback, useEffect, useState } from 'react';
import { Link, useParams } from 'react-router-dom';
import {
  ArrowLeft,
  CheckCircle2,
  CreditCard,
  Download,
  Edit3,
  FileText,
  History,
  Mail,
  Printer,
  RefreshCw,
  Send,
  XCircle,
} from 'lucide-react';
import { apiGet, apiPost, apiPut } from '../../api/client';
import { useAuth } from '../../context/AuthContext';
import SaasLayout from '../../components/SaasLayout';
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

export default function SaasInvoiceDetailPage() {
  const { id } = useParams();
  const { addToast } = useAuth();
  const [data, setData] = useState(null);
  const [loading, setLoading] = useState(true);
  const [busy, setBusy] = useState(false);

  const [editModal, setEditModal] = useState(null);
  const [creditModal, setCreditModal] = useState(null);
  const [emailModal, setEmailModal] = useState(null);
  const [cancelModal, setCancelModal] = useState(null);

  const loadDetail = useCallback(() => {
    setLoading(true);
    apiGet(`/api/saas/invoices/${id}`)
      .then(setData)
      .catch((e) => addToast(e.message, 'error'))
      .finally(() => setLoading(false));
  }, [id, addToast]);

  useEffect(() => {
    loadDetail();
  }, [loadDetail]);

  const record = data?.record;
  const taxCfg = data?.tax_config || {};
  const txns = data?.transactions || [];
  const creditNotes = data?.credit_notes || [];
  const activity = data?.activity || [];
  const effStatus = record?.effective_status || record?.status || 'issued';

  const runAction = async (fn, onDone) => {
    setBusy(true);
    try {
      const res = await fn();
      addToast(res.message || 'Updated.', 'success');
      if (onDone) onDone();
      loadDetail();
    } catch (err) {
      addToast(err.message, 'error');
    } finally {
      setBusy(false);
    }
  };

  return (
    <SaasLayout breadcrumb={record ? `Invoices / ${record.invoice_number}` : `Invoice #${id}`}>
      <div className="page-header no-print">
        <div>
          <p className="eyebrow">Organization Invoice Detail</p>
          <h1 className="page-title">{record ? record.invoice_number : `Invoice INV-${id}`}</h1>
          <p className="page-subtitle">Complete INR &amp; GST breakdown, printable invoice preview, linked payment records, credit notes, and timeline.</p>
        </div>
        <div className="page-actions">
          <Link to="/saas/invoices" className="btn-secondary"><ArrowLeft size={14} /> All Invoices</Link>
          {record && (
            <>
              <button type="button" className="btn-secondary" onClick={() => window.print()}>
                <Printer size={14} /> Print
              </button>
              <a href={`/saas/invoices/${record.id}/pdf`} className="btn-primary">
                <Download size={14} /> Download PDF
              </a>
              {effStatus === 'draft' && (
                <>
                  <button
                    type="button"
                    className="btn-secondary"
                    onClick={() => setEditModal({
                      plan_price_inr: String(record.plan_price_inr ?? record.subtotal_inr ?? record.amount),
                      discount_inr: String(record.discount_inr || 0),
                      additional_charges_inr: String(record.additional_charges_inr || 0),
                      apply_gst: Number(record.gst_rate || 0) > 0,
                      gst_rate: String(record.gst_rate ?? 18),
                      due_on: String(record.due_on || '').slice(0, 10),
                      description: record.description || '',
                      notes: record.notes || '',
                    })}
                  >
                    <Edit3 size={14} /> Edit Draft
                  </button>
                  <button
                    type="button"
                    className="btn-primary"
                    disabled={busy}
                    onClick={() => runAction(() => apiPost(`/api/saas/invoices/${record.id}/action`, { action: 'issue' }))}
                  >
                    <Send size={14} /> Issue Invoice
                  </button>
                </>
              )}
              {effStatus !== 'draft' && effStatus !== 'canceled' && (
                <>
                  <button
                    type="button"
                    className="btn-secondary"
                    onClick={() => setEmailModal({
                      recipient_email: record.billing_email_snapshot || record.billing_email || record.admin_email || '',
                    })}
                  >
                    <Mail size={14} /> Email
                  </button>
                  <button
                    type="button"
                    className="btn-secondary"
                    onClick={() => setCreditModal({
                      amount_inr: String(record.amount || ''),
                      note_type: 'credit_note',
                      reason: '',
                    })}
                  >
                    <FileText size={14} /> Credit Note
                  </button>
                </>
              )}
              {txns.some((t) => t.status === 'successful') && (
                <button
                  type="button"
                  className="btn-secondary"
                  disabled={busy}
                  onClick={() => runAction(() => apiPost(`/api/saas/invoices/${record.id}/action`, { action: 'sync_payment_status' }))}
                >
                  <RefreshCw size={14} /> Sync Verified Payments
                </button>
              )}
              {effStatus !== 'paid' && effStatus !== 'refunded' && effStatus !== 'canceled' && (
                <button type="button" className="btn-danger" onClick={() => setCancelModal({ reason: '' })}>
                  <XCircle size={14} /> Cancel
                </button>
              )}
            </>
          )}
        </div>
      </div>

      {loading && <section className="card panel">Loading invoice details...</section>}

      {!loading && record && (
        <>
          {/* Printable Invoice Preview Document */}
          <section className="card panel invoice-sheet" style={{ marginBottom: 16 }}>
            <div style={{ display: 'flex', justifyContent: 'space-between', flexWrap: 'wrap', gap: 16, borderBottom: '1px solid var(--saas-border)', paddingBottom: 16, marginBottom: 16 }}>
              <div>
                <h2 style={{ fontSize: 19, fontWeight: 700, marginBottom: 4 }}>
                  {taxCfg.legal_name || data.settings?.platform_name || 'SmartDesk AI Technologies'}
                </h2>
                <div className="muted-cell">
                  {taxCfg.gstin ? `Supplier GSTIN: ${taxCfg.gstin} · ` : ''}
                  State: {taxCfg.platform_state || 'Maharashtra'} &bull; SAC {taxCfg.sac_code || '998314'}
                </div>
                <div className="muted-cell">{data.settings?.support_email}</div>
              </div>
              <div style={{ textAlign: 'right' }}>
                <div style={{ fontSize: 18, fontWeight: 700 }}><code>{record.invoice_number}</code></div>
                <span className={`badge-pill ${INV_BADGE[effStatus] || 'status-pending'}`} style={{ marginTop: 4 }}>
                  {effStatus.replace('_', ' ')}
                </span>
                <div className="muted-cell" style={{ marginTop: 6 }}>
                  Issued: {record.issued_on} &bull; Due: {record.due_on || 'Upon Receipt'}
                </div>
              </div>
            </div>

            <div className="saas-grid-2" style={{ marginBottom: 18 }}>
              <div>
                <p className="eyebrow" style={{ marginBottom: 4 }}>Billed To</p>
                <strong>{record.company_name}</strong>
                <div className="muted-cell">{record.billing_address_snapshot || record.billing_address || 'Billing address not configured'}</div>
                <div className="muted-cell">
                  State: {record.company_state_snapshot || record.billing_state || '-'} &bull; GSTIN: {record.company_gstin_snapshot || record.billing_gstin || 'N/A'}
                </div>
                <div className="muted-cell">Contact: {record.billing_email_snapshot || record.billing_email || record.admin_email || '-'}</div>
              </div>
              <div>
                <p className="eyebrow" style={{ marginBottom: 4 }}>Subscription &amp; Billing Period</p>
                <div><strong>Plan:</strong> {record.plan_name || 'Custom / Platform Charge'} {record.billing_cycle ? `(${record.billing_cycle})` : ''}</div>
                <div className="muted-cell">
                  Period: {record.billing_period_start || '-'} to {record.billing_period_end || '-'}
                </div>
                {record.cancellation_reason && (
                  <div className="muted-cell" style={{ color: '#dc2626', marginTop: 4 }}>
                    Cancelled Reason: {record.cancellation_reason}
                  </div>
                )}
              </div>
            </div>

            <div className="table-responsive" style={{ marginBottom: 14 }}>
              <table className="data-table">
                <thead><tr><th>Line Item / Component</th><th style={{ textAlign: 'right' }}>Amount (INR)</th></tr></thead>
                <tbody>
                  <tr>
                    <td>{record.description || 'Platform Subscription'}</td>
                    <td style={{ textAlign: 'right' }}>{formatINR(record.plan_price_inr)}</td>
                  </tr>
                  {Number(record.discount_inr) > 0 && (
                    <tr>
                      <td>Promotional / Plan Discount</td>
                      <td style={{ textAlign: 'right', color: '#16a34a' }}>- {formatINR(record.discount_inr)}</td>
                    </tr>
                  )}
                  {Number(record.additional_charges_inr) > 0 && (
                    <tr>
                      <td>Additional Charges</td>
                      <td style={{ textAlign: 'right' }}>{formatINR(record.additional_charges_inr)}</td>
                    </tr>
                  )}
                  <tr>
                    <td><strong>Taxable Subtotal</strong></td>
                    <td style={{ textAlign: 'right' }}><strong>{formatINR(record.subtotal_inr)}</strong></td>
                  </tr>
                  {Number(record.igst_inr) > 0 ? (
                    <tr>
                      <td>IGST ({record.gst_rate}%)</td>
                      <td style={{ textAlign: 'right' }}>{formatINR(record.igst_inr)}</td>
                    </tr>
                  ) : Number(record.gst_amount_inr) > 0 ? (
                    <>
                      <tr>
                        <td>CGST ({(Number(record.gst_rate || 0) / 2).toFixed(1)}%)</td>
                        <td style={{ textAlign: 'right' }}>{formatINR(record.cgst_inr > 0 ? record.cgst_inr : record.gst_amount_inr / 2)}</td>
                      </tr>
                      <tr>
                        <td>SGST ({(Number(record.gst_rate || 0) / 2).toFixed(1)}%)</td>
                        <td style={{ textAlign: 'right' }}>{formatINR(record.sgst_inr > 0 ? record.sgst_inr : record.gst_amount_inr / 2)}</td>
                      </tr>
                    </>
                  ) : null}
                  <tr>
                    <td style={{ fontSize: 15 }}><strong>Final Payable Total</strong></td>
                    <td style={{ textAlign: 'right', fontSize: 16 }}><strong>{formatINR(record.amount)}</strong></td>
                  </tr>
                  <tr>
                    <td>Verified Payments Applied</td>
                    <td style={{ textAlign: 'right', color: '#16a34a' }}>- {formatINR(record.paid_inr)}</td>
                  </tr>
                  {Number(record.credit_applied_inr) > 0 && (
                    <tr>
                      <td>Credit Notes / Adjustments Applied</td>
                      <td style={{ textAlign: 'right', color: '#2563eb' }}>- {formatINR(record.credit_applied_inr)}</td>
                    </tr>
                  )}
                  <tr>
                    <td><strong>Outstanding Balance Due</strong></td>
                    <td style={{ textAlign: 'right', color: record.balance_due_inr > 0 ? '#d97706' : '#16a34a' }}>
                      <strong>{formatINR(record.balance_due_inr)}</strong>
                    </td>
                  </tr>
                </tbody>
              </table>
            </div>
            {record.notes && <div className="muted-cell">Notes: {record.notes}</div>}
          </section>

          <div className="saas-grid-2 no-print">
            <div style={{ display: 'grid', gap: 16 }}>
              <section className="card saas-table-card">
                <h2 className="panel-title" style={{ marginBottom: 12 }}>
                  <CreditCard size={15} style={{ marginRight: 6, verticalAlign: '-2px' }} />Linked Payment Transactions
                </h2>
                <div className="table-responsive">
                  <table className="data-table">
                    <thead><tr><th>Txn Ref</th><th>Method</th><th>Amount</th><th>Status</th></tr></thead>
                    <tbody>
                      {txns.length === 0 && <tr><td colSpan={4} className="empty-cell">No verified or pending payment transactions linked yet.</td></tr>}
                      {txns.map((t) => (
                        <tr key={t.id}>
                          <td><Link to={`/saas/billing/transactions/${t.id}`}><code>{t.transaction_ref}</code></Link></td>
                          <td style={{ textTransform: 'uppercase' }}>{(t.payment_method || '').replace('_', ' ')}</td>
                          <td><strong>{formatINR(t.amount_inr)}</strong></td>
                          <td><span className={`badge-pill ${t.status === 'successful' ? 'status-resolved' : 'status-pending'}`}>{t.status}</span></td>
                        </tr>
                      ))}
                    </tbody>
                  </table>
                </div>
              </section>

              <section className="card saas-table-card">
                <h2 className="panel-title" style={{ marginBottom: 12 }}>Credit Notes &amp; Adjustments</h2>
                <div className="table-responsive">
                  <table className="data-table">
                    <thead><tr><th>Credit Note #</th><th>Amount</th><th>Reason</th><th>Date</th></tr></thead>
                    <tbody>
                      {creditNotes.length === 0 && <tr><td colSpan={4} className="empty-cell">No credit notes issued for this invoice.</td></tr>}
                      {creditNotes.map((cn) => (
                        <tr key={cn.id}>
                          <td><code>{cn.credit_note_number}</code></td>
                          <td><strong>{formatINR(cn.amount_inr)}</strong></td>
                          <td>{cn.reason}</td>
                          <td>{formatDateTime(cn.created_at)}</td>
                        </tr>
                      ))}
                    </tbody>
                  </table>
                </div>
              </section>
            </div>

            <section className="card panel">
              <h2 className="panel-title" style={{ marginBottom: 14 }}>
                <History size={15} style={{ marginRight: 6, verticalAlign: '-2px' }} />Invoice Activity Timeline
              </h2>
              {activity.length === 0 ? (
                <p className="muted-cell">No activity log entries recorded for this invoice yet.</p>
              ) : (
                <div className="sub-timeline">
                  {activity.map((a) => (
                    <div key={a.id} className="sub-timeline-item">
                      <div className="sub-timeline-dot" />
                      <div className="sub-timeline-body">
                        <div style={{ display: 'flex', justifyContent: 'space-between', gap: 8 }}>
                          <strong style={{ textTransform: 'capitalize' }}>{(a.action || '').replace(/_/g, ' ')}</strong>
                          <span className="muted-cell">{formatDateTime(a.created_at)}</span>
                        </div>
                        <div style={{ fontSize: 12.5, marginTop: 3 }}>{a.details}</div>
                        <div className="muted-cell">By {a.actor_name || 'Super Admin'}</div>
                      </div>
                    </div>
                  ))}
                </div>
              )}
            </section>
          </div>
        </>
      )}

      {/* Edit Draft Modal */}
      {editModal && (
        <div className="saas-modal-backdrop show" role="dialog" aria-modal="true" onClick={(e) => { if (e.target === e.currentTarget && !busy) setEditModal(null); }}>
          <div className="saas-modal-card" style={{ maxWidth: 480 }}>
            <h3 style={{ marginBottom: 8, fontSize: 17, fontWeight: 700 }}>Edit Draft Invoice</h3>
            <div style={{ display: 'grid', gap: 10 }}>
              <div style={{ display: 'grid', gridTemplateColumns: '1fr 1fr 1fr', gap: 8 }}>
                <div><label className="form-label">Base INR</label><input type="number" step="0.01" className="form-control" value={editModal.plan_price_inr} onChange={(e) => setEditModal({ ...editModal, plan_price_inr: e.target.value })} /></div>
                <div><label className="form-label">Discount</label><input type="number" step="0.01" className="form-control" value={editModal.discount_inr} onChange={(e) => setEditModal({ ...editModal, discount_inr: e.target.value })} /></div>
                <div><label className="form-label">Extra</label><input type="number" step="0.01" className="form-control" value={editModal.additional_charges_inr} onChange={(e) => setEditModal({ ...editModal, additional_charges_inr: e.target.value })} /></div>
              </div>
              <div><label className="form-label">Description</label><input className="form-control" value={editModal.description} onChange={(e) => setEditModal({ ...editModal, description: e.target.value })} /></div>
              <div><label className="form-label">Due Date</label><input type="date" className="form-control" value={editModal.due_on} onChange={(e) => setEditModal({ ...editModal, due_on: e.target.value })} /></div>
            </div>
            <div style={{ display: 'flex', justifyContent: 'flex-end', gap: 8, marginTop: 16 }}>
              <button type="button" className="btn-secondary" disabled={busy} onClick={() => setEditModal(null)}>Cancel</button>
              <button type="button" className="btn-primary" disabled={busy} onClick={() => runAction(() => apiPut(`/api/saas/invoices/${id}`, editModal), () => setEditModal(null))}>
                Save Draft
              </button>
            </div>
          </div>
        </div>
      )}

      {/* Credit Note Modal */}
      {creditModal && (
        <div className="saas-modal-backdrop show" role="dialog" aria-modal="true" onClick={(e) => { if (e.target === e.currentTarget && !busy) setCreditModal(null); }}>
          <div className="saas-modal-card" style={{ maxWidth: 440 }}>
            <h3 style={{ marginBottom: 8, fontSize: 17, fontWeight: 700 }}>Issue Credit Note / Adjustment</h3>
            <div style={{ display: 'grid', gap: 10 }}>
              <div style={{ display: 'grid', gridTemplateColumns: '1fr 1fr', gap: 10 }}>
                <div>
                  <label className="form-label">Type</label>
                  <select className="form-control" value={creditModal.note_type} onChange={(e) => setCreditModal({ ...creditModal, note_type: e.target.value })}>
                    <option value="credit_note">Credit Note</option>
                    <option value="adjustment">Billing Adjustment</option>
                  </select>
                </div>
                <div>
                  <label className="form-label">Amount (INR) *</label>
                  <input type="number" step="0.01" min="1" className="form-control" value={creditModal.amount_inr} onChange={(e) => setCreditModal({ ...creditModal, amount_inr: e.target.value })} />
                </div>
              </div>
              <div>
                <label className="form-label">Reason *</label>
                <textarea className="form-control" rows={3} value={creditModal.reason} onChange={(e) => setCreditModal({ ...creditModal, reason: e.target.value })} />
              </div>
            </div>
            <div style={{ display: 'flex', justifyContent: 'flex-end', gap: 8, marginTop: 16 }}>
              <button type="button" className="btn-secondary" disabled={busy} onClick={() => setCreditModal(null)}>Cancel</button>
              <button type="button" className="btn-primary" disabled={busy || !creditModal.reason.trim()} onClick={() => runAction(() => apiPost(`/api/saas/invoices/${id}/action`, { action: 'credit_note', ...creditModal }), () => setCreditModal(null))}>
                <CheckCircle2 size={13} /> Issue Credit Note
              </button>
            </div>
          </div>
        </div>
      )}

      {/* Email Modal */}
      {emailModal && (
        <div className="saas-modal-backdrop show" role="dialog" aria-modal="true" onClick={(e) => { if (e.target === e.currentTarget && !busy) setEmailModal(null); }}>
          <div className="saas-modal-card" style={{ maxWidth: 420 }}>
            <h3 style={{ marginBottom: 8, fontSize: 17, fontWeight: 700 }}>Email PDF Invoice</h3>
            <label className="form-label">Recipient Email *</label>
            <input type="email" className="form-control" value={emailModal.recipient_email} onChange={(e) => setEmailModal({ ...emailModal, recipient_email: e.target.value })} />
            <div style={{ display: 'flex', justifyContent: 'flex-end', gap: 8, marginTop: 16 }}>
              <button type="button" className="btn-secondary" disabled={busy} onClick={() => setEmailModal(null)}>Cancel</button>
              <button type="button" className="btn-primary" disabled={busy} onClick={() => runAction(() => apiPost(`/api/saas/invoices/${id}/action`, { action: 'email', recipient_email: emailModal.recipient_email }), () => setEmailModal(null))}>
                Send PDF
              </button>
            </div>
          </div>
        </div>
      )}

      {/* Cancel Modal */}
      {cancelModal && (
        <div className="saas-modal-backdrop show" role="dialog" aria-modal="true" onClick={(e) => { if (e.target === e.currentTarget && !busy) setCancelModal(null); }}>
          <div className="saas-modal-card" style={{ maxWidth: 420 }}>
            <h3 style={{ marginBottom: 8, fontSize: 17, fontWeight: 700, color: '#dc2626' }}>Cancel Invoice</h3>
            <textarea className="form-control" rows={3} placeholder="Cancellation reason *" value={cancelModal.reason} onChange={(e) => setCancelModal({ reason: e.target.value })} />
            <div style={{ display: 'flex', justifyContent: 'flex-end', gap: 8, marginTop: 16 }}>
              <button type="button" className="btn-secondary" disabled={busy} onClick={() => setCancelModal(null)}>Back</button>
              <button type="button" className="btn-danger" disabled={busy || !cancelModal.reason.trim()} onClick={() => runAction(() => apiPost(`/api/saas/invoices/${id}/action`, { action: 'cancel', reason: cancelModal.reason }), () => setCancelModal(null))}>
                Confirm Cancel
              </button>
            </div>
          </div>
        </div>
      )}
    </SaasLayout>
  );
}

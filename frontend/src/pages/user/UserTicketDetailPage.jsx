import React, { useCallback, useEffect, useState } from 'react';
import { Link, useParams } from 'react-router-dom';
import { ArrowLeft, Paperclip, Send, Sparkles } from 'lucide-react';
import { apiGet, apiPost } from '../../api/client';
import { useAuth } from '../../context/AuthContext';
import PortalLayout from '../../components/PortalLayout';
import { PriorityBadge, SlaBadge, StatusBadge } from '../../components/StatusBadge';
import { formatDateTime } from '../../utils/format';

export default function UserTicketDetailPage() {
  const { id } = useParams();
  const { addToast, hasPerm } = useAuth();
  const [data, setData] = useState(null);
  const [loading, setLoading] = useState(true);
  const [reply, setReply] = useState('');
  const [posting, setPosting] = useState(false);

  const loadDetail = useCallback(async () => {
    setLoading(true);
    try {
      const res = await apiGet(`/api/tickets/${id}`);
      setData(res);
    } catch (err) {
      addToast(err.message || 'Unable to load ticket details.', 'error');
    } finally {
      setLoading(false);
    }
  }, [id, addToast]);

  useEffect(() => {
    loadDetail();
  }, [loadDetail]);

  const handleReply = async (e) => {
    e.preventDefault();
    if (!reply.trim()) return;
    setPosting(true);
    try {
      const res = await apiPost(`/api/tickets/${id}/comments`, { message: reply.trim() });
      setData((prev) => ({ ...prev, comments: res.comments || prev.comments }));
      setReply('');
      addToast('Reply added to ticket.', 'success');
    } catch (err) {
      addToast(err.message || 'Could not post reply.', 'error');
    } finally {
      setPosting(false);
    }
  };

  const ticket = data?.ticket;
  const attachments = (ticket?.attachments || '').split(',').map((s) => s.trim()).filter(Boolean);

  return (
    <PortalLayout portalRole="user">
      <div className="page-header">
        <div>
          <div className="breadcrumb">
            <Link to="/user/dashboard">My Tickets</Link> &rsaquo; <span>{ticket?.ticket_number || `#${id}`}</span>
          </div>
          <h1 className="page-title">{ticket?.title || 'Ticket Details'}</h1>
        </div>
        <Link to="/user/dashboard" className="btn btn-secondary">
          <ArrowLeft size={15} /> Back to My Tickets
        </Link>
      </div>

      {loading ? (
        <div className="card"><div className="card-body">Loading ticket details...</div></div>
      ) : !ticket ? (
        <div className="card"><div className="card-body">Ticket not found.</div></div>
      ) : (
        <div style={{ display: 'grid', gridTemplateColumns: 'minmax(0, 1.55fr) minmax(260px, 0.85fr)', gap: 18, alignItems: 'start' }}>
          <div style={{ display: 'flex', flexDirection: 'column', gap: 16 }}>
            <section className="card">
              <div className="card-header">
                <h2 className="card-title">Issue Description</h2>
                <div style={{ display: 'flex', gap: 8 }}>
                  <PriorityBadge priority={ticket.priority} />
                  <StatusBadge status={ticket.status} />
                </div>
              </div>
              <div className="card-body">
                <p style={{ whiteSpace: 'pre-wrap', lineHeight: 1.65 }}>{ticket.description}</p>
                {attachments.length > 0 && (
                  <div style={{ marginTop: 14, paddingTop: 12, borderTop: '1px solid var(--border-subtle)' }}>
                    <strong style={{ fontSize: 12.5, display: 'block', marginBottom: 6 }}>Attachments</strong>
                    <div style={{ display: 'flex', gap: 8, flexWrap: 'wrap' }}>
                      {attachments.map((file) => (
                        <a
                          key={file}
                          href={`/attachments/ticket/${ticket.id}/${encodeURIComponent(file)}`}
                          target="_blank"
                          rel="noreferrer"
                          className="btn btn-secondary btn-sm"
                        >
                          <Paperclip size={13} /> {file}
                        </a>
                      ))}
                    </div>
                  </div>
                )}
              </div>
            </section>

            <section className="card">
              <div className="card-header">
                <h2 className="card-title">Conversation History ({(data.comments || []).length})</h2>
              </div>
              <div className="card-body">
                {(data.comments || []).length === 0 ? (
                  <p style={{ color: 'var(--text-secondary)', fontSize: 13 }}>No replies yet.</p>
                ) : (
                  <div style={{ display: 'flex', flexDirection: 'column', gap: 10, marginBottom: 16 }}>
                    {data.comments.map((c) => (
                      <div key={c.id} style={{ padding: 12, borderRadius: 8, background: 'var(--bg-subtle)', border: '1px solid var(--border-subtle)' }}>
                        <div style={{ display: 'flex', justifyContent: 'space-between', fontSize: 12, marginBottom: 4 }}>
                          <strong>{c.user || 'Support Agent'}</strong>
                          <span style={{ color: 'var(--text-secondary)' }}>{formatDateTime(c.created_at)}</span>
                        </div>
                        <div style={{ fontSize: 13.5, whiteSpace: 'pre-wrap' }}>{c.message}</div>
                      </div>
                    ))}
                  </div>
                )}

                {hasPerm('tickets.comments', 'create') && (
                  <form onSubmit={handleReply}>
                    <div className="form-group">
                      <label className="form-label" htmlFor="replyInput">Add a public reply</label>
                      <textarea
                        id="replyInput"
                        className="form-control"
                        rows={3}
                        value={reply}
                        onChange={(e) => setReply(e.target.value)}
                        placeholder="Provide additional context or reply to the support agent..."
                        required
                      />
                    </div>
                    <button type="submit" className="btn btn-primary" disabled={posting}>
                      <Send size={14} /> {posting ? 'Posting...' : 'Send Reply'}
                    </button>
                  </form>
                )}
              </div>
            </section>
          </div>

          <aside style={{ display: 'flex', flexDirection: 'column', gap: 16 }}>
            <section className="card">
              <div className="card-header"><h2 className="card-title">Ticket Metadata</h2></div>
              <div className="card-body" style={{ display: 'flex', flexDirection: 'column', gap: 10, fontSize: 13 }}>
                <div><strong>Ticket ID:</strong> <span className="ticket-id">{ticket.ticket_number || `TCK-${ticket.id}`}</span></div>
                <div><strong>Category:</strong> {ticket.category || 'General'}</div>
                {ticket.subcategory && <div><strong>Subcategory:</strong> {ticket.subcategory}</div>}
                <div><strong>Assigned Agent:</strong> {ticket.technician_name || 'Pending Assignment'}</div>
                <div><strong>SLA Status:</strong> <SlaBadge sla={data.sla_info} /></div>
                <div><strong>Created:</strong> {formatDateTime(ticket.created_at)}</div>
                <div><strong>Resolution Target:</strong> {formatDateTime(ticket.resolution_due)}</div>
              </div>
            </section>

            {data.ai_analysis && (
              <section className="card">
                <div className="card-header">
                  <div style={{ display: 'flex', alignItems: 'center', gap: 6 }}>
                    <Sparkles size={15} color="var(--brand-600)" />
                    <h2 className="card-title">AI Diagnosis</h2>
                  </div>
                </div>
                <div className="card-body" style={{ fontSize: 12.5, lineHeight: 1.55 }}>
                  <div><strong>Predicted Category:</strong> {data.ai_analysis.category}</div>
                  <div><strong>Predicted Priority:</strong> {data.ai_analysis.priority}</div>
                </div>
              </section>
            )}
          </aside>
        </div>
      )}
    </PortalLayout>
  );
}

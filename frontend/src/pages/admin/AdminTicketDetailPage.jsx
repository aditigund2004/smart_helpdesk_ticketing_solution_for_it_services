import React, { useCallback, useEffect, useState } from 'react';
import { Link, useParams } from 'react-router-dom';
import { ArrowLeft, CheckCircle2, Paperclip, Send, Sparkles, UserCheck } from 'lucide-react';
import { apiGet, apiPost, apiPut } from '../../api/client';
import { useAuth } from '../../context/AuthContext';
import PortalLayout from '../../components/PortalLayout';
import { PriorityBadge, SlaBadge, StatusBadge } from '../../components/StatusBadge';
import { formatDateTime } from '../../utils/format';

export default function AdminTicketDetailPage() {
  const { id } = useParams();
  const { addToast, hasPerm } = useAuth();
  const [data, setData] = useState(null);
  const [loading, setLoading] = useState(true);
  const [status, setStatus] = useState('Open');
  const [priority, setPriority] = useState('Medium');
  const [technician, setTechnician] = useState('');
  const [comment, setComment] = useState('');
  const [commentType, setCommentType] = useState('admin');
  const [saving, setSaving] = useState(false);

  const loadDetail = useCallback(async () => {
    setLoading(true);
    try {
      const res = await apiGet(`/api/admin/ticket/${id}`);
      setData(res);
      setStatus(res.ticket?.status || 'Open');
      setPriority(res.ticket?.priority || 'Medium');
      setTechnician(res.ticket?.assigned_to ? String(res.ticket.assigned_to) : '');
    } catch (err) {
      addToast(err.message || 'Unable to load ticket.', 'error');
    } finally {
      setLoading(false);
    }
  }, [id, addToast]);

  useEffect(() => {
    loadDetail();
  }, [loadDetail]);

  const handleSaveTicket = async (e) => {
    e.preventDefault();
    setSaving(true);
    try {
      const res = await apiPut(`/api/admin/ticket/${id}`, {
        status,
        priority,
        technician: technician || null,
      });
      addToast(res.message || 'Ticket updated successfully.', 'success');
      loadDetail();
    } catch (err) {
      addToast(err.message || 'Could not update ticket.', 'error');
    } finally {
      setSaving(false);
    }
  };

  const handlePostComment = async (e) => {
    e.preventDefault();
    if (!comment.trim()) return;
    try {
      const res = await apiPost(`/api/admin/ticket/${id}/comment`, {
        message: comment.trim(),
        type: commentType,
      });
      setData((prev) => ({ ...prev, comments: res.comments || prev.comments }));
      setComment('');
      addToast('Comment added.', 'success');
    } catch (err) {
      addToast(err.message || 'Failed to add comment.', 'error');
    }
  };

  const ticket = data?.ticket;
  const attachments = (ticket?.attachments || '').split(',').map((s) => s.trim()).filter(Boolean);

  return (
    <PortalLayout portalRole="company_admin">
      <div className="page-header">
        <div>
          <div className="breadcrumb">
            <Link to="/admin/ticket-management">All Tickets</Link> &rsaquo; <span>{ticket?.ticket_number || `#${id}`}</span>
          </div>
          <h1 className="page-title">{ticket?.title || 'Ticket Details'}</h1>
        </div>
        <Link to="/admin/ticket-management" className="btn btn-secondary">
          <ArrowLeft size={15} /> Back to Tickets
        </Link>
      </div>

      {loading ? (
        <div className="card"><div className="card-body">Loading ticket...</div></div>
      ) : !ticket ? (
        <div className="card"><div className="card-body">Ticket not found.</div></div>
      ) : (
        <div style={{ display: 'grid', gridTemplateColumns: 'minmax(0, 1.55fr) minmax(290px, 0.9fr)', gap: 18, alignItems: 'start' }}>
          <div style={{ display: 'flex', flexDirection: 'column', gap: 16 }}>
            <section className="card">
              <div className="card-header">
                <h2 className="card-title">Ticket Description</h2>
                <div style={{ display: 'flex', gap: 8 }}>
                  <PriorityBadge priority={ticket.priority} />
                  <StatusBadge status={ticket.status} />
                </div>
              </div>
              <div className="card-body">
                <p style={{ whiteSpace: 'pre-wrap', lineHeight: 1.65 }}>{ticket.description}</p>
                {attachments.length > 0 && (
                  <div style={{ marginTop: 12, paddingTop: 12, borderTop: '1px solid var(--border-subtle)' }}>
                    <strong style={{ fontSize: 12.5 }}>Attachments:</strong>
                    <div style={{ display: 'flex', gap: 8, flexWrap: 'wrap', marginTop: 6 }}>
                      {attachments.map((f) => (
                        <a key={f} href={`/attachments/ticket/${ticket.id}/${encodeURIComponent(f)}`} target="_blank" rel="noreferrer" className="btn btn-secondary btn-sm">
                          <Paperclip size={13} /> {f}
                        </a>
                      ))}
                    </div>
                  </div>
                )}
              </div>
            </section>

            <section className="card">
              <div className="card-header"><h2 className="card-title">Notes &amp; Activity ({(data.comments || []).length})</h2></div>
              <div className="card-body">
                <div style={{ display: 'flex', flexDirection: 'column', gap: 10, marginBottom: 16 }}>
                  {(data.comments || []).map((c) => (
                    <div
                      key={c.id}
                      style={{
                        padding: 12,
                        borderRadius: 8,
                        background: c.type === 'internal' ? '#fffbeb' : 'var(--bg-subtle)',
                        border: '1px solid var(--border-subtle)',
                      }}
                    >
                      <div style={{ display: 'flex', justifyContent: 'space-between', fontSize: 12, marginBottom: 4 }}>
                        <strong>
                          {c.user} {c.type === 'internal' && <span className="badge priority-medium" style={{ marginLeft: 6 }}>Internal</span>}
                        </strong>
                        <span style={{ color: 'var(--text-secondary)' }}>{formatDateTime(c.created_at)}</span>
                      </div>
                      <div style={{ fontSize: 13.5, whiteSpace: 'pre-wrap' }}>{c.message}</div>
                    </div>
                  ))}
                </div>

                {hasPerm('tickets.comments', 'create') && (
                  <form onSubmit={handlePostComment}>
                    <div className="form-group">
                      <label className="form-label">Comment Visibility</label>
                      <select className="form-control" value={commentType} onChange={(e) => setCommentType(e.target.value)} style={{ maxWidth: 220 }}>
                        <option value="admin">Public Reply</option>
                        <option value="internal">Internal Agent Note</option>
                      </select>
                    </div>
                    <div className="form-group">
                      <label className="form-label">Message</label>
                      <textarea className="form-control" rows={3} value={comment} onChange={(e) => setComment(e.target.value)} required placeholder="Write a public reply or internal triage note..." />
                    </div>
                    <button type="submit" className="btn btn-primary"><Send size={14} /> Post Note</button>
                  </form>
                )}
              </div>
            </section>
          </div>

          <aside style={{ display: 'flex', flexDirection: 'column', gap: 16 }}>
            <section className="card">
              <div className="card-header"><h2 className="card-title">Assignment &amp; SLA</h2></div>
              <div className="card-body">
                <div style={{ fontSize: 13, display: 'flex', flexDirection: 'column', gap: 8, marginBottom: 14 }}>
                  <div><strong>Requester:</strong> {ticket.requester_name} ({ticket.requester_email})</div>
                  <div><strong>Category:</strong> {ticket.category}</div>
                  <div><strong>SLA:</strong> <SlaBadge sla={data.sla_info} /></div>
                  <div><strong>Due:</strong> {formatDateTime(ticket.resolution_due)}</div>
                </div>

                {hasPerm('tickets.core', 'edit') && (
                  <form onSubmit={handleSaveTicket}>
                    <div className="form-group">
                      <label className="form-label">Assign Technician</label>
                      <select className="form-control" value={technician} onChange={(e) => setTechnician(e.target.value)}>
                        <option value="">Unassigned</option>
                        {(data.technicians || []).map((tech) => (
                          <option key={tech.id} value={tech.id}>{tech.name} ({tech.team || 'General'})</option>
                        ))}
                      </select>
                    </div>
                    <div className="form-group">
                      <label className="form-label">Status</label>
                      <select className="form-control" value={status} onChange={(e) => setStatus(e.target.value)}>
                        <option value="Open">Open</option>
                        <option value="In Progress">In Progress</option>
                        <option value="Pending">Pending</option>
                        <option value="Resolved">Resolved</option>
                        <option value="Closed">Closed</option>
                      </select>
                    </div>
                    <div className="form-group">
                      <label className="form-label">Priority</label>
                      <select className="form-control" value={priority} onChange={(e) => setPriority(e.target.value)}>
                        <option value="Low">Low</option>
                        <option value="Medium">Medium</option>
                        <option value="High">High</option>
                        <option value="Critical">Critical</option>
                      </select>
                    </div>
                    <button type="submit" className="btn btn-primary" style={{ width: '100%' }} disabled={saving}>
                      <CheckCircle2 size={15} /> {saving ? 'Updating...' : 'Update Ticket'}
                    </button>
                  </form>
                )}
              </div>
            </section>

            {(data.recommended_agents || []).length > 0 && (
              <section className="card">
                <div className="card-header">
                  <div style={{ display: 'flex', gap: 6, alignItems: 'center' }}>
                    <UserCheck size={15} color="var(--brand-600)" /><h2 className="card-title">AI Recommended Agents</h2>
                  </div>
                </div>
                <div className="card-body" style={{ display: 'flex', flexDirection: 'column', gap: 8 }}>
                  {data.recommended_agents.slice(0, 3).map((rec) => (
                    <div key={rec.id} style={{ display: 'flex', justifyContent: 'space-between', alignItems: 'center', fontSize: 12.5, padding: 8, borderRadius: 8, background: 'var(--bg-subtle)' }}>
                      <div>
                        <strong>{rec.name}</strong>
                        <div style={{ color: 'var(--text-secondary)', fontSize: 11.5 }}>{rec.team} &bull; {rec.active_count} active</div>
                      </div>
                      <button type="button" className="btn btn-secondary btn-sm" onClick={() => setTechnician(String(rec.id))}>Select</button>
                    </div>
                  ))}
                </div>
              </section>
            )}

            {data.ai_analysis && (
              <section className="card">
                <div className="card-header">
                  <div style={{ display: 'flex', gap: 6, alignItems: 'center' }}>
                    <Sparkles size={15} color="var(--brand-600)" /><h2 className="card-title">AI Classification</h2>
                  </div>
                </div>
                <div className="card-body" style={{ fontSize: 12.5 }}>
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

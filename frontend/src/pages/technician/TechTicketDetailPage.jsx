import React, { useCallback, useEffect, useState } from 'react';
import { Link, useParams } from 'react-router-dom';
import { ArrowLeft, CheckCircle2, Paperclip, Send, Sparkles } from 'lucide-react';
import { apiGet, apiPost, apiPut } from '../../api/client';
import { useAuth } from '../../context/AuthContext';
import PortalLayout from '../../components/PortalLayout';
import { PriorityBadge, SlaBadge, StatusBadge } from '../../components/StatusBadge';
import { formatDateTime } from '../../utils/format';

export default function TechTicketDetailPage() {
  const { id } = useParams();
  const { addToast, hasPerm } = useAuth();
  const [data, setData] = useState(null);
  const [loading, setLoading] = useState(true);
  const [status, setStatus] = useState('Open');
  const [priority, setPriority] = useState('Medium');
  const [note, setNote] = useState('');
  const [noteType, setNoteType] = useState('technician');
  const [saving, setSaving] = useState(false);

  const loadDetail = useCallback(async () => {
    setLoading(true);
    try {
      const res = await apiGet(`/api/technician/ticket/${id}`);
      setData(res);
      setStatus(res.ticket?.status || 'Open');
      setPriority(res.ticket?.priority || 'Medium');
    } catch (err) {
      addToast(err.message || 'Unable to load ticket.', 'error');
    } finally {
      setLoading(false);
    }
  }, [id, addToast]);

  useEffect(() => {
    loadDetail();
  }, [loadDetail]);

  const handleUpdate = async (e) => {
    e.preventDefault();
    setSaving(true);
    try {
      const res = await apiPut(`/api/technician/ticket/${id}`, { status, priority });
      addToast(res.message || 'Ticket updated.', 'success');
      loadDetail();
    } catch (err) {
      addToast(err.message || 'Could not update ticket.', 'error');
    } finally {
      setSaving(false);
    }
  };

  const handleComment = async (e) => {
    e.preventDefault();
    if (!note.trim()) return;
    try {
      const res = await apiPost(`/api/technician/ticket/${id}/comments`, { message: note.trim(), type: noteType });
      setData((prev) => ({ ...prev, comments: res.comments || prev.comments }));
      setNote('');
      addToast('Update posted.', 'success');
    } catch (err) {
      addToast(err.message || 'Failed to post note.', 'error');
    }
  };

  const ticket = data?.ticket;
  const attachments = (ticket?.attachments || '').split(',').map((s) => s.trim()).filter(Boolean);

  return (
    <PortalLayout portalRole="technician">
      <div className="page-header">
        <div>
          <div className="breadcrumb">
            <Link to="/technician/dashboard">Assigned to Me</Link> &rsaquo; <span>{ticket?.ticket_number || `#${id}`}</span>
          </div>
          <h1 className="page-title">{ticket?.title || 'Ticket Detail'}</h1>
        </div>
        <Link to="/technician/dashboard" className="btn btn-secondary"><ArrowLeft size={15} /> Back to Queue</Link>
      </div>

      {loading ? (
        <div className="card"><div className="card-body">Loading ticket details...</div></div>
      ) : !ticket ? (
        <div className="card"><div className="card-body">Ticket unavailable or not assigned to you.</div></div>
      ) : (
        <div style={{ display: 'grid', gridTemplateColumns: 'minmax(0, 1.55fr) minmax(280px, 0.9fr)', gap: 18, alignItems: 'start' }}>
          <div style={{ display: 'flex', flexDirection: 'column', gap: 16 }}>
            <section className="card">
              <div className="card-header">
                <h2 className="card-title">Incident Description</h2>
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
              <div className="card-header"><h2 className="card-title">Notes &amp; Conversation ({(data.comments || []).length})</h2></div>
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
                          {c.user} {c.type === 'internal' && <span className="badge priority-medium" style={{ marginLeft: 6 }}>Internal Note</span>}
                        </strong>
                        <span style={{ color: 'var(--text-secondary)' }}>{formatDateTime(c.created_at)}</span>
                      </div>
                      <div style={{ fontSize: 13.5, whiteSpace: 'pre-wrap' }}>{c.message}</div>
                    </div>
                  ))}
                </div>

                {hasPerm('tickets.comments', 'create') && (
                  <form onSubmit={handleComment}>
                    <div className="form-group">
                      <label className="form-label" htmlFor="noteType">Update Type</label>
                      <select id="noteType" className="form-control" value={noteType} onChange={(e) => setNoteType(e.target.value)} style={{ maxWidth: 220 }}>
                        <option value="technician">Public Reply</option>
                        <option value="internal">Internal Note</option>
                      </select>
                    </div>
                    <div className="form-group">
                      <label className="form-label" htmlFor="noteMsg">Message</label>
                      <textarea id="noteMsg" className="form-control" rows={3} value={note} onChange={(e) => setNote(e.target.value)} required placeholder="Post resolution notes or ask requester for details..." />
                    </div>
                    <button type="submit" className="btn btn-primary"><Send size={14} /> Post Update</button>
                  </form>
                )}
              </div>
            </section>
          </div>

          <aside style={{ display: 'flex', flexDirection: 'column', gap: 16 }}>
            <section className="card">
              <div className="card-header"><h2 className="card-title">Ticket Controls</h2></div>
              <div className="card-body">
                <div style={{ fontSize: 13, display: 'flex', flexDirection: 'column', gap: 8, marginBottom: 14 }}>
                  <div><strong>Requester:</strong> {ticket.requester_name} ({ticket.requester_email})</div>
                  <div><strong>Category:</strong> {ticket.category}</div>
                  <div><strong>SLA:</strong> <SlaBadge sla={data.sla_info} /></div>
                  <div><strong>Due:</strong> {formatDateTime(ticket.resolution_due)}</div>
                </div>
                {hasPerm('tickets.core', 'edit') && (
                  <form onSubmit={handleUpdate}>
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
                      <CheckCircle2 size={15} /> {saving ? 'Saving...' : 'Save Ticket State'}
                    </button>
                  </form>
                )}
              </div>
            </section>

            {data.ai_analysis && (
              <section className="card">
                <div className="card-header">
                  <div style={{ display: 'flex', gap: 6, alignItems: 'center' }}>
                    <Sparkles size={15} color="var(--brand-600)" /><h2 className="card-title">AI Analysis</h2>
                  </div>
                </div>
                <div className="card-body" style={{ fontSize: 12.5 }}>
                  <div><strong>Predicted Category:</strong> {data.ai_analysis.category}</div>
                  <div><strong>Predicted Priority:</strong> {data.ai_analysis.priority}</div>
                  {data.urgency && <div><strong>Urgency Signal:</strong> {data.urgency.label}</div>}
                </div>
              </section>
            )}
          </aside>
        </div>
      )}
    </PortalLayout>
  );
}

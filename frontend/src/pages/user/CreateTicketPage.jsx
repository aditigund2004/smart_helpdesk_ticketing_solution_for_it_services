import React, { useEffect, useRef, useState } from 'react';
import { Link, useNavigate } from 'react-router-dom';
import { ArrowLeft, Cpu, Lightbulb, Paperclip, Send, Sparkles } from 'lucide-react';
import { apiGet, apiPost, apiUpload } from '../../api/client';
import { useAuth } from '../../context/AuthContext';
import PortalLayout from '../../components/PortalLayout';

export default function CreateTicketPage() {
  const { addToast, hasFeature } = useAuth();
  const navigate = useNavigate();

  const [meta, setMeta] = useState({
    categories: [],
    departments: [],
    ticket_config: { allow_manual_priority: true, default_priority: 'Medium', require_min_description_len: 10 },
    attachment_config: { attachments_enabled: true, max_files_per_ticket: 5, max_file_size_mb: 10, allowed_extensions: 'jpg,jpeg,png,pdf,doc,docx,xlsx' },
  });
  const [title, setTitle] = useState('');
  const [category, setCategory] = useState('');
  const [department, setDepartment] = useState('');
  const [subcategory, setSubcategory] = useState('');
  const [priority, setPriority] = useState('Medium');
  const [description, setDescription] = useState('');
  const [files, setFiles] = useState([]);
  const [aiPreview, setAiPreview] = useState(null);
  const [aiLoading, setAiLoading] = useState(false);
  const [submitting, setSubmitting] = useState(false);
  const timerRef = useRef(null);

  useEffect(() => {
    apiGet('/api/tickets/meta')
      .then((res) => {
        setMeta(res);
        if (res.ticket_config?.default_priority) {
          setPriority(res.ticket_config.default_priority);
        }
      })
      .catch(() => {});
  }, []);

  useEffect(() => {
    if (!hasFeature('ai_triage')) return undefined;
    const text = `${title} ${description}`.trim();
    if (text.length < 10) {
      setAiPreview(null);
      return undefined;
    }
    if (timerRef.current) clearTimeout(timerRef.current);
    timerRef.current = setTimeout(async () => {
      setAiLoading(true);
      try {
        const res = await apiPost('/api/tickets/ai-classify', { title, description });
        setAiPreview(res);
      } catch {
        // silent if disabled
      } finally {
        setAiLoading(false);
      }
    }, 450);
    return () => clearTimeout(timerRef.current);
  }, [title, description, hasFeature]);

  const handleSubmit = async (e) => {
    e.preventDefault();
    const minLen = Number(meta.ticket_config?.require_min_description_len || 0);
    if (minLen > 0 && description.trim().length < minLen) {
      addToast(`Description must be at least ${minLen} characters.`, 'error');
      return;
    }

    setSubmitting(true);
    try {
      let res;
      if (files.length > 0) {
        const fd = new FormData();
        fd.append('title', title.trim());
        fd.append('category', category || aiPreview?.category || 'Software');
        if (department) fd.append('department', department);
        fd.append('subcategory', subcategory.trim());
        fd.append('priority', priority);
        fd.append('description', description.trim());
        files.forEach((f) => fd.append('attachments', f));
        res = await apiUpload('/api/tickets', fd);
      } else {
        res = await apiPost('/api/tickets', {
          title: title.trim(),
          category: category || aiPreview?.category || 'Software',
          department: department || null,
          subcategory: subcategory.trim(),
          priority,
          description: description.trim(),
        });
      }
      addToast(res.message || 'Ticket created!', 'success');
      navigate('/user/dashboard');
    } catch (err) {
      addToast(err.message || 'Failed to submit ticket.', 'error');
    } finally {
      setSubmitting(false);
    }
  };

  const categories = meta.categories?.length
    ? meta.categories.map((c) => c.name || c)
    : ['Hardware', 'Software', 'Networking', 'Access / Login'];

  return (
    <PortalLayout portalRole="user">
      <div className="page-header">
        <div>
          <div className="breadcrumb">
            <Link to="/user/dashboard">My Tickets</Link> &rsaquo; <span>Create Ticket</span>
          </div>
          <h1 className="page-title">Submit Support Request</h1>
          <p className="page-subtitle">Describe your issue clearly. SmartDesk AI automatically classifies priority and suggests solutions.</p>
        </div>
        <Link to="/user/dashboard" className="btn btn-secondary">
          <ArrowLeft size={15} /> Back to Tickets
        </Link>
      </div>

      <div className="detail-grid" style={{ display: 'grid', gridTemplateColumns: 'minmax(0, 1.5fr) minmax(260px, 0.9fr)', gap: 18, alignItems: 'start' }}>
        <section className="card">
          <div className="card-header">
            <h2 className="card-title">Ticket Details</h2>
          </div>
          <div className="card-body">
            <form onSubmit={handleSubmit}>
              <div className="form-group">
                <label className="form-label" htmlFor="ticketTitle">Issue Summary *</label>
                <input
                  id="ticketTitle"
                  className="form-control"
                  value={title}
                  onChange={(e) => setTitle(e.target.value)}
                  placeholder="e.g., Corporate VPN unable to connect after password reset"
                  required
                />
              </div>

              <div className="form-row" style={{ display: 'grid', gridTemplateColumns: '1fr 1fr', gap: 12 }}>
                <div className="form-group">
                  <label className="form-label" htmlFor="ticketCategory">Category</label>
                  <select id="ticketCategory" className="form-control" value={category} onChange={(e) => setCategory(e.target.value)}>
                    <option value="">Auto-detect with AI</option>
                    {categories.map((c) => (
                      <option key={c} value={c}>{c}</option>
                    ))}
                  </select>
                </div>
                <div className="form-group">
                  <label className="form-label" htmlFor="ticketPriority">Priority</label>
                  <select
                    id="ticketPriority"
                    className="form-control"
                    value={priority}
                    onChange={(e) => setPriority(e.target.value)}
                    disabled={!meta.ticket_config?.allow_manual_priority}
                  >
                    <option value="Low">Low</option>
                    <option value="Medium">Medium</option>
                    <option value="High">High</option>
                    <option value="Critical">Critical</option>
                  </select>
                </div>
              </div>

              <div className="form-row" style={{ display: 'grid', gridTemplateColumns: '1fr 1fr', gap: 12 }}>
                <div className="form-group">
                  <label className="form-label" htmlFor="ticketSubcategory">Affected System / Subcategory (Optional)</label>
                  <input
                    id="ticketSubcategory"
                    className="form-control"
                    value={subcategory}
                    onChange={(e) => setSubcategory(e.target.value)}
                    placeholder="e.g., Cisco AnyConnect, Outlook Desktop"
                  />
                </div>
                <div className="form-group">
                  <label className="form-label" htmlFor="ticketDept">Department (Optional)</label>
                  <select id="ticketDept" className="form-control" value={department} onChange={(e) => setDepartment(e.target.value)}>
                    <option value="">Organization Default</option>
                    {(meta.departments || []).map((d) => (
                      <option key={d.id || d.name} value={d.name || d}>{d.name || d}</option>
                    ))}
                  </select>
                </div>
              </div>

              <div className="form-group">
                <label className="form-label" htmlFor="ticketDesc">Detailed Description *</label>
                <textarea
                  id="ticketDesc"
                  className="form-control"
                  rows={5}
                  value={description}
                  onChange={(e) => setDescription(e.target.value)}
                  placeholder="Include error messages, steps taken, and urgency..."
                  required
                />
                {meta.ticket_config?.require_min_description_len > 0 && (
                  <small style={{ color: 'var(--text-secondary)', fontSize: 11.5 }}>
                    Minimum {meta.ticket_config.require_min_description_len} characters ({description.trim().length} entered)
                  </small>
                )}
              </div>

              {meta.attachment_config?.attachments_enabled && (
                <div className="form-group">
                  <label className="form-label" htmlFor="ticketFiles">
                    <Paperclip size={13} style={{ verticalAlign: 'middle', marginRight: 4 }} />
                    Attachments (Max {meta.attachment_config.max_files_per_ticket} files, {meta.attachment_config.max_file_size_mb} MB each)
                  </label>
                  <input
                    id="ticketFiles"
                    type="file"
                    multiple
                    className="form-control"
                    onChange={(e) => setFiles(Array.from(e.target.files || []))}
                  />
                  {files.length > 0 && (
                    <small style={{ display: 'block', marginTop: 4, color: 'var(--text-secondary)' }}>
                      Selected: {files.map((f) => f.name).join(', ')}
                    </small>
                  )}
                </div>
              )}

              <button type="submit" className="btn btn-primary btn-lg" disabled={submitting}>
                <Send size={15} /> {submitting ? 'Submitting Ticket...' : 'Submit Ticket'}
              </button>
            </form>
          </div>
        </section>

        <aside className="card">
          <div className="card-header">
            <div style={{ display: 'flex', alignItems: 'center', gap: 8 }}>
              <Cpu size={17} color="var(--brand-600)" />
              <h2 className="card-title">Live AI Classification</h2>
            </div>
          </div>
          <div className="card-body">
            {aiLoading ? (
              <p style={{ fontSize: 13, color: 'var(--text-secondary)' }}>Analyzing ticket description...</p>
            ) : aiPreview ? (
              <div style={{ display: 'flex', flexDirection: 'column', gap: 12 }}>
                <div style={{ padding: 12, borderRadius: 8, background: 'var(--bg-subtle)', border: '1px solid var(--border-subtle)' }}>
                  <div style={{ fontSize: 11.5, color: 'var(--text-secondary)' }}>Predicted Category</div>
                  <div style={{ fontSize: 15, fontWeight: 700 }}>{aiPreview.category || 'General'}</div>
                  {aiPreview.category_confidence != null && (
                    <div style={{ fontSize: 11.5, color: 'var(--brand-600)' }}>
                      Confidence: {Math.round(aiPreview.category_confidence * 100)}%
                    </div>
                  )}
                </div>

                <div style={{ padding: 12, borderRadius: 8, background: 'var(--bg-subtle)', border: '1px solid var(--border-subtle)' }}>
                  <div style={{ fontSize: 11.5, color: 'var(--text-secondary)' }}>Predicted Priority</div>
                  <div style={{ fontSize: 15, fontWeight: 700 }}>{aiPreview.priority || 'Medium'}</div>
                </div>

                {aiPreview.suggestions?.length > 0 && (
                  <div>
                    <div style={{ fontSize: 12.5, fontWeight: 600, display: 'flex', alignItems: 'center', gap: 6, marginBottom: 6 }}>
                      <Lightbulb size={14} color="var(--warning)" /> Suggested Self-Service Fixes
                    </div>
                    <ul style={{ margin: 0, paddingLeft: 18, fontSize: 12.5, color: 'var(--text-secondary)', lineHeight: 1.6 }}>
                      {aiPreview.suggestions.map((s, idx) => (
                        <li key={idx}>{s}</li>
                      ))}
                    </ul>
                  </div>
                )}

                {aiPreview.category && (
                  <button
                    type="button"
                    className="btn btn-secondary btn-sm"
                    onClick={() => {
                      setCategory(aiPreview.category);
                      if (aiPreview.priority && meta.ticket_config?.allow_manual_priority) setPriority(aiPreview.priority);
                    }}
                  >
                    <Sparkles size={13} /> Apply AI Suggestions
                  </button>
                )}
              </div>
            ) : (
              <p style={{ fontSize: 13, color: 'var(--text-secondary)', lineHeight: 1.55 }}>
                Start typing your issue title and description to view ML category predictions, priority triage, and quick troubleshooting steps.
              </p>
            )}
          </div>
        </aside>
      </div>
    </PortalLayout>
  );
}

import React, { useCallback, useEffect, useMemo, useState } from 'react';
import {
  BarChart2,
  CalendarClock,
  Check,
  Edit3,
  Eye,
  Megaphone,
  Plus,
  Send,
  Trash2,
  X,
} from 'lucide-react';
import { apiDelete, apiGet, apiPost } from '../../api/client';
import { useAuth } from '../../context/AuthContext';
import SaasLayout from '../../components/SaasLayout';
import ConfirmModal from '../../components/ConfirmModal';
import RichTextEditor from '../../components/RichTextEditor';
import { AnnouncementPreviewCard } from '../../components/AnnouncementAlerts';
import { formatDateTime } from '../../utils/format';

const EMPTY_FORM = {
  ann_id: null,
  title: '',
  message: '',
  category: 'General Notices',
  priority: 'Medium',
  audience_type: 'all',
  target_org_ids: [],
  target_roles: [],
  target_user_ids: [],
  publish_at: '',
  expires_at: '',
  is_published: true,
};

function toDatetimeLocal(val) {
  if (!val) return '';
  const s = String(val).replace(' ', 'T');
  return s.slice(0, 16);
}

export default function SaasAnnouncementsPage() {
  const { addToast, refreshAuth } = useAuth();
  const [data, setData] = useState({
    announcements: [],
    summary: { total: 0, published: 0, scheduled: 0, draft: 0, expired: 0, total_reads: 0 },
    categories: ['Maintenance', 'System Updates', 'New Features', 'Security Alerts', 'General Notices'],
    priorities: ['Low', 'Medium', 'High', 'Critical'],
    companies: [],
    roles: [],
    users: [],
  });
  const [loading, setLoading] = useState(true);
  const [formOpen, setFormOpen] = useState(false);
  const [form, setForm] = useState(EMPTY_FORM);
  const [saving, setSaving] = useState(false);
  const [userSearch, setUserSearch] = useState('');

  // Filters
  const [search, setSearch] = useState('');
  const [catFilter, setCatFilter] = useState('all');
  const [statusFilter, setStatusFilter] = useState('all');
  const [prioFilter, setPrioFilter] = useState('all');
  const [orgFilter, setOrgFilter] = useState('all');
  const [dateFrom, setDateFrom] = useState('');
  const [dateTo, setDateTo] = useState('');

  // Modals
  const [previewOpen, setPreviewOpen] = useState(false);
  const [trackingModal, setTrackingModal] = useState(null);
  const [delTarget, setDelTarget] = useState(null);

  const loadAnnouncements = useCallback(async () => {
    setLoading(true);
    try {
      const res = await apiGet('/api/saas/announcements');
      setData((prev) => ({ ...prev, ...res }));
    } catch (err) {
      addToast(err.message || 'Unable to load platform announcements.', 'error');
    } finally {
      setLoading(false);
    }
  }, [addToast]);

  useEffect(() => {
    loadAnnouncements();
  }, [loadAnnouncements]);

  const filtered = useMemo(() => {
    const q = search.trim().toLowerCase();
    return (data.announcements || []).filter((a) => {
      if (catFilter !== 'all' && a.category !== catFilter) return false;
      if (statusFilter !== 'all' && a.status !== statusFilter) return false;
      if (prioFilter !== 'all' && a.priority !== prioFilter) return false;
      if (orgFilter !== 'all') {
        const oid = Number(orgFilter);
        if (a.audience_type === 'organizations' && !(a.target_org_ids_list || []).includes(oid)) return false;
        if (a.audience_type !== 'all' && a.audience_type !== 'organizations') return false;
      }
      if (dateFrom) {
        const created = String(a.publish_at || a.created_at || '').slice(0, 10);
        if (created && created < dateFrom) return false;
      }
      if (dateTo) {
        const created = String(a.publish_at || a.created_at || '').slice(0, 10);
        if (created && created > dateTo) return false;
      }
      if (!q) return true;
      return (
        (a.title || '').toLowerCase().includes(q) ||
        (a.plain_message || a.message || '').toLowerCase().includes(q) ||
        (a.target_summary || '').toLowerCase().includes(q)
      );
    });
  }, [data.announcements, search, catFilter, statusFilter, prioFilter, orgFilter, dateFrom, dateTo]);

  const openNewForm = () => {
    setForm(EMPTY_FORM);
    setFormOpen(true);
  };

  const openEditForm = (a) => {
    setForm({
      ann_id: a.id,
      title: a.title || '',
      message: a.message || '',
      category: a.category || 'General Notices',
      priority: a.priority || 'Medium',
      audience_type: a.audience_type || 'all',
      target_org_ids: a.target_org_ids_list || [],
      target_roles: a.target_roles_list || [],
      target_user_ids: a.target_user_ids_list || [],
      publish_at: toDatetimeLocal(a.publish_at),
      expires_at: toDatetimeLocal(a.expires_at),
      is_published: Boolean(a.is_published),
    });
    setFormOpen(true);
  };

  const toggleIdInList = (field, idVal) => {
    setForm((prev) => {
      const list = prev[field] || [];
      return {
        ...prev,
        [field]: list.includes(idVal) ? list.filter((x) => x !== idVal) : [...list, idVal],
      };
    });
  };

  const submitForm = async (publishNow) => {
    setSaving(true);
    try {
      const payload = {
        ...form,
        is_html: true,
        is_published: publishNow,
      };
      const res = await apiPost('/api/saas/announcements', payload);
      addToast(
        publishNow
          ? form.publish_at && new Date(form.publish_at) > new Date()
            ? 'Announcement scheduled successfully.'
            : 'Announcement published successfully.'
          : 'Announcement saved as draft.',
        'success'
      );
      setForm(EMPTY_FORM);
      setFormOpen(false);
      await loadAnnouncements();
      refreshAuth();
    } catch (err) {
      addToast(err.message || 'Could not save announcement.', 'error');
    } finally {
      setSaving(false);
    }
  };

  const togglePublishStatus = async (ann) => {
    try {
      const endpoint = ann.is_published ? `/api/saas/announcements/${ann.id}/unpublish` : `/api/saas/announcements/${ann.id}/publish`;
      const res = await apiPost(endpoint, {});
      addToast(res.message || 'Announcement status updated.', 'success');
      await loadAnnouncements();
      refreshAuth();
    } catch (err) {
      addToast(err.message || 'Could not update status.', 'error');
    }
  };

  const openTracking = async (ann) => {
    try {
      const res = await apiGet(`/api/saas/announcements/${ann.id}/tracking`);
      setTrackingModal(res);
    } catch (err) {
      addToast(err.message || 'Unable to fetch read tracking.', 'error');
    }
  };

  const filteredUsersPicker = useMemo(() => {
    const q = userSearch.trim().toLowerCase();
    return (data.users || []).filter(
      (u) => !q || (u.name || '').toLowerCase().includes(q) || (u.email || '').toLowerCase().includes(q)
    );
  }, [data.users, userSearch]);

  const summary = data.summary || {};

  const statusPillClass = (status) => {
    if (status === 'published') return 'status-resolved';
    if (status === 'scheduled') return 'status-pending';
    if (status === 'expired') return 'status-open';
    return 'status-closed';
  };

  return (
    <SaasLayout breadcrumb="Announcements" searchQuery={search} onSearchChange={setSearch}>
      <div className="page-header">
        <div>
          <p className="eyebrow">Platform Communications</p>
          <h1 className="page-title">Platform Announcements</h1>
          <p className="page-subtitle">
            Create, schedule, target, and track maintenance notices, security alerts, system updates, and feature launches.
          </p>
        </div>
        <div className="page-actions">
          <button type="button" className="btn-primary" onClick={openNewForm}>
            <Plus size={14} /> Create Announcement
          </button>
        </div>
      </div>

      {/* SUMMARY CARDS */}
      <div className="stats-grid" style={{ gridTemplateColumns: 'repeat(auto-fit, minmax(170px, 1fr))', marginBottom: 16 }}>
        <div className="stat-card">
          <div className="stat-top"><span className="stat-label">Total Announcements</span><span className="stat-icon blue"><Megaphone size={14} /></span></div>
          <span className="stat-value">{summary.total ?? 0}</span>
        </div>
        <div className="stat-card">
          <div className="stat-top"><span className="stat-label">Published Active</span><span className="stat-icon green"><Send size={14} /></span></div>
          <span className="stat-value">{summary.published ?? 0}</span>
        </div>
        <div className="stat-card">
          <div className="stat-top"><span className="stat-label">Scheduled</span><span className="stat-icon amber"><CalendarClock size={14} /></span></div>
          <span className="stat-value">{summary.scheduled ?? 0}</span>
        </div>
        <div className="stat-card">
          <div className="stat-top"><span className="stat-label">Drafts</span><span className="stat-icon violet"><Edit3 size={14} /></span></div>
          <span className="stat-value">{summary.draft ?? 0}</span>
        </div>
        <div className="stat-card">
          <div className="stat-top"><span className="stat-label">Total Read Receipts</span><span className="stat-icon green"><Check size={14} /></span></div>
          <span className="stat-value">{summary.total_reads ?? 0}</span>
          <span className="stat-meta">{summary.expired ?? 0} expired archived</span>
        </div>
      </div>

      {/* CREATE / EDIT FORM PANEL */}
      {formOpen && (
        <section className="card panel" style={{ marginBottom: 18 }}>
          <div className="panel-header">
            <div>
              <h2 className="panel-title">{form.ann_id ? 'Edit Announcement' : 'Create New Announcement'}</h2>
              <p className="panel-caption">Configure rich content, priority, audience targeting, and publication schedule.</p>
            </div>
            <button type="button" className="btn-secondary btn-sm" onClick={() => setFormOpen(false)}>
              <X size={14} /> Close
            </button>
          </div>

          <form
            onSubmit={(e) => {
              e.preventDefault();
              submitForm(true);
            }}
          >
            <div className="form-grid" style={{ gridTemplateColumns: 'minmax(0, 1.5fr) minmax(180px, 0.7fr) minmax(160px, 0.6fr)' }}>
              <div className="form-group">
                <label className="form-label">Announcement Title *</label>
                <input
                  className="form-control"
                  value={form.title}
                  onChange={(e) => setForm((p) => ({ ...p, title: e.target.value }))}
                  required
                  maxLength={180}
                  placeholder="e.g., Scheduled Maintenance Window — Sunday 02:00 IST"
                />
              </div>
              <div className="form-group">
                <label className="form-label">Category *</label>
                <select className="form-control" value={form.category} onChange={(e) => setForm((p) => ({ ...p, category: e.target.value }))}>
                  {(data.categories || []).map((c) => <option key={c} value={c}>{c}</option>)}
                </select>
              </div>
              <div className="form-group">
                <label className="form-label">Priority *</label>
                <select className="form-control" value={form.priority} onChange={(e) => setForm((p) => ({ ...p, priority: e.target.value }))}>
                  {(data.priorities || []).map((p) => <option key={p} value={p}>{p}</option>)}
                </select>
              </div>
            </div>

            <div className="form-group">
              <label className="form-label">Description (Rich Text) *</label>
              <RichTextEditor
                value={form.message}
                onChange={(html) => setForm((p) => ({ ...p, message: html }))}
                placeholder="Describe operational impact, release notes, or required actions..."
              />
            </div>

            <div className="form-grid" style={{ gridTemplateColumns: 'repeat(auto-fit, minmax(220px, 1fr))' }}>
              <div className="form-group">
                <label className="form-label">Target Audience</label>
                <select
                  className="form-control"
                  value={form.audience_type}
                  onChange={(e) => setForm((p) => ({ ...p, audience_type: e.target.value }))}
                >
                  <option value="all">All Organizations</option>
                  <option value="organizations">Selected Organizations</option>
                  <option value="roles">Specific Roles</option>
                  <option value="users">Specific Users</option>
                </select>
              </div>
              <div className="form-group">
                <label className="form-label">Schedule Publish Date &amp; Start Time (Optional)</label>
                <input
                  type="datetime-local"
                  className="form-control"
                  value={form.publish_at}
                  onChange={(e) => setForm((p) => ({ ...p, publish_at: e.target.value }))}
                />
              </div>
              <div className="form-group">
                <label className="form-label">Expiry Date &amp; Time (Optional)</label>
                <input
                  type="datetime-local"
                  className="form-control"
                  value={form.expires_at}
                  onChange={(e) => setForm((p) => ({ ...p, expires_at: e.target.value }))}
                />
              </div>
            </div>

            {form.audience_type === 'organizations' && (
              <div className="form-group">
                <label className="form-label">Select Target Organizations *</label>
                <div className="ann-picker-grid">
                  {(data.companies || []).map((c) => (
                    <label key={c.id} className="ann-picker-chip">
                      <input
                        type="checkbox"
                        checked={(form.target_org_ids || []).includes(c.id)}
                        onChange={() => toggleIdInList('target_org_ids', c.id)}
                      />
                      <span>{c.name}</span>
                    </label>
                  ))}
                </div>
              </div>
            )}

            {form.audience_type === 'roles' && (
              <div className="form-group">
                <label className="form-label">Select Target Roles *</label>
                <div className="ann-picker-grid">
                  {(data.roles || []).map((r) => (
                    <label key={r.role_key} className="ann-picker-chip">
                      <input
                        type="checkbox"
                        checked={(form.target_roles || []).includes(r.role_key)}
                        onChange={() => toggleIdInList('target_roles', r.role_key)}
                      />
                      <span>{r.name}</span>
                    </label>
                  ))}
                </div>
              </div>
            )}

            {form.audience_type === 'users' && (
              <div className="form-group">
                <label className="form-label">Select Specific Users ({(form.target_user_ids || []).length} selected) *</label>
                <input
                  type="search"
                  className="form-control"
                  style={{ marginBottom: 8, maxWidth: 320 }}
                  placeholder="Filter users by name or email..."
                  value={userSearch}
                  onChange={(e) => setUserSearch(e.target.value)}
                />
                <div className="ann-picker-grid" style={{ maxHeight: 160, overflowY: 'auto' }}>
                  {filteredUsersPicker.map((u) => (
                    <label key={u.id} className="ann-picker-chip">
                      <input
                        type="checkbox"
                        checked={(form.target_user_ids || []).includes(u.id)}
                        onChange={() => toggleIdInList('target_user_ids', u.id)}
                      />
                      <span>{u.name} ({u.email})</span>
                    </label>
                  ))}
                </div>
              </div>
            )}

            <div className="action-inline" style={{ justifyContent: 'flex-end', marginTop: 10 }}>
              <button type="button" className="btn-secondary" onClick={() => setPreviewOpen(true)}>
                <Eye size={14} /> Preview
              </button>
              <button type="button" className="btn-secondary" disabled={saving} onClick={() => submitForm(false)}>
                Save as Draft
              </button>
              <button type="submit" className="btn-primary" disabled={saving}>
                <Send size={14} /> {saving ? 'Saving...' : form.publish_at ? 'Save & Schedule / Publish' : 'Publish Announcement'}
              </button>
            </div>
          </form>
        </section>
      )}

      {/* SEARCH & MULTI-FILTERS */}
      <div className="saas-toolbar">
        <input
          type="search"
          className="form-control search-flex"
          placeholder="Search title, content, or audience..."
          value={search}
          onChange={(e) => setSearch(e.target.value)}
        />
        <select className="form-control" value={catFilter} onChange={(e) => setCatFilter(e.target.value)}>
          <option value="all">All Categories</option>
          {(data.categories || []).map((c) => <option key={c} value={c}>{c}</option>)}
        </select>
        <select className="form-control" value={statusFilter} onChange={(e) => setStatusFilter(e.target.value)}>
          <option value="all">All Statuses</option>
          <option value="published">Published</option>
          <option value="scheduled">Scheduled</option>
          <option value="draft">Draft</option>
          <option value="expired">Expired</option>
        </select>
        <select className="form-control" value={prioFilter} onChange={(e) => setPrioFilter(e.target.value)}>
          <option value="all">All Priorities</option>
          {(data.priorities || []).map((p) => <option key={p} value={p}>{p}</option>)}
        </select>
        <select className="form-control" value={orgFilter} onChange={(e) => setOrgFilter(e.target.value)}>
          <option value="all">All Organizations</option>
          {(data.companies || []).map((c) => <option key={c.id} value={c.id}>{c.name}</option>)}
        </select>
        <input type="date" className="form-control" title="From date" value={dateFrom} onChange={(e) => setDateFrom(e.target.value)} />
        <input type="date" className="form-control" title="To date" value={dateTo} onChange={(e) => setDateTo(e.target.value)} />
        {(search || catFilter !== 'all' || statusFilter !== 'all' || prioFilter !== 'all' || orgFilter !== 'all' || dateFrom || dateTo) && (
          <button
            type="button"
            className="btn-secondary btn-sm"
            onClick={() => {
              setSearch(''); setCatFilter('all'); setStatusFilter('all');
              setPrioFilter('all'); setOrgFilter('all'); setDateFrom(''); setDateTo('');
            }}
          >
            Reset
          </button>
        )}
      </div>

      {/* ANNOUNCEMENT HISTORY & TRACKING LIST */}
      <section className="card saas-table-card">
        <div className="panel-header">
          <div>
            <h2 className="panel-title">Announcement History &amp; Delivery ({filtered.length})</h2>
            <p className="panel-caption">Track published, scheduled, draft, and expired broadcasts with read engagement.</p>
          </div>
        </div>
        <div className="table-responsive">
          <table className="data-table">
            <thead>
              <tr>
                <th>Announcement</th>
                <th>Category</th>
                <th>Priority</th>
                <th>Audience</th>
                <th>Schedule / Expiry</th>
                <th>Status</th>
                <th>Read Tracking</th>
                <th>Actions</th>
              </tr>
            </thead>
            <tbody>
              {loading ? (
                <tr><td colSpan={8} className="empty-state">Loading announcements...</td></tr>
              ) : filtered.length === 0 ? (
                <tr><td colSpan={8} className="empty-state">No announcements match your filters.</td></tr>
              ) : (
                filtered.map((a) => (
                  <tr key={a.id}>
                    <td>
                      <strong>{a.title}</strong>
                      <div className="muted-cell">{(a.plain_message || '').slice(0, 95)}{(a.plain_message || '').length > 95 ? '...' : ''}</div>
                    </td>
                    <td><span className="badge-pill">{a.category}</span></td>
                    <td>
                      <span className={`badge priority-${(a.priority || 'medium').toLowerCase()}`}>{a.priority}</span>
                    </td>
                    <td>{a.target_summary || a.audience}</td>
                    <td style={{ fontSize: 11.5 }}>
                      <div>Start: {a.publish_at ? formatDateTime(a.publish_at) : 'Immediate'}</div>
                      <div className="muted-cell">Expires: {a.expires_at ? formatDateTime(a.expires_at) : 'Never'}</div>
                    </td>
                    <td>
                      <span className={`badge-pill ${statusPillClass(a.status)}`} style={{ textTransform: 'capitalize' }}>
                        {a.status}
                      </span>
                    </td>
                    <td>
                      <div style={{ minWidth: 120 }}>
                        <div style={{ fontSize: 11.5, fontWeight: 600 }}>
                          {a.read_count || 0} / {a.delivered_count || 0} read ({a.read_rate_pct || 0}%)
                        </div>
                        <div className="muted-cell">{a.unread_count || 0} unread</div>
                      </div>
                    </td>
                    <td>
                      <div className="action-inline">
                        <button type="button" className="btn-secondary btn-sm" onClick={() => openTracking(a)} title="Read Tracking">
                          <BarChart2 size={12} /> Track
                        </button>
                        <button type="button" className="btn-secondary btn-sm" onClick={() => openEditForm(a)} title="Edit">
                          <Edit3 size={12} /> Edit
                        </button>
                        <button type="button" className="btn-secondary btn-sm" onClick={() => togglePublishStatus(a)}>
                          {a.is_published ? 'Unpublish' : 'Publish'}
                        </button>
                        <button type="button" className="btn-danger-sm" onClick={() => setDelTarget(a)} title="Delete">
                          <Trash2 size={12} />
                        </button>
                      </div>
                    </td>
                  </tr>
                ))
              )}
            </tbody>
          </table>
        </div>
      </section>

      {/* LIVE PREVIEW MODAL */}
      {previewOpen && (
        <div className="saas-modal-backdrop show" role="dialog" aria-modal="true" onClick={(e) => e.target === e.currentTarget && setPreviewOpen(false)}>
          <div className="saas-modal-card" style={{ maxWidth: 680 }}>
            <div style={{ display: 'flex', justifyContent: 'space-between', alignItems: 'center', marginBottom: 14 }}>
              <h3 style={{ margin: 0 }}>Recipient Dashboard Preview</h3>
              <button type="button" className="btn-secondary btn-sm" onClick={() => setPreviewOpen(false)}><X size={14} /></button>
            </div>
            <AnnouncementPreviewCard
              previewMode
              announcement={{
                title: form.title || 'Untitled Announcement',
                message: form.message || '<p>Your formatted announcement message appears here.</p>',
                category: form.category,
                priority: form.priority,
                expires_at: form.expires_at || null,
                is_html: 1,
              }}
            />
            <div style={{ display: 'flex', justifyContent: 'flex-end', marginTop: 16 }}>
              <button type="button" className="btn-primary" onClick={() => setPreviewOpen(false)}>Done Previewing</button>
            </div>
          </div>
        </div>
      )}

      {/* READ TRACKING MODAL */}
      {trackingModal && (
        <div className="saas-modal-backdrop show" role="dialog" aria-modal="true" onClick={(e) => e.target === e.currentTarget && setTrackingModal(null)}>
          <div className="saas-modal-card" style={{ maxWidth: 740, maxHeight: '85vh', overflowY: 'auto' }}>
            <div style={{ display: 'flex', justifyContent: 'space-between', alignItems: 'center', marginBottom: 12 }}>
              <div>
                <h3 style={{ margin: 0 }}>Read &amp; Delivery Tracking</h3>
                <small className="muted-cell">{trackingModal.announcement?.title}</small>
              </div>
              <button type="button" className="btn-secondary btn-sm" onClick={() => setTrackingModal(null)}><X size={14} /></button>
            </div>

            <div className="stats-grid" style={{ gridTemplateColumns: 'repeat(3, 1fr)', marginBottom: 14 }}>
              <div className="stat-card"><span className="stat-label">Delivered</span><span className="stat-value">{trackingModal.delivered_count}</span></div>
              <div className="stat-card"><span className="stat-label">Read</span><span className="stat-value">{trackingModal.read_count}</span></div>
              <div className="stat-card"><span className="stat-label">Unread</span><span className="stat-value">{trackingModal.unread_count}</span></div>
            </div>

            <h4 style={{ marginBottom: 8, fontSize: 13 }}>Read By ({(trackingModal.readers || []).length})</h4>
            <div className="table-responsive" style={{ marginBottom: 14 }}>
              <table className="data-table">
                <thead><tr><th>User</th><th>Organization</th><th>Role</th><th>Read At</th></tr></thead>
                <tbody>
                  {(trackingModal.readers || []).length === 0 ? (
                    <tr><td colSpan={4} className="empty-state">No users have marked this announcement as read yet.</td></tr>
                  ) : (
                    trackingModal.readers.map((r) => (
                      <tr key={r.id}>
                        <td><strong>{r.user_name}</strong><div className="muted-cell">{r.user_email}</div></td>
                        <td>{r.company_name || 'Workspace'}</td>
                        <td>{r.user_role}</td>
                        <td>{formatDateTime(r.read_at)}</td>
                      </tr>
                    ))
                  )}
                </tbody>
              </table>
            </div>

            <h4 style={{ marginBottom: 8, fontSize: 13 }}>Pending / Unread Recipients ({(trackingModal.unread_users || []).length})</h4>
            <div className="table-responsive">
              <table className="data-table">
                <thead><tr><th>User</th><th>Organization</th><th>Role</th></tr></thead>
                <tbody>
                  {(trackingModal.unread_users || []).length === 0 ? (
                    <tr><td colSpan={3} className="empty-state">All targeted recipients have read this announcement.</td></tr>
                  ) : (
                    trackingModal.unread_users.map((u) => (
                      <tr key={u.id}>
                        <td><strong>{u.name}</strong><div className="muted-cell">{u.email}</div></td>
                        <td>{u.company_name}</td>
                        <td>{u.role}</td>
                      </tr>
                    ))
                  )}
                </tbody>
              </table>
            </div>
          </div>
        </div>
      )}

      <ConfirmModal
        open={Boolean(delTarget)}
        title="Delete Announcement"
        message={`Permanently delete "${delTarget?.title}" and its read-tracking receipts?`}
        confirmLabel="Delete Announcement"
        onCancel={() => setDelTarget(null)}
        onConfirm={async () => {
          try {
            await apiDelete(`/api/saas/announcements/${delTarget.id}`);
            addToast('Announcement deleted.', 'success');
            setDelTarget(null);
            await loadAnnouncements();
            refreshAuth();
          } catch (err) {
            addToast(err.message || 'Delete failed.', 'error');
          }
        }}
      />
    </SaasLayout>
  );
}

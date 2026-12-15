import React, { useEffect, useMemo, useState } from 'react';
import { Link } from 'react-router-dom';
import { CheckSquare, ChevronLeft, ChevronRight, Search, Trash2 } from 'lucide-react';
import { PriorityBadge, SlaBadge, StatusBadge } from './StatusBadge';
import { formatDateTime } from '../utils/format';

export default function TicketQueueTable({
  tickets = [],
  categories = [],
  detailPrefix = '/admin/ticket',
  initialFilter = '',
  initialQuery = '',
  canEdit = true,
  canDelete = false,
  onBulkUpdate,
  onDeleteTicket,
}) {
  const [search, setSearch] = useState(initialQuery);
  const [statusFilter, setStatusFilter] = useState('all');
  const [priorityFilter, setPriorityFilter] = useState('all');
  const [categoryFilter, setCategoryFilter] = useState('all');
  const [unassignedOnly, setUnassignedOnly] = useState(initialFilter === 'unassigned');
  const [sortBy, setSortBy] = useState('newest');
  const [selectedIds, setSelectedIds] = useState([]);
  const [bulkStatus, setBulkStatus] = useState('In Progress');
  const [page, setPage] = useState(1);
  const pageSize = 15;

  useEffect(() => {
    setUnassignedOnly(initialFilter === 'unassigned');
  }, [initialFilter]);

  useEffect(() => {
    if (initialQuery !== undefined) setSearch(initialQuery);
  }, [initialQuery]);

  const filtered = useMemo(() => {
    const q = search.trim().toLowerCase();
    const list = tickets.filter((t) => {
      if (unassignedOnly && t.assigned_to) return false;
      if (statusFilter !== 'all' && (t.status || '').toLowerCase() !== statusFilter) return false;
      if (priorityFilter !== 'all' && (t.priority || '').toLowerCase() !== priorityFilter) return false;
      if (categoryFilter !== 'all' && (t.category || '') !== categoryFilter) return false;
      if (!q) return true;
      return (
        String(t.ticket_number || t.id).toLowerCase().includes(q) ||
        (t.title || '').toLowerCase().includes(q) ||
        (t.user_name || '').toLowerCase().includes(q) ||
        (t.technician_name || '').toLowerCase().includes(q) ||
        (t.category || '').toLowerCase().includes(q)
      );
    });

    const pWeight = { Critical: 4, High: 3, Medium: 2, Low: 1 };
    if (sortBy === 'priority') {
      return [...list].sort((a, b) => (pWeight[b.priority] || 0) - (pWeight[a.priority] || 0));
    }
    if (sortBy === 'oldest') {
      return [...list].sort((a, b) => a.id - b.id);
    }
    return [...list].sort((a, b) => b.id - a.id);
  }, [tickets, search, statusFilter, priorityFilter, categoryFilter, unassignedOnly, sortBy]);

  const totalPages = Math.max(1, Math.ceil(filtered.length / pageSize));
  const safePage = Math.min(page, totalPages);
  const paged = filtered.slice((safePage - 1) * pageSize, safePage * pageSize);

  const toggleSelect = (id) => {
    setSelectedIds((prev) => (prev.includes(id) ? prev.filter((x) => x !== id) : [...prev, id]));
  };

  const toggleAllVisible = () => {
    const visibleIds = paged.map((t) => t.id);
    const allSelected = visibleIds.length > 0 && visibleIds.every((id) => selectedIds.includes(id));
    if (allSelected) {
      setSelectedIds((prev) => prev.filter((id) => !visibleIds.includes(id)));
    } else {
      setSelectedIds((prev) => Array.from(new Set([...prev, ...visibleIds])));
    }
  };

  const handleBulk = async () => {
    if (!selectedIds.length || !onBulkUpdate) return;
    await onBulkUpdate(selectedIds, bulkStatus);
    setSelectedIds([]);
  };

  return (
    <section className="card">
      <div className="card-body" style={{ borderBottom: '1px solid var(--border-subtle)', paddingBottom: 14 }}>
        <div style={{ display: 'flex', flexWrap: 'wrap', gap: 10, alignItems: 'center', justifyContent: 'space-between' }}>
          <div style={{ display: 'flex', flexWrap: 'wrap', gap: 8, alignItems: 'center', flex: 1 }}>
            <div style={{ position: 'relative', flex: '1 1 220px', maxWidth: 320 }}>
              <Search size={14} style={{ position: 'absolute', left: 10, top: '50%', transform: 'translateY(-50%)', color: 'var(--text-secondary)' }} />
              <input
                type="search"
                className="form-control"
                style={{ paddingLeft: 30 }}
                value={search}
                onChange={(e) => { setSearch(e.target.value); setPage(1); }}
                placeholder="Search ID, subject, requester, agent..."
              />
            </div>

            <select className="form-control" style={{ width: 'auto' }} value={statusFilter} onChange={(e) => { setStatusFilter(e.target.value); setPage(1); }}>
              <option value="all">All Statuses</option>
              <option value="open">Open</option>
              <option value="in progress">In Progress</option>
              <option value="pending">Pending</option>
              <option value="resolved">Resolved</option>
              <option value="closed">Closed</option>
            </select>

            <select className="form-control" style={{ width: 'auto' }} value={priorityFilter} onChange={(e) => { setPriorityFilter(e.target.value); setPage(1); }}>
              <option value="all">All Priorities</option>
              <option value="critical">Critical</option>
              <option value="high">High</option>
              <option value="medium">Medium</option>
              <option value="low">Low</option>
            </select>

            <select className="form-control" style={{ width: 'auto' }} value={categoryFilter} onChange={(e) => { setCategoryFilter(e.target.value); setPage(1); }}>
              <option value="all">All Categories</option>
              {categories.map((c) => <option key={c} value={c}>{c}</option>)}
            </select>

            <select className="form-control" style={{ width: 'auto' }} value={sortBy} onChange={(e) => setSortBy(e.target.value)}>
              <option value="newest">Newest First</option>
              <option value="oldest">Oldest First</option>
              <option value="priority">Highest Priority</option>
            </select>

            <label style={{ display: 'inline-flex', alignItems: 'center', gap: 6, fontSize: 12.5, cursor: 'pointer' }}>
              <input type="checkbox" checked={unassignedOnly} onChange={(e) => { setUnassignedOnly(e.target.checked); setPage(1); }} />
              <span>Unassigned only</span>
            </label>
          </div>

          {canEdit && selectedIds.length > 0 && (
            <div style={{ display: 'flex', alignItems: 'center', gap: 8 }}>
              <span style={{ fontSize: 12.5, fontWeight: 600 }}>{selectedIds.length} selected</span>
              <select className="form-control" style={{ width: 'auto' }} value={bulkStatus} onChange={(e) => setBulkStatus(e.target.value)}>
                <option value="Open">Open</option>
                <option value="In Progress">In Progress</option>
                <option value="Pending">Pending</option>
                <option value="Resolved">Resolved</option>
                <option value="Closed">Closed</option>
              </select>
              <button type="button" className="btn btn-primary btn-sm" onClick={handleBulk}>
                <CheckSquare size={14} /> Apply Bulk Status
              </button>
            </div>
          )}
        </div>
      </div>

      <div className="table-responsive">
        <table className="data-table">
          <thead>
            <tr>
              {canEdit && (
                <th style={{ width: 34 }}>
                  <input
                    type="checkbox"
                    checked={paged.length > 0 && paged.every((t) => selectedIds.includes(t.id))}
                    onChange={toggleAllVisible}
                    aria-label="Select visible tickets"
                  />
                </th>
              )}
              <th>Ticket</th>
              <th>Requester</th>
              <th>Assigned Agent</th>
              <th>Category</th>
              <th>Priority</th>
              <th>Status</th>
              <th>SLA Status</th>
              <th>Created</th>
              <th>Actions</th>
            </tr>
          </thead>
          <tbody>
            {paged.length === 0 ? (
              <tr>
                <td colSpan={canEdit ? 10 : 9} className="empty-state">No tickets match these criteria.</td>
              </tr>
            ) : (
              paged.map((t) => (
                <tr key={t.id} className={t.sla_info?.breached ? 'sla-breach-row' : ''}>
                  {canEdit && (
                    <td>
                      <input
                        type="checkbox"
                        checked={selectedIds.includes(t.id)}
                        onChange={() => toggleSelect(t.id)}
                        aria-label={`Select ticket ${t.ticket_number || t.id}`}
                      />
                    </td>
                  )}
                  <td>
                    <Link to={`${detailPrefix}/${t.id}`} style={{ fontWeight: 600 }}>
                      <span className="ticket-id">{t.ticket_number || `TCK-${t.id}`}</span>
                    </Link>
                    <div style={{ fontWeight: 600, fontSize: 13 }}>{t.title}</div>
                  </td>
                  <td>
                    <div>{t.user_name || 'Employee'}</div>
                    <div style={{ fontSize: 11.5, color: 'var(--text-secondary)' }}>{t.user_email}</div>
                  </td>
                  <td>{t.technician_name || <span style={{ color: 'var(--text-secondary)' }}>Unassigned</span>}</td>
                  <td>{t.category || 'General'}</td>
                  <td><PriorityBadge priority={t.priority} /></td>
                  <td><StatusBadge status={t.status} /></td>
                  <td><SlaBadge sla={t.sla_info} /></td>
                  <td style={{ whiteSpace: 'nowrap', fontSize: 12 }}>{formatDateTime(t.created_at)}</td>
                  <td>
                    <div style={{ display: 'flex', gap: 6 }}>
                      <Link to={`${detailPrefix}/${t.id}`} className="btn btn-secondary btn-sm">Open</Link>
                      {canDelete && onDeleteTicket && (
                        <button type="button" className="btn btn-danger btn-sm" onClick={() => onDeleteTicket(t)} title="Delete ticket">
                          <Trash2 size={13} />
                        </button>
                      )}
                    </div>
                  </td>
                </tr>
              ))
            )}
          </tbody>
        </table>
      </div>

      {totalPages > 1 && (
        <div className="card-body" style={{ display: 'flex', justifyContent: 'space-between', alignItems: 'center', borderTop: '1px solid var(--border-subtle)' }}>
          <span style={{ fontSize: 12.5, color: 'var(--text-secondary)' }}>
            Showing {(safePage - 1) * pageSize + 1}–{Math.min(safePage * pageSize, filtered.length)} of {filtered.length} tickets
          </span>
          <div style={{ display: 'flex', gap: 6 }}>
            <button type="button" className="btn btn-secondary btn-sm" disabled={safePage <= 1} onClick={() => setPage(safePage - 1)}>
              <ChevronLeft size={14} /> Prev
            </button>
            <button type="button" className="btn btn-secondary btn-sm" disabled={safePage >= totalPages} onClick={() => setPage(safePage + 1)}>
              Next <ChevronRight size={14} />
            </button>
          </div>
        </div>
      )}
    </section>
  );
}

import React from 'react';

export function PriorityBadge({ priority }) {
  const p = (priority || 'Medium').toLowerCase();
  const cls =
    p === 'critical'
      ? 'priority-critical'
      : p === 'high'
      ? 'priority-high'
      : p === 'low'
      ? 'priority-low'
      : 'priority-medium';
  return <span className={`badge ${cls}`}>{priority || 'Medium'}</span>;
}

export function StatusBadge({ status }) {
  const s = (status || 'Open').toLowerCase();
  const cls =
    s === 'resolved'
      ? 'status-resolved'
      : s === 'in progress' || s === 'active'
      ? 'status-in-progress'
      : s === 'pending'
      ? 'status-pending'
      : s === 'closed' || s === 'suspended' || s === 'canceled'
      ? 'status-closed'
      : 'status-open';
  return <span className={`badge ${cls}`}>{status || 'Open'}</span>;
}

export function SlaBadge({ sla }) {
  if (!sla) return null;
  const level = sla.level || 'ok';
  const cls =
    level === 'danger'
      ? 'sla-breached'
      : level === 'warning'
      ? 'sla-warning'
      : 'sla-ontrack';
  return <span className={`sla-pill ${cls}`}>{sla.label || 'On Track'}</span>;
}

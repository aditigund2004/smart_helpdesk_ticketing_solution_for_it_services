import React from 'react';
import { AlertTriangle, Check, Info, Megaphone, ShieldAlert, Sparkles, Wrench } from 'lucide-react';
import { formatDateTime } from '../utils/format';

function categoryIcon(category) {
  switch (category) {
    case 'Maintenance':
      return <Wrench size={15} />;
    case 'Security Alerts':
      return <ShieldAlert size={15} />;
    case 'New Features':
      return <Sparkles size={15} />;
    case 'System Updates':
      return <Megaphone size={15} />;
    default:
      return <Info size={15} />;
  }
}

export function AnnouncementPreviewCard({ announcement, onMarkRead, previewMode = false }) {
  const prio = (announcement.priority || 'Medium').toLowerCase();
  const isUrgent = prio === 'critical' || prio === 'high' || announcement.category === 'Security Alerts';
  const prioBadgeClass =
    prio === 'critical'
      ? 'priority-critical'
      : prio === 'high'
      ? 'priority-high'
      : prio === 'low'
      ? 'priority-low'
      : 'priority-medium';

  return (
    <div
      className={`ann-alert-card ${isUrgent ? 'ann-alert-urgent' : ''} ${announcement.is_read ? 'ann-alert-read' : ''}`}
      role="region"
      aria-label={`Announcement: ${announcement.title}`}
    >
      <div className="ann-alert-main">
        <div className="ann-alert-head">
          <span className="ann-cat-pill">
            {categoryIcon(announcement.category)}
            <span>{announcement.category || 'General Notices'}</span>
          </span>
          <span className={`badge ${prioBadgeClass}`}>{announcement.priority || 'Medium'}</span>
          {!announcement.is_read && !previewMode && <span className="ann-unread-dot">Unread</span>}
          {announcement.expires_at && (
            <span className="ann-meta-date">Valid until {formatDateTime(announcement.expires_at)}</span>
          )}
        </div>
        <strong className="ann-alert-title">{announcement.title}</strong>
        {announcement.is_html !== 0 ? (
          <div
            className="ann-alert-body"
            dangerouslySetInnerHTML={{ __html: announcement.message || '' }}
          />
        ) : (
          <div className="ann-alert-body">{announcement.message}</div>
        )}
      </div>

      {!previewMode && onMarkRead && !announcement.is_read && (
        <button
          type="button"
          className="btn btn-secondary btn-sm ann-ack-btn"
          onClick={() => onMarkRead(announcement.id)}
        >
          <Check size={14} /> Mark as Read
        </button>
      )}
    </div>
  );
}

export default function AnnouncementAlerts({ announcements = [], onMarkRead }) {
  if (!announcements || announcements.length === 0) return null;
  const unread = announcements.filter((a) => !a.is_read);
  const visible = unread.length > 0 ? unread.slice(0, 4) : [];
  if (visible.length === 0) return null;

  return (
    <div className="ann-stack" style={{ marginBottom: 18 }}>
      {visible.map((ann) => (
        <AnnouncementPreviewCard key={ann.id} announcement={ann} onMarkRead={onMarkRead} />
      ))}
    </div>
  );
}

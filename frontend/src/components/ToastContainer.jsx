import React from 'react';
import { CheckCircle2, AlertCircle, AlertTriangle, Info, X } from 'lucide-react';
import { useAuth } from '../context/AuthContext';

export default function ToastContainer() {
  const { toasts, removeToast } = useAuth();
  if (!toasts.length) return null;

  const iconFor = (type) => {
    if (type === 'success') return <CheckCircle2 size={16} color="var(--success)" />;
    if (type === 'error' || type === 'danger') return <AlertCircle size={16} color="var(--danger)" />;
    if (type === 'warning') return <AlertTriangle size={16} color="var(--warning)" />;
    return <Info size={16} color="var(--brand-600)" />;
  };

  return (
    <div className="toast-container" role="status" aria-live="polite">
      {toasts.map((t) => (
        <div key={t.id} className={`toast-item toast-${t.type === 'danger' ? 'error' : t.type}`}>
          <div style={{ display: 'flex', alignItems: 'center', gap: 8 }}>
            {iconFor(t.type)}
            <span>{t.message}</span>
          </div>
          <button
            type="button"
            className="toast-close"
            onClick={() => removeToast(t.id)}
            aria-label="Dismiss notification"
          >
            <X size={14} />
          </button>
        </div>
      ))}
    </div>
  );
}

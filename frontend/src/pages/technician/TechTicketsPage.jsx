import React, { useCallback, useEffect, useState } from 'react';
import { useSearchParams } from 'react-router-dom';
import { apiDelete, apiGet, apiPost } from '../../api/client';
import { useAuth } from '../../context/AuthContext';
import PortalLayout from '../../components/PortalLayout';
import TicketQueueTable from '../../components/TicketQueueTable';
import ConfirmModal from '../../components/ConfirmModal';

export default function TechTicketsPage() {
  const [searchParams] = useSearchParams();
  const { addToast, hasPerm } = useAuth();
  const [tickets, setTickets] = useState([]);
  const [categories, setCategories] = useState([]);
  const [allowDelete, setAllowDelete] = useState(false);
  const [loading, setLoading] = useState(true);
  const [delTarget, setDelTarget] = useState(null);

  const loadTickets = useCallback(async () => {
    setLoading(true);
    try {
      const res = await apiGet('/api/technician/tickets');
      setTickets(res.tickets || []);
      setCategories(res.categories || []);
      setAllowDelete(Boolean(res.allow_delete));
    } catch (err) {
      addToast(err.message || 'Unable to load tickets.', 'error');
    } finally {
      setLoading(false);
    }
  }, [addToast]);

  useEffect(() => {
    loadTickets();
  }, [loadTickets]);

  const handleBulkUpdate = async (ticketIds, status) => {
    try {
      const res = await apiPost('/api/technician/tickets/bulk', { ticket_ids: ticketIds, status });
      addToast(res.message || 'Tickets updated.', 'success');
      loadTickets();
    } catch (err) {
      addToast(err.message || 'Bulk update failed.', 'error');
    }
  };

  const handleConfirmDelete = async () => {
    if (!delTarget) return;
    try {
      await apiDelete(`/api/technician/ticket/${delTarget.id}`);
      addToast('Ticket deleted.', 'success');
      setDelTarget(null);
      loadTickets();
    } catch (err) {
      addToast(err.message || 'Could not delete ticket.', 'error');
    }
  };

  return (
    <PortalLayout portalRole="technician">
      <div className="page-header">
        <div>
          <div className="breadcrumb"><span>Agent Desk</span> &rsaquo; <span>Ticket Management</span></div>
          <h1 className="page-title">
            {searchParams.get('filter') === 'unassigned' ? 'Unassigned Tickets' : 'All Organization Tickets'}
          </h1>
          <p className="page-subtitle">Filter, triage, bulk update, and review SLA compliance across tickets.</p>
        </div>
      </div>

      {loading ? (
        <div className="card"><div className="card-body">Loading ticket queue...</div></div>
      ) : (
        <TicketQueueTable
          tickets={tickets}
          categories={categories}
          detailPrefix="/technician/ticket"
          initialFilter={searchParams.get('filter') || ''}
          initialQuery={searchParams.get('q') || ''}
          canEdit={hasPerm('tickets.core', 'edit')}
          canDelete={allowDelete && hasPerm('tickets.core', 'delete')}
          onBulkUpdate={handleBulkUpdate}
          onDeleteTicket={(t) => setDelTarget(t)}
        />
      )}

      <ConfirmModal
        open={Boolean(delTarget)}
        title="Delete Ticket"
        message={`Delete ticket ${delTarget?.ticket_number || delTarget?.id}?`}
        confirmLabel="Delete"
        onCancel={() => setDelTarget(null)}
        onConfirm={handleConfirmDelete}
      />
    </PortalLayout>
  );
}

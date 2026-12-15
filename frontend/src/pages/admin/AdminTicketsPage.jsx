import React, { useCallback, useEffect, useState } from 'react';
import { useSearchParams } from 'react-router-dom';
import { apiGet, apiPost } from '../../api/client';
import { useAuth } from '../../context/AuthContext';
import PortalLayout from '../../components/PortalLayout';
import TicketQueueTable from '../../components/TicketQueueTable';

export default function AdminTicketsPage() {
  const [searchParams] = useSearchParams();
  const { addToast, hasPerm } = useAuth();
  const [tickets, setTickets] = useState([]);
  const [categories, setCategories] = useState([]);
  const [loading, setLoading] = useState(true);

  const loadTickets = useCallback(async () => {
    setLoading(true);
    try {
      const res = await apiGet('/api/admin/tickets');
      setTickets(res.tickets || []);
      setCategories(res.categories || []);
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
      const res = await apiPost('/api/admin/tickets/bulk', { ticket_ids: ticketIds, status });
      addToast(res.message || 'Bulk update completed.', 'success');
      loadTickets();
    } catch (err) {
      addToast(err.message || 'Bulk update failed.', 'error');
    }
  };

  return (
    <PortalLayout portalRole="company_admin">
      <div className="page-header">
        <div>
          <div className="breadcrumb"><span>Service Desk</span> &rsaquo; <span>Ticket Management</span></div>
          <h1 className="page-title">
            {searchParams.get('filter') === 'unassigned' ? 'Unassigned Queue' : 'All Support Tickets'}
          </h1>
          <p className="page-subtitle">Search, filter, sort, bulk-update, and assign incoming requests.</p>
        </div>
      </div>

      {loading ? (
        <div className="card"><div className="card-body">Loading tickets...</div></div>
      ) : (
        <TicketQueueTable
          tickets={tickets}
          categories={categories}
          detailPrefix="/admin/ticket"
          initialFilter={searchParams.get('filter') || ''}
          initialQuery={searchParams.get('q') || ''}
          canEdit={hasPerm('tickets.core', 'edit')}
          onBulkUpdate={handleBulkUpdate}
        />
      )}
    </PortalLayout>
  );
}

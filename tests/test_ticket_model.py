import pytest
from datetime import datetime, timedelta
from app.models.ticket_model import create_ticket, get_user_tickets
from app.models.user_model import get_connection
from app.models.ticket_model import escalate_ticket, get_ticket_by_id


# ✅ TEST 1: Create Ticket
def test_create_ticket():

    conn = get_connection()
    cur = conn.cursor()

    data = {
        "ticket_number": "TCK-TEST123",
        "user_id": 1,
        "title": "Test Ticket",
        "category": "Software",
        "subcategory": "Installation",
        "description": "Test description",
        "priority": "High",
        "assigned_to": None,
        "attachments": "",
        "first_response_due": datetime.now() + timedelta(minutes=30),
        "resolution_due": datetime.now() + timedelta(hours=2)
    }

    create_ticket(data)

    # verify inserted
    cur.execute("SELECT * FROM tickets WHERE ticket_number=%s", ("TCK-TEST123",))
    ticket = cur.fetchone()

    assert ticket is not None

    # 🧹 cleanup
    cur.execute("DELETE FROM tickets WHERE ticket_number=%s", ("TCK-TEST123",))
    conn.commit()

    cur.close()
    conn.close()
    
def test_ticket_escalation():
    
    ticket_id = 1  # existing ticket

    escalate_ticket(ticket_id)

    ticket = get_ticket_by_id(ticket_id)

    assert ticket["escalated"] == 1
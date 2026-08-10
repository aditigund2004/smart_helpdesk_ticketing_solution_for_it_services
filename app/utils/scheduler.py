from datetime import datetime
from app.models.ticket_model import get_all_tickets, escalate_ticket

def check_sla_and_escalate():

    tickets = get_all_tickets()

    for t in tickets:
        if t["status"] != "Resolved" and t.get("resolution_due"):

            if datetime.now() > t["resolution_due"]:

                if not t.get("escalated"):
                    print(f"🚨 Escalating Ticket: {t['ticket_number']}")

                    escalate_ticket(t["id"])
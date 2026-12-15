from app import mysql
from datetime import datetime, timedelta
from MySQLdb.cursors import DictCursor
from flask import has_request_context, session

from app.models.sla_model import get_sla_rules

def get_sla(priority):

    cur = mysql.connection.cursor(DictCursor)

    if has_request_context() and session.get("company_id"):
        cur.execute("SELECT * FROM sla_rules WHERE priority=%s AND company_id=%s LIMIT 1",
                    (priority, session.get("company_id")))
    else:
        cur.execute("SELECT * FROM sla_rules WHERE priority=%s LIMIT 1", (priority,))

    sla = cur.fetchone()
    cur.close()

    return sla


def calculate_sla_times(priority):
    
    now = datetime.now()
    
    rules = get_sla_rules()

    priority = priority.lower().strip()

    # 🎯 SLA RULES
    if priority in ["critical", "high"]:
        first_response = now + timedelta(minutes=30)   # quick response
        resolution = now + timedelta(hours=2)

    elif priority == "medium":
        first_response = now + timedelta(hours=1)
        resolution = now + timedelta(hours=6)

    else:  # low
        first_response = now + timedelta(hours=2)
        resolution = now + timedelta(hours=8)
        
    sla = get_sla(priority)

    if not sla:
        return now + timedelta(hours=1), now + timedelta(hours=4)

    first_response = now + timedelta(
        minutes=sla.get("first_response_minutes", 30)
    )

    resolution = now + timedelta(
        hours=sla.get("resolution_hours", 4)
    )

    return first_response, resolution

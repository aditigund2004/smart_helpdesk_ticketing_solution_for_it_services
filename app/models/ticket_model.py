from datetime import datetime

from app import mysql
from app.models.user_model import get_connection
from flask_mysqldb import MySQL
from flask import current_app, has_request_context, session
from MySQLdb.cursors import DictCursor

from app.models.user_model import get_connection

# ---------------- CREATE TICKET ----------------

def create_ticket(data):
    company_id = data.get("company_id") or (session.get("company_id") if has_request_context() else None)
    from app.models.saas_model import ensure_within_plan
    ensure_within_plan(company_id, "tickets")
    
    connection = get_connection()
    cursor = connection.cursor()

    query = """
    INSERT INTO tickets
    (ticket_number,user_id,title,category,subcategory,
    description,priority,status,assigned_to,
    attachments,first_response_due,resolution_due,company_id)
    VALUES (%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s)
    """

    cursor.execute(query, (
        data["ticket_number"],
        data["user_id"],
        data["title"],
        data["category"],
        data["subcategory"],
        data["description"],
        data["priority"],
        "Open",
        data["assigned_to"],
        data["attachments"],
        data["first_response_due"],
        data["resolution_due"],
        company_id
    ))
    ticket_id = cursor.lastrowid
    if data.get("department"):
        cursor.execute("UPDATE tickets SET department=%s WHERE id=%s", (data.get("department"), ticket_id))

    connection.commit()

    cursor.close()
    connection.close()

# ---------------- USER TICKETS ----------------
def get_user_tickets(user_id):
    
    cur = mysql.connection.cursor(cursorclass=DictCursor)

    query = """
    SELECT * FROM tickets
    WHERE user_id = %s
    ORDER BY 
        CASE 
            WHEN priority = 'High' THEN 1
            WHEN priority = 'Medium' THEN 2
            WHEN priority = 'Low' THEN 3
            ELSE 4
        END,
        created_at DESC
"""
    args = [user_id]
    if has_request_context() and session.get("company_id"):
        query = query.replace("WHERE user_id = %s", "WHERE user_id = %s AND company_id = %s")
        args.append(session["company_id"])
    cur.execute(query, tuple(args))

    tickets = cur.fetchall()
    cur.close()
    for t in tickets:
        if t["status"] != "Resolved" and t["resolution_due"]:
            t["sla_breached"] = datetime.now() > t["resolution_due"]
        else:
            t["sla_breached"] = False

    return tickets

# ---------------- TECHNICIAN / ADMIN ----------------

def get_all_tickets():
    
    cur = mysql.connection.cursor(cursorclass=DictCursor)

    query = """
    SELECT 
        t.id,
        t.ticket_number,
        u.name AS user_name,                 -- ticket creator
        u.email AS user_email,
        tech.name AS technician_name,        -- assigned technician
        tech.email AS technician_email,
        t.title,
        t.description,
        t.category,
        t.priority,
        t.status,
        t.assigned_to,
        t.created_at,
        t.updated_at,
        t.escalated,
        t.first_response_due,
        t.resolution_due
    FROM tickets t
    JOIN users u ON t.user_id = u.id
    LEFT JOIN users tech ON t.assigned_to = tech.id
    WHERE 1=1
    """
    args = []
    if has_request_context():
        role = session.get("role")
        if role != "super_admin":
            query += " AND t.company_id=%s"
            args.append(session.get("company_id"))
        if role == "technician":
            query += " AND t.assigned_to=%s"
            args.append(session.get("user_id"))
        elif role == "user":
            query += " AND t.user_id=%s"
            args.append(session.get("user_id"))
    query += " ORDER BY t.created_at DESC"
    cur.execute(query, tuple(args))

    tickets = cur.fetchall()
    cur.close()

    return tickets


def get_ticket_by_id(ticket_id):
    
    cur = mysql.connection.cursor(cursorclass=DictCursor)

    query = """
        SELECT 
            t.*,
            u.name AS technician_name,
            u.email AS technician_email,
            u.team AS technician_team,
            req.name AS requester_name,
            req.email AS requester_email
        FROM tickets t
        LEFT JOIN users u ON t.assigned_to = u.id
        LEFT JOIN users req ON t.user_id = req.id
        WHERE t.id=%s
    """
    args = [ticket_id]
    if has_request_context():
        role = session.get("role")
        if role != "super_admin":
            query += " AND t.company_id=%s"
            args.append(session.get("company_id"))
        if role == "user":
            query += " AND t.user_id=%s"
            args.append(session.get("user_id"))
        elif role == "technician":
            query += " AND t.assigned_to=%s"
            args.append(session.get("user_id"))
    cur.execute(query, tuple(args))

    ticket = cur.fetchone()
    cur.close()

    return ticket



# ---------------- UPDATE STATUS ----------------
def update_ticket_status(ticket_id, status, technician, priority=None):

    cur = mysql.connection.cursor()
    if has_request_context() and technician is not None:
        cur.execute("SELECT id FROM users WHERE id=%s AND company_id=%s AND role='technician'",
                    (technician, session.get("company_id")))
        if not cur.fetchone():
            cur.close()
            return

    if priority:
        cur.execute("""
            UPDATE tickets
            SET status=%s,
                assigned_to=%s,
                priority=%s,
                updated_at=NOW()
            WHERE id=%s AND company_id=%s
        """, (status, technician, priority, ticket_id, session.get("company_id") if has_request_context() else None))
    else:
        cur.execute("""
            UPDATE tickets
            SET status=%s,
                assigned_to=%s,
                updated_at=NOW()
            WHERE id=%s AND company_id=%s
        """, (status, technician, ticket_id, session.get("company_id") if has_request_context() else None))

    mysql.connection.commit()

    cur.close()


def bulk_update_tickets_status(ticket_ids, status):
    if not ticket_ids or not status:
        return
    cur = mysql.connection.cursor()
    placeholders = ",".join(["%s"] * len(ticket_ids))
    query = f"""
        UPDATE tickets
        SET status=%s,
            updated_at=NOW()
        WHERE id IN ({placeholders})
    """
    args = [status] + list(ticket_ids)
    if has_request_context() and session.get("role") != "super_admin":
        query += " AND company_id=%s"
        args.append(session.get("company_id"))
        if session.get("role") == "technician":
            query += " AND assigned_to=%s"
            args.append(session.get("user_id"))
    cur.execute(query, tuple(args))
    mysql.connection.commit()
    cur.close()

# ---------------- COMMENTS ----------------
def get_ticket_comments(ticket_id):

    cur = mysql.connection.cursor(cursorclass=DictCursor)

    cur.execute("""
        SELECT * FROM comments
        WHERE ticket_id=%s
        ORDER BY created_at DESC
    """, (ticket_id,))

    comments = cur.fetchall()

    cur.close()

    return comments

def add_comment(ticket_id, user, message, type):
    
    cur = mysql.connection.cursor()

    if has_request_context() and session.get("role") != "super_admin":
        cur.execute("""INSERT INTO comments(ticket_id,user,message,type)
                     SELECT id,%s,%s,%s FROM tickets WHERE id=%s AND company_id=%s""",
                    (user, message, type, ticket_id, session.get("company_id")))
    else:
        cur.execute("""INSERT INTO comments(ticket_id,user,message,type)
                     VALUES(%s,%s,%s,%s)""", (ticket_id, user, message, type))

    mysql.connection.commit()

    cur.close()




def get_technician_by_category_priority(category, priority):
    
    connection = get_connection()
    cursor = connection.cursor(dictionary=True)

    category_map = {
        "hardware": "Hardware",
        "software": "Software",
        "network": "Networking",
        "networking": "Networking",
        "vpn": "Networking",
        "email": "Software",
        "password": "Software",
        "access / login": "Software"
    }

    team = None
    if has_request_context() and session.get("company_id"):
        cursor.execute("SELECT team FROM ticket_categories WHERE company_id=%s AND LOWER(name)=LOWER(%s) AND is_active=1 LIMIT 1",
                       (session.get("company_id"), category))
        category_row = cursor.fetchone()
        team = category_row.get("team") if category_row else None
    team = team or category_map.get(category.lower().strip(), "Software")

    query = """
    SELECT * FROM users
    WHERE role='technician' AND team=%s AND status='active'
    """
    args = [team]
    if has_request_context() and session.get("company_id"):
        query += " AND company_id=%s"
        args.append(session.get("company_id"))
    cursor.execute(query, tuple(args))
    technicians = cursor.fetchall()

    cursor.close()
    connection.close()

    if not technicians:
        return None

    from app.models.ticket_model import get_technician_ticket_count

    MAX_ACTIVE_TICKETS = 3  # 🔥 you can change

    available_techs = []
    busy_techs = []

    for tech in technicians:
        count = get_technician_ticket_count(tech["id"])

        if count < MAX_ACTIVE_TICKETS:
            available_techs.append((tech, count))
        else:
            busy_techs.append((tech, count))

    # ✅ PRIORITY 1: Assign to available technician (least load)
    if available_techs:
        selected = min(available_techs, key=lambda x: x[1])[0]
        return selected["id"]

    # ⚠️ PRIORITY 2: All busy → assign least loaded anyway
    selected = min(busy_techs, key=lambda x: x[1])[0]
    return selected["id"]


# ---------------- TECHNICIAN TICKETS ----------------

def get_technician_tickets(technician_id):
    
    cur = mysql.connection.cursor(cursorclass=DictCursor)

    # Get technician team
    cur.execute("SELECT team, company_id FROM users WHERE id=%s", (technician_id,))
    tech = cur.fetchone()

    if not tech:
        return []

    team = tech["team"]

    # Map team → category
    team_category_map = {
        "Hardware": ["Hardware"],
        "Software": ["Software", "Access / Login"],
        "Networking": ["Network", "Networking", "VPN"]
    }

    categories = team_category_map.get(team, [])
    if not categories:
        cur.close()
        return []

    format_strings = ",".join(["%s"] * len(categories))

    query = f"""
        SELECT 
            t.id,
            t.ticket_number,
            u.name AS user_name,
            u.email AS user_email,
            t.title,
            t.description,
            t.category,
            t.priority,
            t.status,
            t.assigned_to,
            t.attachments,
            t.escalated,
            t.created_at,
            t.updated_at,
            t.first_response_due,
            t.resolution_due
        FROM tickets t
        JOIN users u ON t.user_id = u.id
        WHERE t.category IN ({format_strings}) AND t.assigned_to=%s AND t.company_id=%s
        ORDER BY t.created_at DESC
    """

    cur.execute(query, tuple(categories) + (technician_id, tech["company_id"]))

    tickets = cur.fetchall()
    cur.close()
     # ✅ SLA CHECK
    from datetime import datetime

    # ✅ SLA + AUTO ESCALATION
    for t in tickets:
        if t["status"] != "Resolved" and t.get("resolution_due"):
            
            if datetime.now() > t["resolution_due"]:
                t["sla_breached"] = True

                # 🔥 AUTO ESCALATE
                if not t.get("escalated"):
                    escalate_ticket(t["id"])
                    t["escalated"] = 1
            else:
                t["sla_breached"] = False
        else:
            t["sla_breached"] = False

    return tickets


def get_technician_ticket_count(technician_id):
    
    connection = get_connection()
    cursor = connection.cursor()

    query = """
    SELECT COUNT(*) FROM tickets
    WHERE assigned_to=%s AND status != 'Resolved'
    """
    args = [technician_id]
    if has_request_context() and session.get("role") != "super_admin":
        query += " AND company_id=%s"
        args.append(session.get("company_id"))
    cursor.execute(query, tuple(args))
    count = cursor.fetchone()[0]

    cursor.close()
    connection.close()

    return count

def escalate_ticket(ticket_id):
    
    cur = mysql.connection.cursor()

    cur.execute("""
        UPDATE tickets
        SET escalated = 1
        WHERE id = %s
    """, (ticket_id,))

    mysql.connection.commit()
    cur.close()
    
    
def delete_ticket(ticket_id):
    
    cur = mysql.connection.cursor()

    query = "DELETE FROM tickets WHERE id = %s"
    args = [ticket_id]
    if has_request_context():
        if session.get("role") == "user":
            query += " AND user_id=%s"
            args.append(session.get("user_id"))
        elif session.get("role") != "super_admin":
            query += " AND company_id=%s"
            args.append(session.get("company_id"))
            if session.get("role") == "technician":
                query += " AND assigned_to=%s"
                args.append(session.get("user_id"))
    cur.execute(query, tuple(args))

    mysql.connection.commit()
    cur.close()

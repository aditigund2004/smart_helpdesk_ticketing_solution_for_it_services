from datetime import datetime

from app import mysql
from app.models.user_model import get_connection
from flask_mysqldb import MySQL
from flask import current_app
from MySQLdb.cursors import DictCursor

from app.models.user_model import get_connection

# ---------------- CREATE TICKET ----------------

def create_ticket(data):
    
    connection = get_connection()
    cursor = connection.cursor()

    query = """
    INSERT INTO tickets
    (ticket_number,user_id,title,category,subcategory,
    description,priority,status,assigned_to,
    attachments,first_response_due,resolution_due)
    VALUES (%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s)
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
        data["resolution_due"]
    ))

    connection.commit()

    cursor.close()
    connection.close()

# ---------------- USER TICKETS ----------------
def get_user_tickets(user_id):
    
    cur = mysql.connection.cursor(cursorclass=DictCursor)

    cur.execute("""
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
""", (user_id,))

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

    cur.execute("""
    SELECT 
        t.id,
        t.ticket_number,
        u.name AS user_name,                 -- ticket creator
        tech.name AS technician_name,        -- assigned technician
        tech.email AS technician_email,
        t.title,
        t.category,
        t.priority,
        t.status,
        t.assigned_to,
        t.created_at,
        t.escalated,
        t.resolution_due
    FROM tickets t
    JOIN users u ON t.user_id = u.id
    LEFT JOIN users tech ON t.assigned_to = tech.id
    ORDER BY t.created_at DESC
    """)

    tickets = cur.fetchall()
    cur.close()

    return tickets


def get_ticket_by_id(ticket_id):
    
    cur = mysql.connection.cursor(cursorclass=DictCursor)

    cur.execute("""
        SELECT 
            t.*,
            u.name AS technician_name,
            u.email AS technician_email
        FROM tickets t
        LEFT JOIN users u ON t.assigned_to = u.id
        WHERE t.id=%s
    """, (ticket_id,))

    ticket = cur.fetchone()
    cur.close()

    return ticket



# ---------------- UPDATE STATUS ----------------
def update_ticket_status(ticket_id, status, technician):

    cur = mysql.connection.cursor()

    cur.execute("""
        UPDATE tickets
        SET status=%s,
            assigned_to=%s,
            updated_at=NOW()
        WHERE id=%s
    """, (status, technician, ticket_id))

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

    cur.execute("""
        INSERT INTO comments(ticket_id,user,message,type)
        VALUES(%s,%s,%s,%s)
    """, (ticket_id, user, message, type))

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

    team = category_map.get(category.lower().strip(), "Software")

    query = """
    SELECT * FROM users
    WHERE role='technician' AND team=%s AND status='active'
    """
    cursor.execute(query, (team,))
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
    cur.execute("SELECT team FROM users WHERE id=%s", (technician_id,))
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

    format_strings = ",".join(["%s"] * len(categories))

    query = f"""
        SELECT 
            t.id,
            t.ticket_number,
            u.name AS user_name,
            t.title,
            t.category,
            t.priority,
            t.status,
            t.attachments,
            t.created_at,
            t.resolution_due
        FROM tickets t
        JOIN users u ON t.user_id = u.id
        WHERE t.category IN ({format_strings})
        ORDER BY t.created_at DESC
    """

    cur.execute(query, tuple(categories))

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

    cursor.execute(query, (technician_id,))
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
    cur.execute(query, (ticket_id,))

    mysql.connection.commit()
    cur.close()
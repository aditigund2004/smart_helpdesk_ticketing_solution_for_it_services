from app import mysql
from MySQLdb.cursors import DictCursor
from flask import has_request_context, session

def get_sla_rules():

    cur = mysql.connection.cursor(cursorclass=DictCursor)

    if has_request_context() and session.get("company_id"):
        cur.execute("SELECT * FROM sla_rules WHERE company_id=%s ORDER BY priority", (session.get("company_id"),))
    else:
        cur.execute("SELECT * FROM sla_rules")

    rules = cur.fetchall()

    cur.close()

    return rules

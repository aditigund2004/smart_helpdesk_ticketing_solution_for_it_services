from app import mysql
from datetime import datetime

def check_escalations():

    cur = mysql.connection.cursor()

    cur.execute("""
    UPDATE tickets
    SET escalated=TRUE
    WHERE resolution_due < NOW()
    AND status != 'Resolved'
    """)

    mysql.connection.commit()
    cur.close()
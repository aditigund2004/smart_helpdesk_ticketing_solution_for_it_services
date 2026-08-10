from app import mysql
from MySQLdb.cursors import DictCursor

def get_sla_rules():

    cur = mysql.connection.cursor(cursorclass=DictCursor)

    cur.execute("SELECT * FROM sla_rules")

    rules = cur.fetchall()

    cur.close()

    return rules
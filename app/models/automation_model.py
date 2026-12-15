import mysql.connector
from flask import has_request_context, session
from app.config import Config


def get_db():
    return mysql.connector.connect(host=Config.MYSQL_HOST, port=Config.MYSQL_PORT,
                                   user=Config.MYSQL_USER, password=Config.MYSQL_PASSWORD,
                                   database=Config.MYSQL_DB)


def get_rules():
    db = get_db(); cursor = db.cursor(dictionary=True)
    if has_request_context() and session.get("company_id"):
        cursor.execute("SELECT * FROM automation_rules WHERE company_id=%s ORDER BY id DESC LIMIT 1",
                       (session.get("company_id"),))
    elif not has_request_context():
        cursor.execute("SELECT * FROM automation_rules ORDER BY id DESC LIMIT 1")
    else:
        cursor.execute("SELECT * FROM automation_rules WHERE company_id=%s ORDER BY id DESC LIMIT 1",
                       (session.get("company_id"),))
    rule = cursor.fetchone(); cursor.close(); db.close()
    return rule


def save_rules(data):
    db = get_db(); cursor = db.cursor()
    company_id = session.get("company_id") if has_request_context() else None
    if company_id:
        cursor.execute("DELETE FROM automation_rules WHERE company_id=%s", (company_id,))
        cursor.execute("""INSERT INTO automation_rules
            (assignment,auto_close,notify_technician,notify_user,company_id)
            VALUES (%s,%s,%s,%s,%s)""", (data["assignment"], data["auto_close"],
            data["notify_technician"], data["notify_user"], company_id))
    else:
        cursor.execute("DELETE FROM automation_rules")
        cursor.execute("""INSERT INTO automation_rules
            (assignment,auto_close,notify_technician,notify_user)
            VALUES (%s,%s,%s,%s)""", (data["assignment"], data["auto_close"],
            data["notify_technician"], data["notify_user"]))
    db.commit(); cursor.close(); db.close()

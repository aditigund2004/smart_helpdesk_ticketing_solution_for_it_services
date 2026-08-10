import mysql.connector

def get_db():
    return mysql.connector.connect(
        host="localhost",
        user="root",
        password="root",
        database="smart_helpdesk"
    )


def get_rules():
    db = get_db()
    cursor = db.cursor(dictionary=True)

    cursor.execute("SELECT * FROM automation_rules LIMIT 1")
    rule = cursor.fetchone()

    cursor.close()
    db.close()

    return rule


def save_rules(data):
    db = get_db()
    cursor = db.cursor()

    cursor.execute("DELETE FROM automation_rules")

    cursor.execute("""
        INSERT INTO automation_rules
        (assignment, auto_close, notify_technician, notify_user)
        VALUES (%s, %s, %s, %s)
    """, (
        data["assignment"],
        data["auto_close"],
        data["notify_technician"],
        data["notify_user"]
    ))

    db.commit()
    cursor.close()
    db.close()
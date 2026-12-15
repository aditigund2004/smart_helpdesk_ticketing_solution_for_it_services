import mysql.connector
from flask import has_request_context, session
from app.config import Config


def get_connection():
    return mysql.connector.connect(
        host=Config.MYSQL_HOST,
        port=Config.MYSQL_PORT,
        user=Config.MYSQL_USER,
        password=Config.MYSQL_PASSWORD,
        database=Config.MYSQL_DB,
    )

def create_user(name, email, password, role, team=None, company_id=None):
    connection = get_connection()
    cursor = connection.cursor()
    if company_id is None and role != "super_admin" and has_request_context():
        company_id = session.get("company_id")
    if company_id is None and role != "super_admin":
        cursor.execute("SELECT id FROM companies ORDER BY id LIMIT 1")
        row = cursor.fetchone()
        company_id = row[0] if row else None
    if role != "super_admin":
        try:
            from app.models.saas_model import ensure_within_plan
            ensure_within_plan(company_id, "seats")
        except Exception:
            cursor.close(); connection.close()
            raise
    query = "INSERT INTO users (name, email, password, role, team, company_id) VALUES (%s, %s, %s, %s, %s, %s)"
    cursor.execute(query, (name, email, password, role, team, company_id))
    connection.commit()
    cursor.close()
    connection.close()


def update_user(user_id, name, email):
    connection = get_connection()
    cursor = connection.cursor()

    query = "UPDATE users SET name=%s, email=%s WHERE id=%s"
    args = [name, email, user_id]
    if has_request_context() and session.get("role") != "super_admin":
        query += " AND company_id=%s"
        args.append(session.get("company_id"))
    cursor.execute(query, tuple(args))

    connection.commit()
    cursor.close()
    connection.close()
    
# DELETE USER
def delete_user(user_id):

    connection = get_connection()
    cursor = connection.cursor()

    query = "DELETE FROM users WHERE id=%s"
    args = [user_id]
    if has_request_context() and session.get("role") != "super_admin":
        query += " AND company_id=%s"
        args.append(session.get("company_id"))
    cursor.execute(query, tuple(args))

    connection.commit()

    cursor.close()
    connection.close()
    
    
def get_user_by_email(email):
    connection = get_connection()
    cursor = connection.cursor(dictionary=True)

    # Email is globally unique and is the login/recovery identifier.
    query = "SELECT * FROM users WHERE email = %s"
    cursor.execute(query, (email,))
    user = cursor.fetchone()

    cursor.close()
    connection.close()

    return user




def get_user_by_id(user_id):
    connection = get_connection()
    cursor = connection.cursor(dictionary=True)

    query = "SELECT * FROM users WHERE id = %s"
    args = [user_id]
    if has_request_context() and session.get("role") != "super_admin":
        query += " AND company_id = %s"
        args.append(session.get("company_id"))
    cursor.execute(query, tuple(args))
    user = cursor.fetchone()

    cursor.close()
    connection.close()

    return user



def get_user_by_role(role):
    connection = get_connection()
    cursor = connection.cursor(dictionary=True)

    query = "SELECT * FROM users WHERE role = %s"
    args = [role]
    if has_request_context() and session.get("role") != "super_admin":
        query += " AND company_id=%s"
        args.append(session.get("company_id"))
    query += " LIMIT 1"
    cursor.execute(query, tuple(args))
    user = cursor.fetchone()

    cursor.close()
    connection.close()

    return user

def update_password(email, password):
    connection = get_connection()
    cursor = connection.cursor()

    query = "UPDATE users SET password = %s WHERE email = %s"
    cursor.execute(query, (password, email))

    connection.commit()

    cursor.close()
    connection.close()
    
    
def get_all_users():
    connection = get_connection()
    cursor = connection.cursor(dictionary=True)

    query = "SELECT * FROM users"
    args = ()
    if has_request_context() and session.get("role") != "super_admin":
        query += " WHERE company_id=%s"
        args = (session.get("company_id"),)
    cursor.execute(query, args)
    users = cursor.fetchall()

    cursor.close()
    connection.close()

    return users

import mysql.connector


def get_connection():
    return mysql.connector.connect(
        host="localhost",
        user="root",
        password="root",
        database="smart_helpdesk"
    )

def create_user(name, email, password, role, team=None):
    connection = get_connection()
    cursor = connection.cursor()

    query = """
    INSERT INTO users (name, email, password, role, team)
    VALUES (%s, %s, %s, %s, %s)
    """

    cursor.execute(query, (name, email, password, role, team))
    connection.commit()
    cursor.close()
    connection.close()


def update_user(user_id, name, email):
    connection = get_connection()
    cursor = connection.cursor()

    query = "UPDATE users SET name=%s, email=%s WHERE id=%s"
    cursor.execute(query, (name, email, user_id))

    connection.commit()
    cursor.close()
    connection.close()
    
# DELETE USER
def delete_user(user_id):

    connection = get_connection()
    cursor = connection.cursor()

    query = "DELETE FROM users WHERE id=%s"

    cursor.execute(query, (user_id,))

    connection.commit()

    cursor.close()
    connection.close()
    
    
def get_user_by_email(email):
    connection = get_connection()
    cursor = connection.cursor(dictionary=True)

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
    cursor.execute(query, (user_id,))
    user = cursor.fetchone()

    cursor.close()
    connection.close()

    return user



def get_user_by_role(role):
    connection = get_connection()
    cursor = connection.cursor(dictionary=True)

    query = "SELECT * FROM users WHERE role = %s LIMIT 1"
    cursor.execute(query, (role,))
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

    cursor.execute("SELECT * FROM users")
    users = cursor.fetchall()

    cursor.close()
    connection.close()

    return users

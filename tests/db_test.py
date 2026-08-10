import sys
import os

sys.path.append(os.path.abspath(os.path.join(os.path.dirname(__file__), "..")))

from app import create_app, mysql

app = create_app()

with app.app_context():
    cur = mysql.connection.cursor()
    cur.execute("SELECT DATABASE();")
    print("Connected to DB:", cur.fetchone())

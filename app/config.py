import os

class Config:
    SECRET_KEY = "helpdesk-secret-key"
    DATABASE = "instance/helpdesk.db"
    
class Config:
    SECRET_KEY = "smart-helpdesk-secret-key"

    MYSQL_HOST = "localhost"
    MYSQL_USER = "root"
    MYSQL_PASSWORD = "root"
    MYSQL_DB = "smart_helpdesk"
    
    
     # AI
    GROQ_API_KEY = os.getenv("GROQ_API_KEY")

    # Upload
    MAX_CONTENT_LENGTH = 10 * 1024 * 1024
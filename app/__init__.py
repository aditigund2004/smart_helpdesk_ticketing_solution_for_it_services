from flask import Flask, redirect
from flask_mysqldb import MySQL
from app.config import Config
from flask_mail import Mail
from dotenv import load_dotenv
load_dotenv()
mysql = MySQL() 
mail = Mail()


def create_app():
    app = Flask(__name__)
    app.config.from_object(Config)    
    
    app.config['MAIL_SERVER'] = 'smtp.gmail.com'
    app.config['MAIL_PORT'] = 587
    app.config['MAIL_USE_TLS'] = True
    app.config['MAIL_USERNAME'] = 'aditigund19@gmail.com'
    app.config['MAIL_PASSWORD'] = 'ujlenmzlvahcmqht'
    app.config["MAX_CONTENT_LENGTH"] = 10 * 1024 * 1024
    
    mysql.init_app(app)
    
    mail.init_app(app)

    # ROOT ROUTE MUST BE INSIDE create_app
    @app.route("/")
    def root():
        return redirect("/auth/login")

    # Import blueprints
    from app.routes.auth_routes import auth_bp
    from app.routes.user_routes import user_bp
    from app.routes.ticket_routes import ticket_bp
    from app.routes.technician_routes import technician_bp
    from app.routes.admin_routes import admin_bp
    from app.routes.kb_routes import kb  
    from app.routes.chatbot_routes import chatbot_bp
    from app.services.knowledge_loader import load_knowledge
    
    load_knowledge()
    

    # Register blueprints
    app.register_blueprint(auth_bp)
    app.register_blueprint(user_bp, url_prefix="/user")
    app.register_blueprint(ticket_bp, url_prefix="/ticket")
    app.register_blueprint(technician_bp)
    app.register_blueprint(admin_bp)
    app.register_blueprint(kb)
    app.register_blueprint(chatbot_bp)
    return app
from flask import Flask
from flask_sqlalchemy import SQLAlchemy
from config import Config
import os

db = SQLAlchemy()


def create_app():
    app = Flask(__name__)
    app.config.from_object(Config)
    
    os.makedirs(app.config['UPLOAD_FOLDER'], exist_ok=True)
    
    db.init_app(app)
    
    with app.app_context():
        from app.models import Rag, Document, Chunk, Settings
        
        db.session.execute(db.text('CREATE EXTENSION IF NOT EXISTS vector'))
        db.session.commit()
        
        db.create_all()
        
        if not Settings.query.first():
            settings = Settings(openai_api_key=app.config.get('OPENAI_API_KEY', ''))
            db.session.add(settings)
            db.session.commit()
    
    from app.routes import main_bp, api_bp
    app.register_blueprint(main_bp)
    app.register_blueprint(api_bp, url_prefix='/api')
    
    return app

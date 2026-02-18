import os
from dotenv import load_dotenv

# Load environment variables from both .env and config.env
load_dotenv()  # Load .env first

# Try to load config.env as well
try:
    basedir = os.path.abspath(os.path.dirname(os.path.dirname(__file__)))
    config_env_path = os.path.join(basedir, 'config.env')
    if os.path.exists(config_env_path):
        load_dotenv(config_env_path, override=False)  # Don't override .env values
        print(f"✅ Loaded config.env from {config_env_path}")
except Exception as e:
    print(f"⚠️ Could not load config.env: {e}")

class Config:
    SECRET_KEY = os.environ.get('SECRET_KEY') or 'dev-secret-key-change-in-production'
    SQLALCHEMY_DATABASE_URI = os.environ.get('DATABASE_URL') or 'sqlite:///tradmed_icd11.db'
    SQLALCHEMY_TRACK_MODIFICATIONS = False
    
    # Gemini API Configuration
    GEMINI_API_KEY = os.environ.get('GEMINI_API_KEY')
    
    # Email Configuration (for notifications)
    MAIL_SERVER = os.environ.get('MAIL_SERVER')
    MAIL_PORT = int(os.environ.get('MAIL_PORT') or 587)
    MAIL_USE_TLS = os.environ.get('MAIL_USE_TLS', 'true').lower() in ['true', 'on', '1']
    MAIL_USERNAME = os.environ.get('MAIL_USERNAME')
    MAIL_PASSWORD = os.environ.get('MAIL_PASSWORD')
    
    # File Upload Configuration
    MAX_CONTENT_LENGTH = 16 * 1024 * 1024  # 16MB max file size
    UPLOAD_FOLDER = 'uploads'
    
    # Pagination
    POSTS_PER_PAGE = 20
    
    # SocketIO Configuration
    SOCKETIO_ASYNC_MODE = 'eventlet'

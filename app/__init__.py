import os
from flask import Flask
from flask_login import LoginManager
from flask_socketio import SocketIO
from dotenv import load_dotenv
from app.database import db

# Load environment variables from .env and config.env (if present)
load_dotenv()  # .env in project root
try:
    BASEDIR = os.path.abspath(os.path.join(os.path.dirname(__file__), '..'))
    CONFIG_ENV = os.path.join(BASEDIR, 'config.env')
    if os.path.exists(CONFIG_ENV):
        load_dotenv(CONFIG_ENV)
except Exception:
    # Fallback silently if config.env isn't accessible
    pass

# Initialize extensions
login_manager = LoginManager()
socketio = SocketIO()

def create_app():
    app = Flask(__name__, template_folder='../templates', static_folder='../static')
    
    # Configuration
    app.config['SECRET_KEY'] = os.environ.get('SECRET_KEY', 'dev-secret-key-change-in-production')
    app.config['SQLALCHEMY_DATABASE_URI'] = os.environ.get('DATABASE_URL', 'sqlite:///tradmed_icd11.db')
    app.config['SQLALCHEMY_TRACK_MODIFICATIONS'] = False
    
    # Initialize extensions with app
    db.init_app(app)
    login_manager.init_app(app)
    socketio.init_app(app, cors_allowed_origins="*")
    
    # Configure login manager
    login_manager.login_view = 'auth.login'
    login_manager.login_message = 'Please log in to access this page.'
    login_manager.login_message_category = 'info'
    
    @login_manager.user_loader
    def load_user(user_id):
        from app.models import User
        return User.query.get(int(user_id))
    
    # Ensure API requests receive JSON 401 instead of HTML redirects
    @login_manager.unauthorized_handler
    def unauthorized_handler():
        from flask import request, jsonify, redirect, url_for
        # If it's an API request or client expects JSON, return JSON 401
        accept_header = request.headers.get('Accept', '')
        xrw_header = request.headers.get('X-Requested-With', '')
        is_api_path = request.path.startswith('/api')
        wants_json = 'application/json' in accept_header
        is_ajax = xrw_header == 'XMLHttpRequest'
        if is_api_path or wants_json or is_ajax:
            return jsonify({
                'success': False,
                'message': 'Authentication required. Please log in to continue.',
                'login_url': url_for('auth.login')
            }), 401
        # Fallback to standard redirect for regular page requests
        return redirect(url_for('auth.login', next=request.url))
    
    # Import and register blueprints
    from app.routes.auth import auth_bp
    from app.routes.dashboard import dashboard_bp
    from app.routes.admin import admin_bp
    from app.routes.mapping import mapping_bp
    from app.routes.api import api_bp
    from app.routes.error_routes import error_bp
    from app.routes.fhir import fhir_bp
    from app.routes.ontology import ontology_bp
    from app.routes.audit import audit_bp
    
    app.register_blueprint(auth_bp, url_prefix='/auth')
    app.register_blueprint(dashboard_bp, url_prefix='/dashboard')
    app.register_blueprint(admin_bp, url_prefix='/admin')
    app.register_blueprint(mapping_bp, url_prefix='/mapping')
    app.register_blueprint(api_bp, url_prefix='/api')
    # Register error/system routes (includes /api/errors/* and /api/auth/session-status)
    app.register_blueprint(error_bp)
    app.register_blueprint(fhir_bp, url_prefix='/fhir')
    app.register_blueprint(ontology_bp, url_prefix='/ontology')
    app.register_blueprint(audit_bp, url_prefix='/audit')
    
    # Add root route
    @app.route('/')
    def index():
        from flask_login import current_user
        from flask import redirect, url_for
        if current_user.is_authenticated:
            return redirect(url_for('dashboard.index'))
        return redirect(url_for('auth.login'))
    
    # Error handlers
    @app.errorhandler(404)
    def not_found_error(error):
        from flask import render_template
        return render_template('errors/404.html'), 404
    
    @app.errorhandler(500)
    def internal_error(error):
        from flask import render_template
        db.session.rollback()
        return render_template('errors/500.html'), 500
    
    # Create database tables and admin user
    with app.app_context():
        db.create_all()
        
        # Create default admin user if it doesn't exist
        from app.models import User
        admin_user = User.query.filter_by(username='admin').first()
        if not admin_user:
            admin_user = User(
                username='admin',
                email='admin@tradmed.com',
                first_name='System',
                last_name='Administrator',
                role='admin'
            )
            admin_user.set_password('admin123')
            db.session.add(admin_user)
            db.session.commit()
        
        # Initialize embeddings system
        _initialize_embeddings_system()
        
        # Initialize ontology system
        _initialize_ontology_system()
        
        # Initialize audit trail system
        _initialize_audit_system()
    
    return app

def _initialize_embeddings_system():
    """Initialize the embeddings system with sample data"""
    import logging
    logger = logging.getLogger(__name__)
    
    try:
        logger.info("🚀 Initializing embeddings system...")
        
        # Initialize embeddings
        from app.utils.embeddings import initialize_embeddings
        embeddings_engine = initialize_embeddings()
        
        if embeddings_engine:
            # Load sample data for embeddings if database is empty
            _initialize_sample_data(logger)
            logger.info("✅ Embeddings system initialized successfully")
        else:
            logger.warning("⚠️ Embeddings system failed to initialize")
            
    except Exception as e:
        logger.error(f"❌ Failed to initialize embeddings system: {e}")
        # Don't fail app startup for this

def _initialize_sample_data(logger):
    """Initialize sample data for embeddings if database is empty"""
    try:
        from app.models import TradmedTerm, ICD11Term
        from app.utils.embeddings import get_embeddings_engine
        
        # Check if we need to create sample data
        tradmed_count = TradmedTerm.query.count()
        icd_count = ICD11Term.query.count()
        
        if tradmed_count == 0 or icd_count == 0:
            logger.info("📝 Creating sample medical terms for embeddings...")
            
            # Create sample TRADMED terms
            sample_tradmed = [
                {'term_name': 'Jwara', 'description': 'Fever, elevated body temperature', 'term_type': 'symptom', 'system': 'Ayurveda', 'symptoms': 'high temperature, sweating, headache'},
                {'term_name': 'Kasa', 'description': 'Cough, respiratory irritation', 'term_type': 'symptom', 'system': 'Ayurveda', 'symptoms': 'dry cough, throat irritation'},
                {'term_name': 'Shwasa', 'description': 'Breathing difficulty, dyspnea', 'term_type': 'symptom', 'system': 'Ayurveda', 'symptoms': 'shortness of breath, wheezing'},
                {'term_name': 'Atisara', 'description': 'Diarrhea, loose stools', 'term_type': 'symptom', 'system': 'Ayurveda', 'symptoms': 'watery stool, abdominal pain'},
                {'term_name': 'Shotha', 'description': 'Swelling, inflammation', 'term_type': 'symptom', 'system': 'Ayurveda', 'symptoms': 'tissue swelling, pain'}
            ]
            
            # Create sample ICD-11 terms  
            sample_icd11 = [
                {'icd_code': 'MG22', 'term_name': 'Fever, unspecified', 'description': 'Elevation of body temperature above normal', 'category': 'General symptoms', 'symptoms': 'elevated temperature, malaise'},
                {'icd_code': 'MD12', 'term_name': 'Cough', 'description': 'Sudden expulsion of air from lungs', 'category': 'Respiratory symptoms', 'symptoms': 'coughing, throat clearing'},
                {'icd_code': 'MD10', 'term_name': 'Dyspnoea', 'description': 'Difficult or labored breathing', 'category': 'Respiratory symptoms', 'symptoms': 'breathing difficulty, air hunger'},
                {'icd_code': 'ME05', 'term_name': 'Diarrhoea, unspecified', 'description': 'Loose or watery bowel movements', 'category': 'Digestive symptoms', 'symptoms': 'loose stool, increased frequency'},
                {'icd_code': 'MF25', 'term_name': 'Localised swelling', 'description': 'Swelling confined to specific area', 'category': 'General symptoms', 'symptoms': 'localized inflammation, tissue expansion'}
            ]
            
            # Insert sample data
            for term_data in sample_tradmed:
                if not TradmedTerm.query.filter_by(term_name=term_data['term_name']).first():
                    term = TradmedTerm(**term_data)
                    db.session.add(term)
            
            for term_data in sample_icd11:
                if not ICD11Term.query.filter_by(icd_code=term_data['icd_code']).first():
                    term = ICD11Term(**term_data)
                    db.session.add(term)
            
            db.session.commit()
            logger.info("✅ Sample medical terms created")
            
            # Rebuild embeddings with new data
            embeddings_engine = get_embeddings_engine()
            if embeddings_engine:
                # Prepare data for embeddings
                all_terms = []
                
                for term in TradmedTerm.query.all():
                    all_terms.append({
                        'id': f"tradmed_{term.id}",
                        'term_name': term.term_name,
                        'description': term.description or '',
                        'system': 'tradmed',
                        'category': term.term_type or 'general',
                        'synonyms': term.symptoms or ''
                    })
                
                for term in ICD11Term.query.all():
                    all_terms.append({
                        'id': f"icd11_{term.id}",
                        'term_name': term.term_name,
                        'description': term.description or '',
                        'system': 'icd11',
                        'category': term.category or 'general',
                        'icd_code': term.icd_code,
                        'synonyms': term.symptoms or ''
                    })
                
                # Rebuild embeddings index
                embeddings_engine.build_index(all_terms, force_rebuild=True)
                logger.info("🔄 Embeddings index rebuilt with sample data")
        
        else:
            logger.info("📊 Existing medical terms found, embeddings ready")
            
    except Exception as e:
        logger.error(f"❌ Failed to initialize sample data: {e}")
        # Don't fail app startup for this

def _initialize_ontology_system():
    """Initialize the ontology and knowledge graph system"""
    import logging
    logger = logging.getLogger(__name__)
    
    try:
        logger.info("🧠 Initializing ontology system...")
        
        # Initialize ontology
        from app.utils.ontology import initialize_ontology
        ontology_manager = initialize_ontology()
        
        if ontology_manager:
            # Populate knowledge graph from database
            ontology_manager.populate_from_database()
            logger.info("✅ Ontology system initialized successfully")
        else:
            logger.warning("⚠️ Ontology system failed to initialize")
            
    except Exception as e:
        logger.error(f"❌ Failed to initialize ontology system: {e}")
        # Don't fail app startup for this

def _initialize_audit_system():
    """Initialize the audit trail system"""
    import logging
    logger = logging.getLogger(__name__)
    
    try:
        logger.info("📋 Initializing audit trail system...")
        
        # Initialize audit trail
        from app.utils.audit_trail import initialize_audit_trail
        audit_manager = initialize_audit_trail()
        
        if audit_manager:
            logger.info("✅ Audit trail system initialized successfully")
        else:
            logger.warning("⚠️ Audit trail system failed to initialize")
            
    except Exception as e:
        logger.error(f"❌ Failed to initialize audit trail system: {e}")
        # Don't fail app startup for this

from flask_login import UserMixin
from datetime import datetime
from werkzeug.security import generate_password_hash, check_password_hash
from app.database import db

class User(UserMixin, db.Model):
    __tablename__ = 'users'
    
    id = db.Column(db.Integer, primary_key=True)
    username = db.Column(db.String(80), unique=True, nullable=False)
    email = db.Column(db.String(120), unique=True, nullable=False)
    password_hash = db.Column(db.String(255), nullable=False)
    role = db.Column(db.String(20), nullable=False, default='patient')  # patient, doctor, researcher, admin
    first_name = db.Column(db.String(50), nullable=False)
    last_name = db.Column(db.String(50), nullable=False)
    specialization = db.Column(db.String(100), nullable=True)  # For doctors/researchers
    institution = db.Column(db.String(200), nullable=True)  # For doctors/researchers
    phone = db.Column(db.String(20), nullable=True)
    is_active = db.Column(db.Boolean, default=True)
    created_at = db.Column(db.DateTime, default=datetime.utcnow)
    last_login = db.Column(db.DateTime, nullable=True)
    
    # Relationships
    mappings = db.relationship('Mapping', foreign_keys='Mapping.user_id', backref='user', lazy=True)
    notifications = db.relationship('Notification', backref='user', lazy=True)
    chat_sessions = db.relationship('ChatSession', backref='user', lazy=True)
    
    def set_password(self, password):
        self.password_hash = generate_password_hash(password)
    
    def check_password(self, password):
        return check_password_hash(self.password_hash, password)
    
    def __repr__(self):
        return f'<User {self.username}>'

class TradmedTerm(db.Model):
    __tablename__ = 'tradmed_terms'
    
    id = db.Column(db.Integer, primary_key=True)
    term_id = db.Column(db.String(50), unique=True, nullable=False)
    term_name = db.Column(db.String(200), nullable=False)
    term_type = db.Column(db.String(50), nullable=False)  # disease, symptom, treatment, etc.
    system = db.Column(db.String(50), nullable=False)  # ayurveda, siddha, unani, yoga
    description = db.Column(db.Text, nullable=True)
    symptoms = db.Column(db.Text, nullable=True)
    treatments = db.Column(db.Text, nullable=True)
    precautions = db.Column(db.Text, nullable=True)
    created_at = db.Column(db.DateTime, default=datetime.utcnow)
    
    # Relationships
    mappings = db.relationship('Mapping', backref='tradmed_term', lazy=True)
    
    def __repr__(self):
        return f'<TradmedTerm {self.term_name}>'

class ICD11Term(db.Model):
    __tablename__ = 'icd11_terms'
    
    id = db.Column(db.Integer, primary_key=True)
    icd_code = db.Column(db.String(20), unique=True, nullable=False)
    term_name = db.Column(db.String(200), nullable=False)
    category = db.Column(db.String(100), nullable=False)
    description = db.Column(db.Text, nullable=True)
    symptoms = db.Column(db.Text, nullable=True)
    treatments = db.Column(db.Text, nullable=True)
    severity_levels = db.Column(db.Text, nullable=True)
    created_at = db.Column(db.DateTime, default=datetime.utcnow)
    
    # Relationships
    mappings = db.relationship('Mapping', backref='icd11_term', lazy=True)
    
    def __repr__(self):
        return f'<ICD11Term {self.icd_code}: {self.term_name}>'

class Mapping(db.Model):
    __tablename__ = 'mappings'
    
    id = db.Column(db.Integer, primary_key=True)
    user_id = db.Column(db.Integer, db.ForeignKey('users.id'), nullable=False)
    tradmed_term_id = db.Column(db.Integer, db.ForeignKey('tradmed_terms.id'), nullable=False)
    icd11_term_id = db.Column(db.Integer, db.ForeignKey('icd11_terms.id'), nullable=False)
    confidence_score = db.Column(db.Float, nullable=False, default=0.0)
    mapping_type = db.Column(db.String(20), nullable=False)  # direct, indirect, suggested
    reasoning = db.Column(db.Text, nullable=True)
    is_verified = db.Column(db.Boolean, default=False)
    verified_by = db.Column(db.Integer, db.ForeignKey('users.id'), nullable=True)
    created_at = db.Column(db.DateTime, default=datetime.utcnow)
    updated_at = db.Column(db.DateTime, default=datetime.utcnow, onupdate=datetime.utcnow)
    
    def __repr__(self):
        return f'<Mapping {self.tradmed_term.term_name} -> {self.icd11_term.icd_code}>'

class ChatSession(db.Model):
    __tablename__ = 'chat_sessions'
    
    id = db.Column(db.Integer, primary_key=True)
    user_id = db.Column(db.Integer, db.ForeignKey('users.id'), nullable=False)
    session_name = db.Column(db.String(100), nullable=True)
    created_at = db.Column(db.DateTime, default=datetime.utcnow)
    last_activity = db.Column(db.DateTime, default=datetime.utcnow)
    
    # Relationships
    messages = db.relationship('ChatMessage', backref='session', lazy=True, cascade='all, delete-orphan')
    
    def __repr__(self):
        return f'<ChatSession {self.id}>'

class ChatMessage(db.Model):
    __tablename__ = 'chat_messages'
    
    id = db.Column(db.Integer, primary_key=True)
    session_id = db.Column(db.Integer, db.ForeignKey('chat_sessions.id'), nullable=False)
    message_type = db.Column(db.String(20), nullable=False)  # user, assistant, system
    content = db.Column(db.Text, nullable=False)
    timestamp = db.Column(db.DateTime, default=datetime.utcnow)
    message_metadata = db.Column(db.JSON, nullable=True)  # For storing additional data like mappings
    
    def __repr__(self):
        return f'<ChatMessage {self.id}>'

class Notification(db.Model):
    __tablename__ = 'notifications'
    
    id = db.Column(db.Integer, primary_key=True)
    user_id = db.Column(db.Integer, db.ForeignKey('users.id'), nullable=False)
    title = db.Column(db.String(200), nullable=False)
    message = db.Column(db.Text, nullable=False)
    notification_type = db.Column(db.String(50), nullable=False)  # mapping_complete, system_update, etc.
    is_read = db.Column(db.Boolean, default=False)
    priority = db.Column(db.String(20), default='normal')  # low, normal, high, urgent
    created_at = db.Column(db.DateTime, default=datetime.utcnow)
    read_at = db.Column(db.DateTime, nullable=True)
    
    def __repr__(self):
        return f'<Notification {self.title}>'

class SystemLog(db.Model):
    __tablename__ = 'system_logs'
    
    id = db.Column(db.Integer, primary_key=True)
    user_id = db.Column(db.Integer, db.ForeignKey('users.id'), nullable=True)
    action = db.Column(db.String(100), nullable=False)
    details = db.Column(db.Text, nullable=True)
    ip_address = db.Column(db.String(45), nullable=True)
    user_agent = db.Column(db.String(500), nullable=True)
    timestamp = db.Column(db.DateTime, default=datetime.utcnow)
    
    def __repr__(self):
        return f'<SystemLog {self.action}>'

class MappingAuditLog(db.Model):
    """
    Complete audit trail for mapping decisions - HACKATHON REQUIREMENT #6
    Tracks AI reasoning chains, confidence factors, and decision transparency
    """
    __tablename__ = 'mapping_audit_logs'
    
    id = db.Column(db.Integer, primary_key=True)
    mapping_id = db.Column(db.Integer, db.ForeignKey('mappings.id'), nullable=False)
    action_type = db.Column(db.String(50), nullable=False)  # 'created', 'modified', 'verified', 'rejected'
    
    # AI Decision Chain - TRANSPARENCY & EXPLAINABILITY
    reasoning_chain = db.Column(db.JSON, nullable=True)  # Step-by-step AI reasoning
    confidence_factors = db.Column(db.JSON, nullable=True)  # Individual confidence factor scores
    ai_model_version = db.Column(db.String(50), nullable=True)  # AI model used (e.g., 'gemini-2.5-flash')
    ai_temperature = db.Column(db.Float, nullable=True)  # Temperature setting used
    ai_max_tokens = db.Column(db.Integer, nullable=True)  # Max tokens setting
    
    # Mapping Decision Details
    suggested_alternatives = db.Column(db.JSON, nullable=True)  # Other ICD-11 suggestions considered
    linguistic_similarity_score = db.Column(db.Float, nullable=True)  # Similarity score
    symptom_match_percentage = db.Column(db.Float, nullable=True)  # Symptom alignment
    treatment_correlation = db.Column(db.Float, nullable=True)  # Treatment correlation score
    cultural_context_relevance = db.Column(db.Float, nullable=True)  # Cultural context score
    
    # FHIR Generation Audit
    fhir_generated = db.Column(db.Boolean, default=False)
    fhir_generation_timestamp = db.Column(db.DateTime, nullable=True)
    fhir_validation_status = db.Column(db.String(20), nullable=True)  # 'valid', 'invalid', 'pending'
    
    # User & System Context
    user_id = db.Column(db.Integer, db.ForeignKey('users.id'), nullable=False)
    timestamp = db.Column(db.DateTime, default=datetime.utcnow)
    ip_address = db.Column(db.String(45), nullable=True)
    user_agent = db.Column(db.String(500), nullable=True)
    
    # Change Tracking (for modifications)
    previous_values = db.Column(db.JSON, nullable=True)  # Store previous mapping state
    new_values = db.Column(db.JSON, nullable=True)  # Store new mapping state
    modification_reason = db.Column(db.Text, nullable=True)  # Why was mapping modified?
    
    # Relationships
    mapping = db.relationship('Mapping', backref='audit_logs', lazy=True)
    user = db.relationship('User', foreign_keys=[user_id], backref='audit_logs', lazy=True)
    
    def __repr__(self):
        return f'<MappingAuditLog mapping_id={self.mapping_id} action={self.action_type}>'

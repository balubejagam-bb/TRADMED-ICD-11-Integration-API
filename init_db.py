#!/usr/bin/env python3
"""
Database initialization script for TRADMED-ICD-11 API
This script creates the database tables and populates them with sample data
"""

import os
import sys
from datetime import datetime

# Add the project root to the Python path
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

from app import create_app
from app.models import User, TradmedTerm, ICD11Term, Mapping, Notification, ChatSession, ChatMessage, SystemLog, MappingAuditLog
from app import db

def create_sample_data():
    """Create sample data for the database"""
    
    print("Creating sample data...")
    
    # Create sample users
    users_data = [
        {
            'username': 'admin',
            'email': 'admin@tradmed.com',
            'first_name': 'System',
            'last_name': 'Administrator',
            'role': 'admin',
            'password': 'admin123'
        },
        {
            'username': 'doctor1',
            'email': 'doctor@hospital.com',
            'first_name': 'Dr. Rajesh',
            'last_name': 'Kumar',
            'role': 'doctor',
            'specialization': 'Cardiology',
            'institution': 'AIIMS Delhi',
            'password': 'doctor123'
        },
        {
            'username': 'researcher1',
            'email': 'researcher@university.edu',
            'first_name': 'Dr. Priya',
            'last_name': 'Sharma',
            'role': 'researcher',
            'specialization': 'Traditional Medicine',
            'institution': 'Delhi University',
            'password': 'researcher123'
        },
        {
            'username': 'patient1',
            'email': 'patient@email.com',
            'first_name': 'Amit',
            'last_name': 'Singh',
            'role': 'patient',
            'password': 'patient123'
        }
    ]
    
    for user_data in users_data:
        user = User.query.filter_by(username=user_data['username']).first()
        if not user:
            user = User(**{k: v for k, v in user_data.items() if k != 'password'})
            user.set_password(user_data['password'])
            db.session.add(user)
    
    # Create sample TRADMED terms
    tradmed_terms_data = [
        {
            'term_id': 'AYU001',
            'term_name': 'Jwara',
            'term_type': 'disease',
            'system': 'ayurveda',
            'description': 'Fever or pyrexia in Ayurvedic medicine',
            'symptoms': 'High body temperature, headache, body ache, chills, sweating',
            'treatments': 'Herbal decoctions, cooling therapies, dietary modifications',
            'precautions': 'Avoid hot foods, maintain hydration'
        },
        {
            'term_id': 'AYU002',
            'term_name': 'Kasa',
            'term_type': 'disease',
            'system': 'ayurveda',
            'description': 'Cough in Ayurvedic medicine',
            'symptoms': 'Persistent cough, throat irritation, chest congestion',
            'treatments': 'Herbal syrups, steam inhalation, chest massage',
            'precautions': 'Avoid cold foods, protect from dust'
        },
        {
            'term_id': 'SID001',
            'term_name': 'Suyam',
            'term_type': 'disease',
            'system': 'siddha',
            'description': 'Diabetes mellitus in Siddha medicine',
            'symptoms': 'Increased thirst, frequent urination, fatigue, weight loss',
            'treatments': 'Herbal medicines, dietary control, exercise',
            'precautions': 'Monitor blood sugar, follow diet strictly'
        },
        {
            'term_id': 'UNA001',
            'term_name': 'Humma',
            'term_type': 'disease',
            'system': 'unani',
            'description': 'Fever in Unani medicine',
            'symptoms': 'Elevated body temperature, weakness, loss of appetite',
            'treatments': 'Cooling herbs, rest, light diet',
            'precautions': 'Avoid heavy foods, maintain rest'
        },
        {
            'term_id': 'YOG001',
            'term_name': 'Pranayama',
            'term_type': 'treatment',
            'system': 'yoga',
            'description': 'Breathing exercises for respiratory health',
            'symptoms': 'Breathing difficulties, stress, anxiety',
            'treatments': 'Controlled breathing techniques, meditation',
            'precautions': 'Practice under guidance, avoid overexertion'
        }
    ]
    
    for term_data in tradmed_terms_data:
        term = TradmedTerm.query.filter_by(term_id=term_data['term_id']).first()
        if not term:
            term = TradmedTerm(**term_data)
            db.session.add(term)
    
    # Create sample ICD-11 terms
    icd11_terms_data = [
        {
            'icd_code': 'MG30',
            'term_name': 'Fever, unspecified',
            'category': 'Symptoms, signs or abnormal clinical and laboratory findings',
            'description': 'Elevated body temperature without specific cause',
            'symptoms': 'High body temperature, chills, sweating, headache',
            'treatments': 'Antipyretics, rest, hydration, cooling measures',
            'severity_levels': 'Mild, Moderate, Severe'
        },
        {
            'icd_code': 'CA40',
            'term_name': 'Cough',
            'category': 'Symptoms, signs or abnormal clinical and laboratory findings',
            'description': 'Reflex action to clear airways',
            'symptoms': 'Persistent cough, throat irritation, chest discomfort',
            'treatments': 'Cough suppressants, expectorants, steam inhalation',
            'severity_levels': 'Acute, Chronic'
        },
        {
            'icd_code': '5A10',
            'term_name': 'Type 2 diabetes mellitus',
            'category': 'Endocrine, nutritional or metabolic diseases',
            'description': 'Diabetes mellitus due to insulin resistance',
            'symptoms': 'Increased thirst, frequent urination, fatigue, blurred vision',
            'treatments': 'Metformin, insulin, dietary control, exercise',
            'severity_levels': 'Controlled, Uncontrolled'
        },
        {
            'icd_code': 'MG30.0',
            'term_name': 'Hyperthermia',
            'category': 'Symptoms, signs or abnormal clinical and laboratory findings',
            'description': 'Abnormally high body temperature',
            'symptoms': 'High body temperature, confusion, rapid pulse',
            'treatments': 'Cooling measures, IV fluids, monitoring',
            'severity_levels': 'Mild, Moderate, Severe'
        },
        {
            'icd_code': 'QC00',
            'term_name': 'Breathing exercises',
            'category': 'Procedures',
            'description': 'Therapeutic breathing techniques',
            'symptoms': 'Respiratory difficulties, stress, anxiety',
            'treatments': 'Controlled breathing, relaxation techniques',
            'severity_levels': 'Basic, Intermediate, Advanced'
        }
    ]
    
    for term_data in icd11_terms_data:
        term = ICD11Term.query.filter_by(icd_code=term_data['icd_code']).first()
        if not term:
            term = ICD11Term(**term_data)
            db.session.add(term)
    
    db.session.commit()
    print("Sample data created successfully!")
    
    # Create sample mappings
    create_sample_mappings()
    
    # Create sample notifications
    create_sample_notifications()

def create_sample_mappings():
    """Create sample mappings between TRADMED and ICD-11 terms"""
    
    print("Creating sample mappings...")
    
    # Get users and terms
    doctor = User.query.filter_by(username='doctor1').first()
    researcher = User.query.filter_by(username='researcher1').first()
    
    jwara = TradmedTerm.query.filter_by(term_id='AYU001').first()
    kasa = TradmedTerm.query.filter_by(term_id='AYU002').first()
    suyam = TradmedTerm.query.filter_by(term_id='SID001').first()
    
    fever_icd = ICD11Term.query.filter_by(icd_code='MG30').first()
    cough_icd = ICD11Term.query.filter_by(icd_code='CA40').first()
    diabetes_icd = ICD11Term.query.filter_by(icd_code='5A10').first()
    
    mappings_data = [
        {
            'user_id': doctor.id,
            'tradmed_term_id': jwara.id,
            'icd11_term_id': fever_icd.id,
            'confidence_score': 0.85,
            'mapping_type': 'direct',
            'reasoning': 'Direct mapping between Ayurvedic Jwara and ICD-11 fever classification'
        },
        {
            'user_id': researcher.id,
            'tradmed_term_id': kasa.id,
            'icd11_term_id': cough_icd.id,
            'confidence_score': 0.90,
            'mapping_type': 'direct',
            'reasoning': 'Direct mapping between Ayurvedic Kasa and ICD-11 cough classification'
        },
        {
            'user_id': doctor.id,
            'tradmed_term_id': suyam.id,
            'icd11_term_id': diabetes_icd.id,
            'confidence_score': 0.80,
            'mapping_type': 'indirect',
            'reasoning': 'Indirect mapping between Siddha Suyam and ICD-11 Type 2 diabetes'
        }
    ]
    
    for mapping_data in mappings_data:
        mapping = Mapping(**mapping_data)
        db.session.add(mapping)
    
    db.session.commit()
    print("Sample mappings created successfully!")

def create_sample_notifications():
    """Create sample notifications"""
    
    print("Creating sample notifications...")
    
    users = User.query.all()
    
    notifications_data = [
        {
            'user_id': users[1].id,  # doctor1
            'title': 'Welcome to TRADMED-ICD-11 API',
            'message': 'Your account has been successfully created. Start exploring the mapping features!',
            'notification_type': 'welcome',
            'priority': 'normal'
        },
        {
            'user_id': users[2].id,  # researcher1
            'title': 'Mapping Verification Complete',
            'message': 'Your mapping between Jwara and MG30 has been verified by an administrator.',
            'notification_type': 'mapping_verified',
            'priority': 'high'
        },
        {
            'user_id': users[3].id,  # patient1
            'title': 'System Update',
            'message': 'New AI features have been added to the chatbot. Try asking about symptoms!',
            'notification_type': 'system_update',
            'priority': 'normal'
        }
    ]
    
    for notification_data in notifications_data:
        notification = Notification(**notification_data)
        db.session.add(notification)
    
    db.session.commit()
    print("Sample notifications created successfully!")

def main():
    """Main function to initialize the database"""
    
    print("Initializing TRADMED-ICD-11 API Database...")
    
    # Create Flask app
    app = create_app()
    
    with app.app_context():
        # Create all tables
        print("Creating database tables...")
        db.create_all()
        print("Database tables created successfully!")
        
        # Create sample data
        create_sample_data()
        
        print("\n" + "="*50)
        print("Database initialization completed successfully!")
        print("="*50)
        print("\nSample users created:")
        print("- Admin: admin / admin123")
        print("- Doctor: doctor1 / doctor123")
        print("- Researcher: researcher1 / researcher123")
        print("- Patient: patient1 / patient123")
        print("\nYou can now run the application with: python app.py")
        print("="*50)

if __name__ == '__main__':
    main()

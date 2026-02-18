from flask import Blueprint, request, jsonify
from flask_login import login_required, current_user
from app.database import db
from app.models import ChatSession, ChatMessage, Mapping, TradmedTerm, ICD11Term, Notification
from app.utils.gemini_api import GeminiAPI
from datetime import datetime, timedelta
from sqlalchemy import or_
import json
import sys
import os

# Add TRAIN directory to Python path
sys.path.insert(0, os.path.join(os.path.dirname(__file__), '..', '..', 'TRAIN'))

# Import trained models
try:
    from prediction_api import get_api as get_trained_models_api
    TRAINED_MODELS_AVAILABLE = True
except ImportError as e:
    print(f"Warning: Trained models not available: {e}")
    TRAINED_MODELS_AVAILABLE = False

api_bp = Blueprint('api', __name__)

@api_bp.route('/chat/send', methods=['POST'])
@login_required
def send_chat_message():
    data = request.get_json()
    message_content = data.get('message', '')
    session_id = data.get('session_id')
    
    if not message_content:
        return jsonify({'success': False, 'message': 'Message cannot be empty'})
    
    # Get or create chat session
    if session_id:
        session = ChatSession.query.filter_by(
            id=session_id, 
            user_id=current_user.id
        ).first()
    else:
        session = ChatSession(
            user_id=current_user.id,
            session_name=f"Chat {datetime.now().strftime('%Y-%m-%d %H:%M')}"
        )
        db.session.add(session)
        db.session.commit()
    
    # Save user message
    user_message = ChatMessage(
        session_id=session.id,
        message_type='user',
        content=message_content
    )
    db.session.add(user_message)
    
    try:
        # Get AI response using Gemini API
        gemini_api = GeminiAPI()
        ai_response = gemini_api.chat_with_context(message_content, current_user)
        
        # Save AI response
        ai_message = ChatMessage(
            session_id=session.id,
            message_type='assistant',
            content=ai_response['response'],
            message_metadata=ai_response.get('metadata', {})
        )
        db.session.add(ai_message)
        
        # Update session last activity
        session.last_activity = datetime.utcnow()
        
        db.session.commit()
        
        return jsonify({
            'success': True,
            'response': ai_response['response'],
            'session_id': session.id,
            'metadata': ai_response.get('metadata', {})
        })
    except Exception as e:
        db.session.rollback()
        # Log the actual error for debugging
        import logging
        logging.error(f"Chat API error: {str(e)}")
        
        # Return more helpful error message
        error_message = "I'm currently having trouble processing your request. This could be due to:"
        error_message += "\n• High server load - please try again in a moment"
        error_message += "\n• Network connectivity issues"
        error_message += "\n• Content that triggered safety filters"
        error_message += "\n\nIf the problem persists, please try rephrasing your question or contact support."
        
        return jsonify({
            'success': False, 
            'message': error_message,
            'error_type': 'processing_error'
        })

@api_bp.route('/chat/sessions')
@login_required
def get_chat_sessions():
    sessions = ChatSession.query.filter_by(user_id=current_user.id)\
        .order_by(ChatSession.last_activity.desc()).all()
    
    data = []
    for session in sessions:
        data.append({
            'id': session.id,
            'name': session.session_name,
            'created_at': session.created_at.isoformat(),
            'last_activity': session.last_activity.isoformat(),
            'message_count': len(session.messages)
        })
    
    return jsonify(data)

@api_bp.route('/chat/sessions/<int:session_id>/messages')
@login_required
def get_chat_messages(session_id):
    session = ChatSession.query.filter_by(
        id=session_id, 
        user_id=current_user.id
    ).first_or_404()
    
    messages = session.messages.order_by(ChatMessage.timestamp.asc()).all()
    
    data = []
    for message in messages:
        data.append({
            'id': message.id,
            'type': message.message_type,
            'content': message.content,
            'timestamp': message.timestamp.isoformat(),
            'metadata': message.message_metadata or {}
        })
    
    return jsonify(data)

@api_bp.route('/mapping/suggest', methods=['POST'])
@login_required
def suggest_mapping():
    data = request.get_json()
    tradmed_term_id = data.get('tradmed_term_id')
    
    tradmed_term = TradmedTerm.query.get(tradmed_term_id)
    if not tradmed_term:
        return jsonify({'success': False, 'message': 'Tradmed term not found'})
    
    try:
        gemini_api = GeminiAPI()
        suggestions = gemini_api.suggest_icd11_mapping(tradmed_term)
        
        return jsonify({'success': True, 'suggestions': suggestions})
    except Exception as e:
        return jsonify({'success': False, 'message': 'Failed to get suggestions'})

@api_bp.route('/notifications/unread-count')
@login_required
def get_unread_notifications_count():
    count = Notification.query.filter_by(
        user_id=current_user.id, 
        is_read=False
    ).count()
    
    return jsonify({'count': count})

@api_bp.route('/notifications/recent')
@login_required
def get_recent_notifications():
    notifications = Notification.query.filter_by(user_id=current_user.id)\
        .order_by(Notification.created_at.desc())\
        .limit(10).all()
    
    data = []
    for notification in notifications:
        data.append({
            'id': notification.id,
            'title': notification.title,
            'message': notification.message,
            'type': notification.notification_type,
            'priority': notification.priority,
            'is_read': notification.is_read,
            'created_at': notification.created_at.isoformat()
        })
    
    return jsonify(data)

@api_bp.route('/analytics/mapping-stats')
@login_required
def get_mapping_stats():
    # Get mapping statistics for charts
    total_mappings = Mapping.query.filter_by(user_id=current_user.id).count()
    
    # Mappings by type
    mappings_by_type = db.session.query(
        Mapping.mapping_type,
        db.func.count(Mapping.id).label('count')
    ).filter_by(user_id=current_user.id)\
    .group_by(Mapping.mapping_type).all()
    
    # Daily mapping counts for the last 30 days
    daily_counts_raw = db.session.query(
        db.func.date(Mapping.created_at).label('date'),
        db.func.count(Mapping.id).label('count')
    ).filter_by(user_id=current_user.id)\
    .filter(Mapping.created_at >= datetime.utcnow() - timedelta(days=30))\
    .group_by(db.func.date(Mapping.created_at))\
    .order_by(db.func.date(Mapping.created_at)).all()
    
    # Convert to dict, handling date as string or date object
    daily_counts = [
        {'date': str(row.date) if row.date else None, 'count': row.count}
        for row in daily_counts_raw
    ]
    
    return jsonify({
        'total_mappings': total_mappings,
        'mappings_by_type': [{'type': item[0], 'count': item[1]} for item in mappings_by_type],
        'daily_counts': daily_counts
    })

@api_bp.route('/search/tradmed')
@login_required
def search_tradmed():
    query = request.args.get('q', '')
    limit = request.args.get('limit', 10, type=int)
    
    terms = TradmedTerm.query.filter(
        TradmedTerm.term_name.contains(query)
    ).limit(limit).all()
    
    data = []
    for term in terms:
        data.append({
            'id': term.id,
            'name': term.term_name,
            'type': term.term_type,
            'system': term.system,
            'description': term.description
        })
    
    return jsonify(data)

@api_bp.route('/search/icd11')
@login_required
def search_icd11():
    query = request.args.get('q', '')
    limit = request.args.get('limit', 10, type=int)
    
    terms = ICD11Term.query.filter(
        or_(
            ICD11Term.term_name.contains(query),
            ICD11Term.icd_code.contains(query)
        )
    ).limit(limit).all()
    
    data = []
    for term in terms:
        data.append({
            'id': term.id,
            'code': term.icd_code,
            'name': term.term_name,
            'category': term.category,
            'description': term.description
        })
    
    return jsonify(data)

# AI-Powered Reverse Lookup System
@api_bp.route('/reverse-lookup/icd-to-tradmed', methods=['POST'])
@login_required
def reverse_lookup_icd_to_tradmed():
    """AI-powered reverse lookup: ICD-11 to Traditional Medicine"""
    
    data = request.get_json()
    icd_code = data.get('icd_code', '').strip()
    icd_name = data.get('icd_name', '').strip()
    patient_context = data.get('patient_context', {})
    
    if not icd_code:
        return jsonify({
            'success': False, 
            'message': 'ICD-11 code is required'
        })
    
    try:
        # Initialize Gemini API
        gemini_api = GeminiAPI()
        
        # Create patient context object if provided
        patient_ctx = None
        if patient_context:
            from app.utils.ai_prompt_manager import PatientContext
            patient_ctx = PatientContext(
                age=patient_context.get('age'),
                gender=patient_context.get('gender'),
                location=patient_context.get('location'),
                lifestyle=patient_context.get('lifestyle'),
                medical_history=patient_context.get('medical_history', []),
                allergies=patient_context.get('allergies', []),
                current_medications=patient_context.get('current_medications', [])
            )
        
        # Perform reverse mapping with AI
        reverse_result = gemini_api.suggest_reverse_mapping(
            icd_code=icd_code,
            icd_description=icd_name,
            patient_context=patient_ctx
        )
        
        # Log the reverse lookup for analytics
        try:
            notification = Notification(
                user_id=current_user.id,
                notification_type='reverse_lookup',
                title='Reverse Lookup Completed',
                message=f'Generated traditional medicine recommendations for {icd_code}',
                priority='info'
            )
            db.session.add(notification)
            db.session.commit()
        except Exception as e:
            # Don't fail the main request if logging fails
            pass
        
        return jsonify({
            'success': True,
            'icd_code': icd_code,
            'icd_name': icd_name,
            'reverse_mapping': reverse_result,
            'timestamp': datetime.utcnow().isoformat()
        })
        
    except Exception as e:
        import logging
        logging.error(f"Reverse lookup error: {str(e)}")
        
        return jsonify({
            'success': False,
            'message': 'Failed to generate reverse lookup. Please try again.',
            'error_details': str(e) if current_user.role == 'admin' else None
        })

@api_bp.route('/reverse-lookup/batch', methods=['POST'])
@login_required
def batch_reverse_lookup():
    """Batch processing for multiple ICD codes"""
    
    data = request.get_json()
    icd_codes = data.get('icd_codes', [])
    patient_context = data.get('patient_context', {})
    
    if not icd_codes or len(icd_codes) == 0:
        return jsonify({
            'success': False,
            'message': 'At least one ICD code is required'
        })
    
    if len(icd_codes) > 10:  # Limit batch size
        return jsonify({
            'success': False,
            'message': 'Maximum 10 ICD codes allowed per batch'
        })
    
    try:
        gemini_api = GeminiAPI()
        
        # Create patient context object if provided
        patient_ctx = None
        if patient_context:
            from app.utils.ai_prompt_manager import PatientContext
            patient_ctx = PatientContext(
                age=patient_context.get('age'),
                gender=patient_context.get('gender'),
                location=patient_context.get('location'),
                lifestyle=patient_context.get('lifestyle'),
                medical_history=patient_context.get('medical_history', []),
                allergies=patient_context.get('allergies', []),
                current_medications=patient_context.get('current_medications', [])
            )
        
        # Process each ICD code
        results = []
        for icd_item in icd_codes:
            if isinstance(icd_item, str):
                icd_code = icd_item
                icd_name = ""
            else:
                icd_code = icd_item.get('code', '')
                icd_name = icd_item.get('name', '')
            
            try:
                reverse_result = gemini_api.suggest_reverse_mapping(
                    icd_code=icd_code,
                    icd_description=icd_name,
                    patient_context=patient_ctx
                )
                
                results.append({
                    'icd_code': icd_code,
                    'icd_name': icd_name,
                    'success': True,
                    'reverse_mapping': reverse_result
                })
                
            except Exception as e:
                results.append({
                    'icd_code': icd_code,
                    'icd_name': icd_name,
                    'success': False,
                    'error': str(e)
                })
        
        # Log batch processing
        try:
            notification = Notification(
                user_id=current_user.id,
                notification_type='batch_lookup',
                title='Batch Reverse Lookup Completed',
                message=f'Processed {len(icd_codes)} ICD codes for traditional medicine mapping',
                priority='info'
            )
            db.session.add(notification)
            db.session.commit()
        except:
            pass
        
        successful_results = [r for r in results if r['success']]
        
        return jsonify({
            'success': True,
            'total_processed': len(icd_codes),
            'successful_mappings': len(successful_results),
            'results': results,
            'timestamp': datetime.utcnow().isoformat()
        })
        
    except Exception as e:
        import logging
        logging.error(f"Batch reverse lookup error: {str(e)}")
        
        return jsonify({
            'success': False,
            'message': 'Batch processing failed. Please try again.',
            'error_details': str(e) if current_user.role == 'admin' else None
        })


# ============================================================================
# TRAINED MODELS API - Auto-Mapping and Reverse Lookup with ML/NLP Models
# ============================================================================

@api_bp.route('/ml/auto-map', methods=['POST'])
@login_required
def ml_auto_map():
    """
    ML-powered auto-mapping: TRADMED → ICD-11 using trained ensemble models
    Uses the trained models for predictions instead of Gemini API
    """
    if not TRAINED_MODELS_AVAILABLE:
        return jsonify({
            'success': False,
            'message': 'Trained models not available. Please ensure models are trained first.',
            'fallback': 'Use /api/mapping/auto-map for AI-based mapping'
        }), 503
    
    try:
        data = request.get_json()
        tradmed_term = data.get('tradmed_term', '').strip()
        symptoms = data.get('symptoms', '').strip()
        description = data.get('description', '').strip()
        top_k = data.get('top_k', 5)
        
        if not tradmed_term:
            return jsonify({
                'success': False,
                'message': 'TRADMED term is required'
            }), 400
        
        # Get trained models API
        models_api = get_trained_models_api()
        
        # Make prediction
        result = models_api.predict_icd(
            tradmed_term=tradmed_term,
            symptoms=symptoms,
            description=description,
            top_k=top_k
        )
        
        if result['status'] == 'error':
            return jsonify({
                'success': False,
                'message': f"Prediction failed: {result.get('message', 'Unknown error')}"
            }), 500
        
        # Log the ML prediction
        try:
            notification = Notification(
                user_id=current_user.id,
                notification_type='ml_prediction',
                title='ML Auto-Mapping Completed',
                message=f'Generated ICD-11 predictions for "{tradmed_term}" using trained models',
                priority='info'
            )
            db.session.add(notification)
            db.session.commit()
        except:
            pass
        
        return jsonify({
            'success': True,
            'tradmed_term': tradmed_term,
            'predictions': result.get('predictions', []),
            'model_type': 'ensemble_ml',
            'timestamp': datetime.utcnow().isoformat()
        })
        
    except Exception as e:
        import logging
        logging.error(f"ML auto-mapping error: {str(e)}")
        
        return jsonify({
            'success': False,
            'message': 'ML auto-mapping failed. Please try again.',
            'error_details': str(e) if current_user.role == 'admin' else None
        }), 500


@api_bp.route('/ml/reverse-lookup', methods=['POST'])
@login_required
def ml_reverse_lookup():
    """
    ML-powered reverse lookup: ICD-11 → TRADMED using trained models
    Uses semantic embeddings and reverse lookup model
    """
    if not TRAINED_MODELS_AVAILABLE:
        return jsonify({
            'success': False,
            'message': 'Trained models not available. Please ensure models are trained first.',
            'fallback': 'Use /api/reverse-lookup/icd-to-tradmed for AI-based lookup'
        }), 503
    
    try:
        data = request.get_json()
        icd_code = data.get('icd_code', '').strip()
        top_k = data.get('top_k', 5)
        system_filter = data.get('system_filter')  # Optional: 'Ayurveda', 'Siddha', 'Unani'
        
        if not icd_code:
            return jsonify({
                'success': False,
                'message': 'ICD-11 code is required'
            }), 400
        
        # Get trained models API
        models_api = get_trained_models_api()
        
        # Make reverse lookup prediction
        result = models_api.predict_tradmed(
            icd_code=icd_code,
            top_k=top_k,
            system_filter=system_filter
        )
        
        if result['status'] == 'error':
            return jsonify({
                'success': False,
                'message': f"Reverse lookup failed: {result.get('message', 'Unknown error')}"
            }), 500
        
        # Log the ML reverse lookup
        try:
            notification = Notification(
                user_id=current_user.id,
                notification_type='ml_reverse_lookup',
                title='ML Reverse Lookup Completed',
                message=f'Generated TRADMED matches for ICD-11 code "{icd_code}" using trained models',
                priority='info'
            )
            db.session.add(notification)
            db.session.commit()
        except:
            pass
        
        return jsonify({
            'success': True,
            'icd_code': icd_code,
            'results': result.get('results', []),
            'model_type': 'semantic_embeddings',
            'timestamp': datetime.utcnow().isoformat()
        })
        
    except Exception as e:
        import logging
        logging.error(f"ML reverse lookup error: {str(e)}")
        
        return jsonify({
            'success': False,
            'message': 'ML reverse lookup failed. Please try again.',
            'error_details': str(e) if current_user.role == 'admin' else None
        }), 500


@api_bp.route('/ml/audit-predict', methods=['POST'])
@login_required
def ml_audit_predict():
    """
    ML-powered audit prediction: Predict quality, confidence, and approval for a mapping
    Uses trained audit predictor model
    """
    if not TRAINED_MODELS_AVAILABLE:
        return jsonify({
            'success': False,
            'message': 'Trained models not available. Please ensure models are trained first.'
        }), 503
    
    try:
        data = request.get_json()
        
        # Extract mapping data
        mapping_data = {
            'Tradmed_Term': data.get('tradmed_term', ''),
            'Tradmed_System': data.get('tradmed_system', 'Ayurveda'),
            'ICD_Code': data.get('icd_code', ''),
            'ICD_Name': data.get('icd_name', ''),
            'Similarity_Score': data.get('similarity_score', 0.5),
            'Context': data.get('context', 'symptom-based'),
            'Evidence_Source': data.get('evidence_source', 'User mapping')
        }
        
        if not mapping_data['Tradmed_Term'] or not mapping_data['ICD_Code']:
            return jsonify({
                'success': False,
                'message': 'TRADMED term and ICD code are required'
            }), 400
        
        # Get trained models API
        models_api = get_trained_models_api()
        
        # Make audit prediction
        result = models_api.predict_audit(mapping_data)
        
        if result['status'] == 'error':
            return jsonify({
                'success': False,
                'message': f"Audit prediction failed: {result.get('message', 'Unknown error')}"
            }), 500
        
        return jsonify({
            'success': True,
            'mapping': {
                'tradmed_term': mapping_data['Tradmed_Term'],
                'icd_code': mapping_data['ICD_Code']
            },
            'audit_prediction': result.get('prediction', {}),
            'model_type': 'audit_predictor',
            'timestamp': datetime.utcnow().isoformat()
        })
        
    except Exception as e:
        import logging
        logging.error(f"ML audit prediction error: {str(e)}")
        
        return jsonify({
            'success': False,
            'message': 'ML audit prediction failed. Please try again.',
            'error_details': str(e) if current_user.role == 'admin' else None
        }), 500


@api_bp.route('/ml/model-info', methods=['GET'])
@login_required
def ml_model_info():
    """
    Get information about loaded ML models
    Returns model versions, classes, features, etc.
    """
    if not TRAINED_MODELS_AVAILABLE:
        return jsonify({
            'success': False,
            'message': 'Trained models not available',
            'available': False
        }), 503
    
    try:
        models_api = get_trained_models_api()
        info = models_api.get_model_info()
        
        if info['status'] == 'error':
            return jsonify({
                'success': False,
                'message': info.get('message', 'Failed to get model info')
            }), 500
        
        return jsonify({
            'success': True,
            'available': True,
            'models': info.get('models', {}),
            'timestamp': datetime.utcnow().isoformat()
        })
        
    except Exception as e:
        import logging
        logging.error(f"ML model info error: {str(e)}")
        
        return jsonify({
            'success': False,
            'message': 'Failed to retrieve model information',
            'error_details': str(e) if current_user.role == 'admin' else None
        }), 500


@api_bp.route('/ml/create-mapping', methods=['POST'])
@login_required
def ml_create_mapping():
    """
    Create a mapping using ML predictions and save to database
    Combines ML prediction with database storage
    """
    if not TRAINED_MODELS_AVAILABLE:
        return jsonify({
            'success': False,
            'message': 'Trained models not available'
        }), 503
    
    try:
        data = request.get_json()
        tradmed_term_name = data.get('tradmed_term', '').strip()
        symptoms = data.get('symptoms', '').strip()
        description = data.get('description', '').strip()
        
        if not tradmed_term_name:
            return jsonify({
                'success': False,
                'message': 'TRADMED term is required'
            }), 400
        
        # Find TRADMED term in database
        tradmed_term = TradmedTerm.query.filter(
            TradmedTerm.term_name.ilike(f'%{tradmed_term_name}%')
        ).first()
        
        if not tradmed_term:
            return jsonify({
                'success': False,
                'message': f'TRADMED term "{tradmed_term_name}" not found in database'
            }), 404
        
        # Get ML prediction
        models_api = get_trained_models_api()
        result = models_api.predict_icd(
            tradmed_term=tradmed_term.term_name,
            symptoms=symptoms or tradmed_term.symptoms or '',
            description=description or tradmed_term.description or '',
            top_k=1  # Get best prediction
        )
        
        if result['status'] == 'error' or not result.get('predictions'):
            return jsonify({
                'success': False,
                'message': 'ML prediction failed or returned no results'
            }), 500
        
        # Get best prediction
        best_pred = result['predictions'][0]
        icd_code = best_pred['icd_code']
        confidence = best_pred['confidence']
        
        # Find or create ICD-11 term
        icd11_term = ICD11Term.query.filter_by(icd_code=icd_code).first()
        
        if not icd11_term:
            # Create new ICD-11 term from prediction
            icd11_term = ICD11Term(
                icd_code=icd_code,
                term_name=f'ICD {icd_code}',
                category='ML-predicted',
                description=f'Predicted by ML model with {confidence:.2%} confidence'
            )
            db.session.add(icd11_term)
            db.session.flush()
        
        # Check if mapping already exists
        existing = Mapping.query.filter_by(
            tradmed_term_id=tradmed_term.id,
            icd11_term_id=icd11_term.id
        ).first()
        
        if existing:
            return jsonify({
                'success': False,
                'message': 'Mapping already exists',
                'mapping_id': existing.id
            }), 409
        
        # Create mapping
        mapping = Mapping(
            user_id=current_user.id,
            tradmed_term_id=tradmed_term.id,
            icd11_term_id=icd11_term.id,
            mapping_type='ml_predicted',
            reasoning=f"ML model prediction (ensemble) with {confidence:.2%} confidence",
            confidence_score=confidence,
            is_verified=(confidence >= 0.85)  # High-confidence mappings auto-verified
        )
        
        db.session.add(mapping)
        db.session.flush()
        
        # Create notification
        notification = Notification(
            user_id=current_user.id,
            title='ML Mapping Created',
            message=f'ML model created mapping: {tradmed_term.term_name} → {icd11_term.icd_code}',
            notification_type='mapping_created',
            priority='normal'
        )
        db.session.add(notification)
        
        db.session.commit()
        
        return jsonify({
            'success': True,
            'mapping_id': mapping.id,
            'tradmed_term': {
                'id': tradmed_term.id,
                'name': tradmed_term.term_name,
                'system': tradmed_term.system
            },
            'icd11_term': {
                'id': icd11_term.id,
                'code': icd11_term.icd_code,
                'name': icd11_term.term_name
            },
            'confidence_score': confidence,
            'is_verified': mapping.is_verified,
            'all_predictions': result.get('predictions', [])
        }), 201
        
    except Exception as e:
        db.session.rollback()
        import logging
        logging.error(f"ML create mapping error: {str(e)}")
        
        return jsonify({
            'success': False,
            'message': 'Failed to create ML-based mapping',
            'error_details': str(e) if current_user.role == 'admin' else None
        }), 500

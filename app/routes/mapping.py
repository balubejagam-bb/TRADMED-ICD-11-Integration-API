from flask import Blueprint, render_template, request, jsonify, flash, redirect, url_for
from flask_login import login_required, current_user
from app.database import db
from app.models import Mapping, TradmedTerm, ICD11Term, Notification
from app.utils.gemini_api import GeminiAPI
from app.utils.mapping_engine import MappingEngine
from app.utils.audit_logger import AuditLogger
from app.utils.tradmed_knowledge import (
    get_tradmed_systems,
    get_other_tradmed_systems,
    get_comparative_analysis,
    get_taxonomy_overview,
    get_mapping_challenges,
    get_fhir_integration_notes
)
from datetime import datetime
from sqlalchemy import or_
import json
import uuid
import sys
import os

# Add TRAIN directory to Python path for trained models
sys.path.insert(0, os.path.join(os.path.dirname(__file__), '..', '..', 'TRAIN'))

# Import trained models
try:
    from prediction_api import get_api as get_trained_models_api
    TRAINED_MODELS_AVAILABLE = True
except ImportError as e:
    print(f"Warning: Trained models not available: {e}")
    TRAINED_MODELS_AVAILABLE = False

mapping_bp = Blueprint('mapping', __name__)

@mapping_bp.route('/')
@login_required
def index():
    # Get all tradmed terms for search
    tradmed_terms = TradmedTerm.query.all()
    icd11_terms = ICD11Term.query.all()

    knowledge_sections = get_tradmed_systems()
    other_systems = get_other_tradmed_systems()
    comparative_analysis = get_comparative_analysis()
    taxonomy = get_taxonomy_overview()
    mapping_challenges = get_mapping_challenges()
    fhir_notes = get_fhir_integration_notes()
    
    return render_template('mapping/index.html',
                         tradmed_terms=tradmed_terms,
                         icd11_terms=icd11_terms,
                         knowledge_sections=knowledge_sections,
                         other_systems=other_systems,
                         comparative_analysis=comparative_analysis,
                         taxonomy=taxonomy,
                         mapping_challenges=mapping_challenges,
                         fhir_notes=fhir_notes)

@mapping_bp.route('/search')
@login_required
def search():
    query = request.args.get('q', '')
    search_type = request.args.get('type', 'both')  # tradmed, icd11, both
    
    results = {'tradmed': [], 'icd11': []}
    
    if search_type in ['tradmed', 'both']:
        tradmed_results = TradmedTerm.query.filter(
            TradmedTerm.term_name.contains(query)
        ).limit(10).all()
        results['tradmed'] = [{
            'id': term.id,
            'name': term.term_name,
            'type': term.term_type,
            'system': term.system,
            'description': term.description
        } for term in tradmed_results]
    
    if search_type in ['icd11', 'both']:
        icd11_results = ICD11Term.query.filter(
            or_(
                ICD11Term.term_name.contains(query),
                ICD11Term.icd_code.contains(query)
            )
        ).limit(10).all()
        results['icd11'] = [{
            'id': term.id,
            'code': term.icd_code,
            'name': term.term_name,
            'category': term.category,
            'description': term.description
        } for term in icd11_results]
    
    return jsonify(results)

@mapping_bp.route('/create', methods=['POST'])
@login_required
def create_mapping():
    try:
        data = request.get_json()
        
        if not data:
            return jsonify({'success': False, 'message': 'No data provided'}), 400
        
        tradmed_term_id = data.get('tradmed_term_id')
        icd11_term_id = data.get('icd11_term_id')
        mapping_type = data.get('mapping_type', 'suggested')
        reasoning = data.get('reasoning', '')
        confidence_score = data.get('confidence_score', 0.8)
        
        # Validate required fields
        if not tradmed_term_id or not icd11_term_id:
            return jsonify({
                'success': False, 
                'message': 'Both TRADMED and ICD-11 terms are required'
            }), 400
        
        # Get terms from database
        tradmed_term = TradmedTerm.query.get(tradmed_term_id)
        icd11_term = ICD11Term.query.get(icd11_term_id)
        
        if not tradmed_term:
            return jsonify({'success': False, 'message': 'TRADMED term not found'}), 404
        
        if not icd11_term:
            return jsonify({'success': False, 'message': 'ICD-11 term not found'}), 404
        
        # Check if mapping already exists
        existing_mapping = Mapping.query.filter_by(
            user_id=current_user.id,
            tradmed_term_id=tradmed_term_id,
            icd11_term_id=icd11_term_id
        ).first()
        
        if existing_mapping:
            return jsonify({
                'success': False, 
                'message': 'Mapping already exists',
                'mapping_id': existing_mapping.id
            }), 409
        
        # Use Gemini API to enhance mapping with AI analysis
        analysis_result = None
        comprehensive_analysis = None
        gemini_api = None
        try:
            gemini_api = GeminiAPI()
            analysis_result = gemini_api.create_comprehensive_mapping(tradmed_term, current_user)
            if analysis_result and analysis_result.get('success'):
                # Keep both structured and raw responses
                comprehensive_analysis = analysis_result.get('comprehensive_mapping')
                # Extract confidence from AI if not provided
                if confidence_score == 0.8 and comprehensive_analysis:
                    # Try to extract confidence from analysis
                    if isinstance(comprehensive_analysis, dict):
                        primary_mappings = comprehensive_analysis.get('primary_mappings', [])
                        if primary_mappings and len(primary_mappings) > 0:
                            confidence_score = primary_mappings[0].get('confidence', 0.8)
        except Exception as ai_error:
            print(f"AI analysis failed: {str(ai_error)}")
            # Continue without AI analysis
        
        # Create new mapping
        mapping = Mapping(
            user_id=current_user.id,
            tradmed_term_id=tradmed_term_id,
            icd11_term_id=icd11_term_id,
            mapping_type=mapping_type,
            reasoning=reasoning if reasoning else f"Mapping between {tradmed_term.term_name} and {icd11_term.icd_code}",
            confidence_score=confidence_score,
            is_verified=(confidence_score >= 0.75 and mapping_type == 'direct')  # Auto-verify high-confidence direct mappings
        )
        
        db.session.add(mapping)
        db.session.flush()  # Get mapping ID without committing
        
        # Generate FHIR resources if requested
        fhir_data = None
        if data.get('generate_fhir', False) and gemini_api is not None:
            try:
                mapping_data = {
                    'mapping_id': mapping.id,
                    'tradmed_term': tradmed_term.term_name,
                    'tradmed_system': tradmed_term.system,
                    'icd11_code': icd11_term.icd_code,
                    'icd11_name': icd11_term.term_name,
                    'confidence_score': confidence_score,
                    'mapping_type': mapping_type
                }
                fhir_result = gemini_api.generate_fhir_mapping(mapping_data)
                if fhir_result.get('success'):
                    fhir_data = fhir_result.get('fhir_resources')
            except Exception as fhir_error:
                print(f"FHIR generation failed: {str(fhir_error)}")
        
        # Create notification
        notification = Notification(
            user_id=current_user.id,
            title='Mapping Created Successfully',
            message=f'Mapping created: {tradmed_term.term_name} → {icd11_term.icd_code}',
            notification_type='mapping_created',
            priority='normal'
        )
        db.session.add(notification)
        
        # Commit all changes
        db.session.commit()
        
        # Log mapping creation to audit trail
        try:
            # Prefer logging full analysis_result (includes raw_response) when available
            if analysis_result:
                ai_response = analysis_result
            else:
                # Fallback: include raw reasoning text under raw_response for consistency
                ai_response = {'raw_response': reasoning} if isinstance(reasoning, str) else reasoning
            
            # Extract confidence factors
            confidence_factors = {
                'overall_confidence': confidence_score,
                'mapping_type': mapping_type
            }
            
            # Extract suggested alternatives if available
            suggested_alternatives = []
            if comprehensive_analysis and isinstance(comprehensive_analysis, dict):
                primary_mappings = comprehensive_analysis.get('primary_mappings', [])
                if len(primary_mappings) > 1:
                    suggested_alternatives = primary_mappings[1:]  # All except the selected one
            
            # Log the mapping creation with full audit details
            AuditLogger.log_mapping_creation(
                mapping_id=mapping.id,
                user_id=current_user.id,
                ai_response=ai_response,
                confidence_factors=confidence_factors,
                suggested_alternatives=suggested_alternatives
            )
        except Exception as audit_error:
            # Don't fail the mapping if audit logging fails
            print(f"Audit logging failed: {str(audit_error)}")
        
        # Log FHIR generation if it occurred
        if fhir_data:
            try:
                AuditLogger.log_fhir_generation(
                    mapping_id=mapping.id,
                    user_id=current_user.id,
                    fhir_validation_status='valid'
                )
            except Exception as fhir_audit_error:
                print(f"FHIR audit logging failed: {str(fhir_audit_error)}")
        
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
            'confidence_score': confidence_score,
            'mapping_type': mapping_type,
            'is_verified': mapping.is_verified,
            'comprehensive_analysis': comprehensive_analysis,
            'fhir_data': fhir_data,
            'created_at': mapping.created_at.isoformat()
        }), 201
        
    except Exception as e:
        db.session.rollback()
        print(f"Error creating mapping: {str(e)}")
        return jsonify({
            'success': False, 
            'message': f'Failed to create mapping: {str(e)}'
        }), 500

@mapping_bp.route('/ai-suggest', methods=['POST'])
@login_required
def ai_suggest_mapping():
    try:
        data = request.get_json()
        tradmed_term_id = data.get('tradmed_term_id')
        
        if not tradmed_term_id:
            return jsonify({'success': False, 'message': 'TRADMED term ID is required'}), 400
        
        tradmed_term = TradmedTerm.query.get(tradmed_term_id)
        if not tradmed_term:
            return jsonify({'success': False, 'message': 'TRADMED term not found'}), 404
        
        try:
            # Use Gemini API to suggest ICD-11 mappings
            gemini_api = GeminiAPI()
            suggestions = gemini_api.suggest_icd11_mapping(tradmed_term)
            
            return jsonify({
                'success': True, 
                'suggestions': suggestions,
                'tradmed_term': {
                    'id': tradmed_term.id,
                    'name': tradmed_term.term_name,
                    'system': tradmed_term.system
                }
            }), 200
        except Exception as ai_error:
            print(f"AI suggestion error: {str(ai_error)}")
            return jsonify({
                'success': False, 
                'message': f'Failed to get AI suggestions: {str(ai_error)}'
            }), 500
    except Exception as e:
        print(f"Error in AI suggest: {str(e)}")
        return jsonify({
            'success': False, 
            'message': f'Internal server error: {str(e)}'
        }), 500

@mapping_bp.route('/recent', methods=['GET'])
@login_required
def get_recent_mappings():
    try:
        limit = request.args.get('limit', 20, type=int)
        
        mappings = Mapping.query.filter_by(user_id=current_user.id)\
            .order_by(Mapping.created_at.desc())\
            .limit(limit).all()
        
        results = []
        for mapping in mappings:
            results.append({
                'id': mapping.id,
                'tradmed_term': {
                    'id': mapping.tradmed_term.id,
                    'name': mapping.tradmed_term.term_name,
                    'system': mapping.tradmed_term.system,
                    'type': mapping.tradmed_term.term_type
                },
                'icd11_term': {
                    'id': mapping.icd11_term.id,
                    'code': mapping.icd11_term.icd_code,
                    'name': mapping.icd11_term.term_name,
                    'category': mapping.icd11_term.category
                },
                'confidence_score': mapping.confidence_score,
                'mapping_type': mapping.mapping_type,
                'reasoning': mapping.reasoning,
                'is_verified': mapping.is_verified,
                'created_at': mapping.created_at.isoformat(),
                'updated_at': mapping.updated_at.isoformat()
            })
        
        return jsonify({
            'success': True,
            'mappings': results,
            'count': len(results)
        }), 200
    except Exception as e:
        print(f"Error getting recent mappings: {str(e)}")
        return jsonify({
            'success': False,
            'message': f'Failed to get recent mappings: {str(e)}'
        }), 500

@mapping_bp.route('/delete/<int:mapping_id>', methods=['DELETE'])
@login_required
def delete_mapping(mapping_id):
    try:
        mapping = Mapping.query.filter_by(
            id=mapping_id,
            user_id=current_user.id
        ).first()
        
        if not mapping:
            return jsonify({
                'success': False,
                'message': 'Mapping not found or you do not have permission to delete it'
            }), 404
        
        db.session.delete(mapping)
        db.session.commit()
        
        return jsonify({
            'success': True,
            'message': 'Mapping deleted successfully'
        }), 200
    except Exception as e:
        db.session.rollback()
        print(f"Error deleting mapping: {str(e)}")
        return jsonify({
            'success': False,
            'message': f'Failed to delete mapping: {str(e)}'
        }), 500

@mapping_bp.before_request
def check_session():
    """Check session validity before each request"""
    if not current_user.is_authenticated:
        if request.is_xhr:  # For AJAX requests
            return jsonify({
                'success': False,
                'error': 'Session expired',
                'redirect': url_for('auth.login')
            }), 401
        return redirect(url_for('auth.login'))

@mapping_bp.route('/visualize/<int:mapping_id>')
@login_required
def visualize_mapping(mapping_id):
    # Check if user is authenticated
    if not current_user.is_authenticated:
        flash('Your session has expired. Please log in again.', 'warning')
        return redirect(url_for('auth.login'))
        
    mapping = Mapping.query.filter_by(
        id=mapping_id,
        user_id=current_user.id
    ).first_or_404()
    
    # Ensure all related data is properly loaded
    tradmed_term = mapping.tradmed_term
    icd11_term = mapping.icd11_term
    
    # Create the full mapping context
    mapping_context = {
        'id': mapping.id,
        'tradmed_term': {
            'term_name': tradmed_term.term_name,
            'system': tradmed_term.system,
            'term_type': tradmed_term.term_type,
            'description': tradmed_term.description or '',
            'symptoms': tradmed_term.symptoms or '',
            'treatments': tradmed_term.treatments or ''
        },
        'icd11_term': {
            'icd_code': icd11_term.icd_code,
            'term_name': icd11_term.term_name,
            'category': icd11_term.category or '',
            'description': icd11_term.description or '',
            'symptoms': icd11_term.symptoms or '',
            'treatments': icd11_term.treatments or ''
        },
        'confidence_score': mapping.confidence_score,
        'confidence_percent': int(mapping.confidence_score * 100),
        'mapping_type': mapping.mapping_type,
        'reasoning': mapping.reasoning,
        'is_verified': mapping.is_verified,
        'created_at': mapping.created_at,
        'updated_at': mapping.updated_at,
        'user': {
            'username': mapping.user.username if mapping.user else 'Unknown'
        }
    }
    
    return render_template('mapping/visualize.html', mapping=mapping_context)

@mapping_bp.route('/api/visualization-data')
@login_required
def get_visualization_data():
    """Get data for 3D mapping visualization"""
    try:
        # Check if user is authenticated
        if not current_user.is_authenticated:
            return jsonify({
                'success': False,
                'error': 'Authentication required',
                'redirect': url_for('auth.login')
            }), 401
            
        # Get all mappings for the current user
        mappings = Mapping.query.filter_by(user_id=current_user.id).all()
        
        if not mappings:
            return jsonify({
                'success': True,
                'data': {
                    'nodes': [],
                    'edges': [],
                    'stats': {
                        'total_mappings': 0,
                        'verified_mappings': 0,
                        'avg_confidence': 0
                    }
                }
            })
        
        # Create nodes for TRADMED terms and ICD-11 codes
        tradmed_nodes = {}
        icd11_nodes = {}
        edges = []
        
        for mapping in mappings:
            # Only include if both terms are properly loaded
            if not mapping.tradmed_term or not mapping.icd11_term:
                continue
                
            # TRADMED node
            tradmed_key = f"tradmed_{mapping.tradmed_term.id}"
            if tradmed_key not in tradmed_nodes:
                tradmed_nodes[tradmed_key] = {
                    'id': tradmed_key,
                    'label': mapping.tradmed_term.term_name,
                    'type': 'tradmed',
                    'system': mapping.tradmed_term.system,
                    'term_type': mapping.tradmed_term.term_type,
                    'description': mapping.tradmed_term.description or '',
                    'mappings_count': 1
                }
            else:
                tradmed_nodes[tradmed_key]['mappings_count'] += 1
            
            # ICD-11 node
            icd11_key = f"icd11_{mapping.icd11_term.id}"
            if icd11_key not in icd11_nodes:
                icd11_nodes[icd11_key] = {
                    'id': icd11_key,
                    'label': f"{mapping.icd11_term.icd_code}: {mapping.icd11_term.term_name}",
                    'type': 'icd11',
                    'code': mapping.icd11_term.icd_code,
                    'category': mapping.icd11_term.category,
                    'description': mapping.icd11_term.description or '',
                    'mappings_count': 1
                }
            else:
                icd11_nodes[icd11_key]['mappings_count'] += 1
            
            # Edge (mapping connection)
            edges.append({
                'source': tradmed_key,
                'target': icd11_key,
                'confidence': mapping.confidence_score,
                'mapping_type': mapping.mapping_type,
                'is_verified': mapping.is_verified,
                'created_at': mapping.created_at.isoformat(),
                'reasoning': mapping.reasoning or '',
                'description': f"{mapping.tradmed_term.term_name} → {mapping.icd11_term.term_name}"
            })
            
        # Prepare visualization data
        vis_data = {
            'nodes': list(tradmed_nodes.values()) + list(icd11_nodes.values()),
            'edges': edges,
            'stats': {
                'total_mappings': len(mappings),
                'verified_mappings': sum(1 for m in mappings if m.is_verified),
                'avg_confidence': sum(m.confidence_score for m in mappings) / len(mappings) if mappings else 0
            }
        }
        
        # Add all nodes to the data
        vis_data['nodes'] = list(tradmed_nodes.values()) + list(icd11_nodes.values())
        
        return jsonify({'success': True, 'data': vis_data})
        
    except Exception as e:
        return jsonify({'success': False, 'error': str(e)})


@mapping_bp.route('/edit/<int:mapping_id>', methods=['GET', 'POST'])
@login_required
def edit_mapping(mapping_id):
    """Allow mapping owner (or admins via front-end role) to edit mapping details."""
    mapping = Mapping.query.filter_by(id=mapping_id).first_or_404()

    # Only allow owner or admins (admin role check can be enforced in UI or middleware)
    if mapping.user_id != current_user.id and getattr(current_user, 'role', '') != 'admin':
        flash('You do not have permission to edit this mapping.', 'error')
        return redirect(url_for('dashboard.mappings'))

    if request.method == 'POST':
        try:
            mapping.mapping_type = request.form.get('mapping_type', mapping.mapping_type)
            mapping.reasoning = request.form.get('reasoning', mapping.reasoning)
            # allow updating confidence (float)
            try:
                mapping.confidence_score = float(request.form.get('confidence_score', mapping.confidence_score))
            except (TypeError, ValueError):
                pass
            # allow toggling verification if owner or admin
            is_verified_val = request.form.get('is_verified')
            if is_verified_val is not None:
                mapping.is_verified = True if is_verified_val in ['1', 'true', 'on'] else False

            mapping.updated_at = datetime.utcnow()
            db.session.commit()
            flash('Mapping updated successfully.', 'success')
            return redirect(url_for('mapping.visualize_mapping', mapping_id=mapping.id))
        except Exception as e:
            db.session.rollback()
            print(f"Error updating mapping: {str(e)}")
            flash('Failed to update mapping.', 'error')
            return redirect(url_for('mapping.edit_mapping', mapping_id=mapping.id))

    # GET -> render edit form
    return render_template('mapping/edit.html', mapping=mapping)

@mapping_bp.route('/batch-upload', methods=['POST'])
@login_required
def batch_upload():
    if 'file' not in request.files:
        return jsonify({'success': False, 'message': 'No file uploaded'})
    
    file = request.files['file']
    if file.filename == '':
        return jsonify({'success': False, 'message': 'No file selected'})
    
    try:
        # Process CSV/Excel file for batch mapping
        # This would involve parsing the file and creating multiple mappings
        # For now, return success
        return jsonify({'success': True, 'message': 'Batch upload completed'})
    except Exception as e:
        return jsonify({'success': False, 'message': 'Failed to process file'})

@mapping_bp.route('/chat')
@login_required
def chat():
    """AI Mapping Assistant Chat Interface"""
    return render_template('mapping/chat.html')

@mapping_bp.route('/reverse-lookup')
@login_required
def reverse_lookup():
    """AI-Powered Reverse Lookup Interface"""
    return render_template('mapping/reverse_lookup.html')

@mapping_bp.route('/bidirectional-search', methods=['POST'])
@login_required
def bidirectional_search():
    """Enhanced bidirectional search with AI-powered analysis"""
    data = request.get_json()
    query = data.get('query', '')
    direction = data.get('direction', 'both')  # tradmed_to_icd11, icd11_to_tradmed, both
    
    try:
        gemini_api = GeminiAPI()
        mapping_engine = MappingEngine()
        
        results = {'tradmed_to_icd11': [], 'icd11_to_tradmed': []}
        
        if direction in ['both', 'tradmed_to_icd11']:
            # Search TRADMED terms and get AI-powered ICD-11 suggestions
            tradmed_terms = TradmedTerm.query.filter(
                TradmedTerm.term_name.contains(query)
            ).limit(5).all()
            
            for term in tradmed_terms:
                comprehensive_mapping = gemini_api.create_comprehensive_mapping(term, current_user)
                results['tradmed_to_icd11'].append({
                    'tradmed_term': {
                        'id': term.id,
                        'name': term.term_name,
                        'type': term.term_type,
                        'system': term.system,
                        'description': term.description
                    },
                    'ai_analysis': comprehensive_mapping
                })
        
        if direction in ['both', 'icd11_to_tradmed']:
            # Search ICD-11 terms and get reverse mapping suggestions
            icd11_terms = ICD11Term.query.filter(
                ICD11Term.term_name.contains(query)
            ).limit(5).all()
            
            for term in icd11_terms:
                reverse_mapping = gemini_api.analyze_bidirectional_mapping(term, current_user)
                results['icd11_to_tradmed'].append({
                    'icd11_term': {
                        'id': term.id,
                        'code': term.icd_code,
                        'name': term.term_name,
                        'category': term.category,
                        'description': term.description
                    },
                    'reverse_analysis': reverse_mapping
                })
        
        return jsonify({'success': True, 'results': results})
        
    except Exception as e:
        return jsonify({'success': False, 'message': f'Bidirectional search failed: {str(e)}'})

@mapping_bp.route('/ai-chat', methods=['POST'])
@login_required
def ai_chat():
    """Enhanced AI chat for intelligent mapping assistance"""
    data = request.get_json()
    message = data.get('message', '')
    session_id = data.get('session_id')
    
    try:
        # Create new chat session if none provided
        if not session_id:
            from app.models import ChatSession
            session = ChatSession(
                user_id=current_user.id,
                session_name=f"Mapping Session {datetime.now().strftime('%Y-%m-%d %H:%M')}"
            )
            db.session.add(session)
            db.session.commit()
            session_id = session.id
        
        gemini_api = GeminiAPI()
        chat_response = gemini_api.intelligent_chat_mapping(message, current_user, session_id)
        
        return jsonify({
            'success': True,
            'response': chat_response.get('response'),
            'actionables': chat_response.get('actionables', {}),
            'session_id': session_id
        })
        
    except Exception as e:
        return jsonify({'success': False, 'message': f'AI chat failed: {str(e)}'})

@mapping_bp.route('/generate-fhir/<int:mapping_id>')
@login_required
def generate_fhir_resources(mapping_id):
    """Generate FHIR resources for a specific mapping"""
    # Allow viewing any mapping, not just user's own
    mapping = Mapping.query.get_or_404(mapping_id)
    
    try:
        mapping_data = {
            'mapping_id': mapping.id,
            'tradmed_term': mapping.tradmed_term.term_name,
            'tradmed_system': mapping.tradmed_term.system,
            'icd11_code': mapping.icd11_term.icd_code,
            'icd11_name': mapping.icd11_term.term_name,
            'confidence_score': mapping.confidence_score,
            'mapping_type': mapping.mapping_type,
            'reasoning': mapping.reasoning
        }
        
        fhir_validation_status = 'pending'
        
        try:
            gemini_api = GeminiAPI()
            fhir_result = gemini_api.generate_fhir_mapping(mapping_data)
            
            if fhir_result.get('success'):
                fhir_validation_status = 'valid'
                
                # Log FHIR generation to audit trail
                try:
                    AuditLogger.log_fhir_generation(
                        mapping_id=mapping.id,
                        user_id=current_user.id,
                        fhir_validation_status=fhir_validation_status
                    )
                except Exception as audit_error:
                    print(f"FHIR audit logging failed: {str(audit_error)}")
                
                return jsonify(fhir_result), 200
            else:
                # If AI fails, generate basic FHIR structure
                return generate_basic_fhir(mapping_data, current_user.id)
        except ValueError as ve:
            # Gemini API key not configured - use basic FHIR
            print(f"Gemini API not available: {str(ve)}, using basic FHIR generation")
            return generate_basic_fhir(mapping_data, current_user.id)
        except Exception as gemini_error:
            print(f"Gemini API error: {str(gemini_error)}, using basic FHIR generation")
            return generate_basic_fhir(mapping_data, current_user.id)
        
    except Exception as e:
        return jsonify({
            'success': False,
            'message': f'FHIR generation failed: {str(e)}',
            'fhir_resources': None
        }), 500

def generate_basic_fhir(mapping_data, user_id):
    """Generate basic FHIR ConceptMap when AI is unavailable"""
    fhir_concept_map = {
        "resourceType": "ConceptMap",
        "id": f"tradmed-icd11-mapping-{mapping_data['mapping_id']}",
        "url": f"http://tradmed-icd11-api.org/ConceptMap/{mapping_data['mapping_id']}",
        "version": "1.0.0",
        "name": "TRADMEDtoICD11Mapping",
        "title": f"TRADMED to ICD-11 Mapping: {mapping_data['tradmed_term']}",
        "status": "draft",
        "experimental": True,
        "date": datetime.now().isoformat(),
        "publisher": "TRADMED-ICD-11 Integration API",
        "description": f"Mapping between {mapping_data['tradmed_system']} term '{mapping_data['tradmed_term']}' and ICD-11 code {mapping_data['icd11_code']}",
        "sourceUri": f"http://tradmed.org/{mapping_data['tradmed_system']}",
        "targetUri": "http://id.who.int/icd11/mms",
        "group": [
            {
                "source": f"http://tradmed.org/{mapping_data['tradmed_system']}",
                "target": "http://id.who.int/icd11/mms",
                "element": [
                    {
                        "code": mapping_data['tradmed_term'],
                        "display": mapping_data['tradmed_term'],
                        "target": [
                            {
                                "code": mapping_data['icd11_code'],
                                "display": mapping_data['icd11_name'],
                                "equivalence": mapping_data['mapping_type'],
                                "comment": mapping_data['reasoning']
                            }
                        ]
                    }
                ]
            }
        ]
    }
    
    # Log basic FHIR generation
    try:
        AuditLogger.log_fhir_generation(
            mapping_id=mapping_data['mapping_id'],
            user_id=user_id,
            fhir_validation_status='basic'
        )
    except Exception as audit_error:
        print(f"Basic FHIR audit logging failed: {str(audit_error)}")
    
    return jsonify({
        'success': True,
        'fhir_resources': {
            'ConceptMap': fhir_concept_map
        },
        'note': 'Basic FHIR structure generated (AI enhancement unavailable)'
    }), 200

@mapping_bp.route('/treatment-pathways/<int:tradmed_term_id>')
@login_required
def get_treatment_pathways(tradmed_term_id):
    """Get comprehensive treatment pathways for a TRADMED term"""
    tradmed_term = TradmedTerm.query.get_or_404(tradmed_term_id)
    
    try:
        gemini_api = GeminiAPI()
        comprehensive_analysis = gemini_api.create_comprehensive_mapping(tradmed_term, current_user)
        
        return jsonify({
            'success': True,
            'tradmed_term': {
                'id': tradmed_term.id,
                'name': tradmed_term.term_name,
                'system': tradmed_term.system
            },
            'treatment_pathways': comprehensive_analysis
        })
        
    except Exception as e:
        return jsonify({'success': False, 'message': f'Treatment pathway analysis failed: {str(e)}'})

@mapping_bp.route('/knowledge-base/search', methods=['POST'])
@login_required
def search_knowledge_base():
    """Search the knowledge base with AI-enhanced results"""
    data = request.get_json()
    query = data.get('query', '')
    
    try:
        # Perform database search
        tradmed_results = TradmedTerm.query.filter(
            TradmedTerm.term_name.contains(query) |
            TradmedTerm.description.contains(query) |
            TradmedTerm.symptoms.contains(query)
        ).limit(10).all()
        
        icd11_results = ICD11Term.query.filter(
            ICD11Term.term_name.contains(query) |
            ICD11Term.description.contains(query)
        ).limit(10).all()
        
        # Get AI-enhanced analysis
        gemini_api = GeminiAPI()
        ai_context = gemini_api.chat_with_context(
            f"Provide educational content and context for the search query: {query}",
            current_user
        )
        
        knowledge_sections = []
        for section in get_tradmed_systems():
            block_text = ' '.join([
                section.title,
                section.origin,
                section.philosophy,
                ' '.join(', '.join(items) for highlight in section.highlights for items in highlight.values())
            ]).lower()
            if query.lower() in block_text or not query:
                knowledge_sections.append({
                    'id': section.identifier,
                    'title': section.title,
                    'icon': section.icon,
                    'origin': section.origin,
                    'philosophy': section.philosophy,
                    'highlights': section.highlights
                })

        return jsonify({
            'success': True,
            'tradmed_results': [{
                'id': term.id,
                'name': term.term_name,
                'type': term.term_type,
                'system': term.system,
                'description': term.description,
                'symptoms': term.symptoms,
                'treatments': term.treatments
            } for term in tradmed_results],
            'icd11_results': [{
                'id': term.id,
                'code': term.icd_code,
                'name': term.term_name,
                'category': term.category,
                'description': term.description
            } for term in icd11_results],
            'ai_context': ai_context,
            'knowledge_sections': knowledge_sections
        })
        
    except Exception as e:
        return jsonify({'success': False, 'message': f'Knowledge base search failed: {str(e)}'})

@mapping_bp.route('/export')
@login_required
def export_mappings():
    format_type = request.args.get('format', 'json')  # json, csv, excel, fhir
    
    mappings = Mapping.query.filter_by(user_id=current_user.id).all()
    
    if format_type == 'json':
        data = []
        for mapping in mappings:
            data.append({
                'id': mapping.id,
                'tradmed_term': mapping.tradmed_term.term_name,
                'tradmed_system': mapping.tradmed_term.system,
                'icd11_code': mapping.icd11_term.icd_code,
                'icd11_name': mapping.icd11_term.term_name,
                'confidence_score': mapping.confidence_score,
                'mapping_type': mapping.mapping_type,
                'reasoning': mapping.reasoning,
                'created_at': mapping.created_at.isoformat()
            })
        
        return jsonify(data)
    
    elif format_type == 'fhir':
        # Export as FHIR Bundle
        try:
            gemini_api = GeminiAPI()
            bundle_data = []
            
            for mapping in mappings[:10]:  # Limit for performance
                mapping_data = {
                    'mapping_id': mapping.id,
                    'tradmed_term': mapping.tradmed_term.term_name,
                    'icd11_code': mapping.icd11_term.icd_code,
                    'confidence_score': mapping.confidence_score
                }
                fhir_result = gemini_api.generate_fhir_mapping(mapping_data)
                if fhir_result.get('success'):
                    bundle_data.append(fhir_result.get('fhir_resources'))
            
            return jsonify({
                'resourceType': 'Bundle',
                'id': f'tradmed-mappings-{current_user.id}',
                'type': 'collection',
                'entry': bundle_data
            })
            
        except Exception as e:
            return jsonify({'success': False, 'message': f'FHIR export failed: {str(e)}'})
    
    # Add CSV and Excel export functionality here
    return jsonify({'success': False, 'message': 'Export format not supported'})

@mapping_bp.route('/verify/<int:mapping_id>', methods=['POST'])
@login_required
def verify_mapping(mapping_id):
    """Mark a mapping as verified (requires admin/doctor/researcher role)"""
    if current_user.role not in ['admin', 'doctor', 'researcher']:
        return jsonify({'success': False, 'message': 'Insufficient permissions'}), 403
    
    try:
        data = request.get_json() or {}
        verification_notes = data.get('notes', '')
        
        mapping = Mapping.query.get(mapping_id)
        if not mapping:
            return jsonify({'success': False, 'message': 'Mapping not found'}), 404
        
        mapping.is_verified = True
        mapping.verified_by = current_user.id
        db.session.commit()
        
        # Log verification to audit trail
        try:
            AuditLogger.log_mapping_verification(
                mapping_id=mapping.id,
                user_id=current_user.id,
                verification_notes=verification_notes or f"Verified by {current_user.username}"
            )
        except Exception as audit_error:
            print(f"Verification audit logging failed: {str(audit_error)}")
        
        return jsonify({'success': True, 'message': 'Mapping verified successfully'}), 200
    except Exception as e:
        db.session.rollback()
        return jsonify({'success': False, 'message': f'Failed to verify mapping: {str(e)}'}), 500

@mapping_bp.route('/quick-add/icd11', methods=['POST'])
@login_required
def quick_add_icd11():
    """Quickly add an ICD-11 term (used when AI suggests a code not in local DB)."""
    try:
        data = request.get_json() or {}
        icd_code = (data.get('icd_code') or '').strip()
        term_name = (data.get('term_name') or '').strip()
        category = (data.get('category') or 'AI-suggested').strip()

        if not icd_code or not term_name:
            return jsonify({'success': False, 'message': 'icd_code and term_name are required'}), 400

        # Check if exists
        existing = ICD11Term.query.filter_by(icd_code=icd_code).first()
        if existing:
            return jsonify({'success': True, 'id': existing.id, 'code': existing.icd_code, 'name': existing.term_name})

        term = ICD11Term(
            icd_code=icd_code,
            term_name=term_name,
            category=category,
            description=data.get('description'),
            symptoms=data.get('symptoms'),
            treatments=data.get('treatments')
        )
        db.session.add(term)
        db.session.commit()

        return jsonify({'success': True, 'id': term.id, 'code': term.icd_code, 'name': term.term_name}), 201
    except Exception as e:
        db.session.rollback()
        return jsonify({'success': False, 'message': f'Failed to quick add ICD-11 term: {str(e)}'}), 500

@mapping_bp.route('/quick-add/tradmed', methods=['POST'])
@login_required
def quick_add_tradmed():
    """Quickly add a TRADMED term (used when user wants to map a concept not in local DB)."""
    try:
        data = request.get_json() or {}
        term_name = (data.get('term_name') or '').strip()
        term_type = (data.get('term_type') or 'disease').strip()
        system = (data.get('system') or 'Ayurveda').strip()

        if not term_name:
            return jsonify({'success': False, 'message': 'term_name is required'}), 400

        # Create a unique term_id
        term_id = f"TM-{uuid.uuid4().hex[:8].upper()}"

        term = TradmedTerm(
            term_id=term_id,
            term_name=term_name,
            term_type=term_type,
            system=system,
            description=data.get('description'),
            symptoms=data.get('symptoms'),
            treatments=data.get('treatments'),
            precautions=data.get('precautions')
        )
        db.session.add(term)
        db.session.commit()

        return jsonify({'success': True, 'id': term.id, 'name': term.term_name, 'system': term.system}), 201
    except Exception as e:
        db.session.rollback()
        return jsonify({'success': False, 'message': f'Failed to quick add TRADMED term: {str(e)}'}), 500

@mapping_bp.route('/audit/<int:mapping_id>')
@login_required
def view_audit_trail(mapping_id):
    """View complete audit trail for a specific mapping"""
    # Allow viewing any mapping, not just user's own (for transparency)
    mapping = Mapping.query.get_or_404(mapping_id)
    
    try:
        # Get audit trail from audit logger
        audit_trail = AuditLogger.get_mapping_audit_trail(mapping_id)
        
        # Get explainability data
        explainability = AuditLogger.get_explainability_data(mapping_id)
        
        return render_template('mapping/audit_trail.html',
                             mapping=mapping,
                             audit_trail=audit_trail,
                             explainability=explainability)
    except Exception as e:
        flash(f'Failed to load audit trail: {str(e)}', 'error')
        return render_template('mapping/audit_trail.html',
                             mapping=mapping,
                             audit_trail=[],
                             explainability=None)

@mapping_bp.route('/explain/<int:mapping_id>')
@login_required
def explain_mapping(mapping_id):
    """Get explainability data for a mapping (JSON API endpoint)"""
    try:
        explainability = AuditLogger.get_explainability_data(mapping_id)
        
        if not explainability:
            return jsonify({
                'success': False,
                'message': 'No explainability data available for this mapping'
            }), 404
        
        return jsonify({
            'success': True,
            'explainability': explainability
        }), 200
    except Exception as e:
        return jsonify({
            'success': False,
            'message': f'Failed to get explainability data: {str(e)}'
        }), 500

@mapping_bp.route('/auto-map', methods=['POST'])
@login_required
def auto_map():
    """ML/AI-powered automatic mapping creation (ML FIRST for speed)"""
    try:
        data = request.get_json()
        term_name = data.get('term_name', '').strip()
        mapping_type = data.get('mapping_type', 'tradmed_to_icd11')
        symptoms = data.get('symptoms', '').strip()
        description = data.get('description', '').strip()
        use_ml = data.get('use_ml', True)  # Default to ML for speed
        
        if not term_name:
            return jsonify({
                'success': False,
                'message': 'Term name is required'
            }), 400

        # Handle different mapping directions
        if mapping_type == 'tradmed_to_icd11':
            # Search for TRADMED term
            tradmed_term = TradmedTerm.query.filter(
                TradmedTerm.term_name.ilike(f'%{term_name}%')
            ).first()

            if not tradmed_term:
                # Try AI to find term (only if not using ML or ML not available)
                if not use_ml or not TRAINED_MODELS_AVAILABLE:
                    gemini_api = GeminiAPI()
                    suggestions = gemini_api.suggest_tradmed_terms(term_name)

                    # Try to match suggestions against existing DB entries
                    matched = None
                    for s in suggestions:
                        candidate = TradmedTerm.query.filter(TradmedTerm.term_name.ilike(f"%{s.get('term_name')}%"))
                        candidate = candidate.first()
                        if candidate:
                            matched = candidate
                            break

                    if matched:
                        tradmed_term = matched
                    else:
                        return jsonify({
                            'success': False,
                            'message': f'TRADMED term "{term_name}" not found in database.',
                            'ai_suggestions': suggestions if suggestions else []
                        }), 404
                else:
                    return jsonify({
                        'success': False,
                        'message': f'TRADMED term "{term_name}" not found in database.'
                    }), 404

            # ===== FAST ML PREDICTION FIRST =====
            ai_suggestions = []
            analysis_result = None
            
            if use_ml and TRAINED_MODELS_AVAILABLE:
                try:
                    print(f"🚀 Using ML models for fast prediction...")
                    models_api = get_trained_models_api()
                    
                    # Get ML predictions (typically <200ms)
                    ml_result = models_api.predict_icd(
                        tradmed_term=tradmed_term.term_name,
                        symptoms=symptoms or tradmed_term.symptoms or '',
                        description=description or tradmed_term.description or '',
                        top_k=5
                    )
                    
                    if ml_result['status'] == 'success' and ml_result.get('predictions'):
                        # Convert ML predictions to format expected by rest of code
                        ai_suggestions = []
                        for pred in ml_result['predictions']:
                            ai_suggestions.append({
                                'icd_code': pred['icd_code'],
                                'confidence': pred['confidence'],
                                'reasoning': f"ML ensemble prediction (agreement: {pred.get('agreement_score', 0):.2%})",
                                'mapping_type': 'ml_predicted',
                                'term_name': pred.get('icd_name', pred['icd_code'])
                            })
                        
                        print(f"✅ ML prediction successful: {len(ai_suggestions)} suggestions in ~{ml_result.get('prediction_time', 0)}ms")
                        analysis_result = {'source': 'ml_models', 'raw_result': ml_result}
                    else:
                        print(f"⚠️ ML prediction failed, falling back to AI...")
                        use_ml = False  # Trigger AI fallback
                        
                except Exception as ml_error:
                    print(f"⚠️ ML error: {str(ml_error)}, falling back to AI...")
                    use_ml = False  # Trigger AI fallback
            
            # ===== FALLBACK TO AI IF ML FAILED OR NOT REQUESTED =====
            if not ai_suggestions:
                try:
                    print(f"🤖 Using AI (Gemini) for prediction (slower)...")
                    gemini_api = GeminiAPI()
                    
                    # Try comprehensive analysis first (slower but better)
                    try:
                        analysis_result = gemini_api.create_comprehensive_mapping(tradmed_term, current_user)
                        if analysis_result and analysis_result.get('success'):
                            comp = analysis_result.get('comprehensive_mapping')
                            if isinstance(comp, dict):
                                primary = comp.get('primary_mappings') or comp.get('primary_mapping') or []
                                if primary and len(primary) > 0:
                                    ai_suggestions = primary
                    except Exception:
                        analysis_result = None
                    
                    # Fallback to faster suggestion method
                    if not ai_suggestions:
                        ai_suggestions = gemini_api.suggest_icd11_mapping(tradmed_term, symptoms)
                        
                except Exception as ai_error:
                    print(f"❌ AI prediction also failed: {str(ai_error)}")
                    return jsonify({
                        'success': False,
                        'message': 'Both ML and AI predictions failed. Please try again.'
                    }), 500

            if not ai_suggestions or len(ai_suggestions) == 0:
                return jsonify({
                    'success': False,
                    'message': 'Could not find suitable ICD-11 mappings'
                }), 500

            # Get the best suggestion (highest confidence)
            best_suggestion = ai_suggestions[0]

            # Extract mapping details with safe defaults
            icd_code = best_suggestion.get('icd_code', 'Z00.0')
            confidence_score = float(best_suggestion.get('confidence', 0.75))
            reasoning = best_suggestion.get('reasoning', 'Automated mapping')
            map_type = best_suggestion.get('mapping_type', 'ml_predicted' if use_ml and TRAINED_MODELS_AVAILABLE else 'suggested')
            icd_term_name = best_suggestion.get('term_name', icd_code)

            # Find or create ICD-11 term
            icd11_term = ICD11Term.query.filter_by(icd_code=icd_code).first()

            if not icd11_term:
                # Quick-add the ICD-11 term
                icd11_term = ICD11Term(
                    icd_code=icd_code,
                    term_name=icd_term_name,
                    category='ML-predicted' if use_ml and TRAINED_MODELS_AVAILABLE else 'AI-suggested',
                    description=reasoning[:200] if len(reasoning) > 200 else reasoning
                )
                db.session.add(icd11_term)
                db.session.flush()

            # Create the mapping
            mapping = Mapping(
                user_id=current_user.id,
                tradmed_term_id=tradmed_term.id,
                icd11_term_id=icd11_term.id,
                mapping_type=map_type,
                reasoning=reasoning,
                confidence_score=confidence_score,
                is_verified=(confidence_score >= 0.85 and map_type in ['ml_predicted', 'direct'])  # Higher threshold for auto-verify
            )

            db.session.add(mapping)
            db.session.flush()

            # Log audit trail
            try:
                audit_ai_response = analysis_result if analysis_result else {
                    'suggestions': ai_suggestions,
                    'best_match': best_suggestion,
                    'source': 'ml_models' if use_ml and TRAINED_MODELS_AVAILABLE else 'gemini_ai'
                }

                AuditLogger.log_mapping_creation(
                    mapping_id=mapping.id,
                    user_id=current_user.id,
                    ai_response=audit_ai_response,
                    confidence_factors={
                        'overall_confidence': confidence_score,
                        'mapping_type': map_type,
                        'ml_used': use_ml and TRAINED_MODELS_AVAILABLE
                    },
                    suggested_alternatives=ai_suggestions[1:] if len(ai_suggestions) > 1 else []
                )
            except Exception as audit_error:
                print(f"Audit logging failed: {str(audit_error)}")

            # Create notification
            notification = Notification(
                user_id=current_user.id,
                title='Auto-Mapping Created',
                message=f'{"ML" if use_ml and TRAINED_MODELS_AVAILABLE else "AI"} created mapping: {tradmed_term.term_name} → {icd11_term.icd_code}',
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
                'confidence_score': confidence_score,
                'mapping_type': map_type,
                'is_verified': mapping.is_verified,
                'reasoning': reasoning,
                'prediction_source': 'ml_models' if use_ml and TRAINED_MODELS_AVAILABLE else 'gemini_ai',
                'all_suggestions': ai_suggestions[:5]  # Return top 5 for display
            }), 201
            
        elif mapping_type == 'icd11_to_tradmed':
            # ===== REVERSE MAPPING - ICD-11 to TRADMED (ML FIRST) =====
            icd11_term = ICD11Term.query.filter(
                or_(
                    ICD11Term.icd_code.ilike(f'%{term_name}%'),
                    ICD11Term.term_name.ilike(f'%{term_name}%')
                )
            ).first()
            
            if not icd11_term:
                return jsonify({
                    'success': False,
                    'message': f'ICD-11 term "{term_name}" not found in database'
                }), 404
            
            reverse_mappings = []
            reverse_result = None
            
            # Try ML first for speed
            if use_ml and TRAINED_MODELS_AVAILABLE:
                try:
                    print(f"🚀 Using ML reverse lookup (fast)...")
                    models_api = get_trained_models_api()
                    
                    ml_result = models_api.predict_tradmed(
                        icd_code=icd11_term.icd_code,
                        top_k=5,
                        system_filter=None
                    )
                    
                    if ml_result['status'] == 'success' and ml_result.get('results'):
                        # Convert ML results to expected format
                        for result in ml_result['results']:
                            reverse_mappings.append({
                                'tradmed_term': result['tradmed_term'],
                                'confidence': result['confidence'],
                                'reasoning': f"ML semantic match (confidence: {result['confidence']:.2%})",
                                'system': result.get('system', 'Unknown')
                            })
                        
                        print(f"✅ ML reverse lookup successful: {len(reverse_mappings)} matches")
                        reverse_result = {'source': 'ml_models', 'raw_result': ml_result}
                    else:
                        print(f"⚠️ ML reverse lookup failed, falling back to AI...")
                        use_ml = False
                        
                except Exception as ml_error:
                    print(f"⚠️ ML reverse lookup error: {str(ml_error)}, falling back to AI...")
                    use_ml = False
            
            # Fallback to AI if ML didn't work
            if not reverse_mappings:
                try:
                    print(f"🤖 Using AI for reverse mapping (slower)...")
                    gemini_api = GeminiAPI()
                    reverse_result = gemini_api.analyze_bidirectional_mapping(icd11_term, current_user)
                    
                    if not reverse_result.get('success'):
                        return jsonify({
                            'success': False,
                            'message': 'Both ML and AI failed to create reverse mapping'
                        }), 500
                    
                    reverse_mappings = reverse_result.get('reverse_mappings', [])
                except Exception as ai_error:
                    print(f"❌ AI reverse mapping also failed: {str(ai_error)}")
                    return jsonify({
                        'success': False,
                        'message': 'Reverse mapping failed. Please try again.'
                    }), 500
            
            if not reverse_mappings or len(reverse_mappings) == 0:
                return jsonify({
                    'success': False,
                    'message': 'Could not find suitable TRADMED mappings'
                }), 500
            
            best_reverse = reverse_mappings[0]
            tradmed_term_name = best_reverse.get('tradmed_term')
            
            # Find TRADMED term
            tradmed_term = TradmedTerm.query.filter(
                TradmedTerm.term_name.ilike(f'%{tradmed_term_name}%')
            ).first()
            
            if not tradmed_term:
                # If ML predicted a TRADMED term that's not in DB, try to create it (ML-assisted import)
                if use_ml and TRAINED_MODELS_AVAILABLE:
                    try:
                        import time

                        # Create a new TRADMED term entry using ML-provided metadata when available
                        new_term = TradmedTerm(
                            term_id=f"ml_{int(time.time())}_{uuid.uuid4().hex[:6]}",
                            term_name=tradmed_term_name,
                            term_type=best_reverse.get('match_type', 'disease') if isinstance(best_reverse, dict) else 'disease',
                            system=best_reverse.get('system', 'Unknown') if isinstance(best_reverse, dict) else 'Unknown',
                            description=best_reverse.get('description', '') if isinstance(best_reverse, dict) else '',
                            symptoms=best_reverse.get('symptoms', '') if isinstance(best_reverse, dict) else '',
                            treatments=best_reverse.get('herbs_remedies', '') if isinstance(best_reverse, dict) else ''
                        )

                        db.session.add(new_term)
                        db.session.flush()

                        tradmed_term = new_term
                        print(f"ℹ️ Created new TRADMED term from ML prediction: {tradmed_term.term_name} (id={tradmed_term.id})")

                    except Exception as create_err:
                        print(f"❌ Failed to create TRADMED term from ML prediction: {create_err}")
                        return jsonify({
                            'success': False,
                            'message': f'TRADMED term "{tradmed_term_name}" not found and could not be created from ML prediction'
                        }), 500
                else:
                    return jsonify({
                        'success': False,
                        'message': f'TRADMED term "{tradmed_term_name}" not found in database'
                    }), 404
            
            confidence_score = best_reverse.get('confidence', 0.75)
            reasoning = best_reverse.get('reasoning', 'Reverse mapping prediction')
            
            # Create the mapping
            mapping = Mapping(
                user_id=current_user.id,
                tradmed_term_id=tradmed_term.id,
                icd11_term_id=icd11_term.id,
                mapping_type='ml_reverse' if use_ml and TRAINED_MODELS_AVAILABLE else 'indirect',
                reasoning=reasoning,
                confidence_score=confidence_score,
                is_verified=(confidence_score >= 0.85)  # Higher threshold for reverse
            )
            
            db.session.add(mapping)
            db.session.flush()
            
            # Log audit trail
            try:
                AuditLogger.log_mapping_creation(
                    mapping_id=mapping.id,
                    user_id=current_user.id,
                    ai_response=reverse_result if reverse_result else {'reverse_mappings': reverse_mappings},
                    confidence_factors={
                        'overall_confidence': confidence_score,
                        'reverse_mapping': True,
                        'ml_used': use_ml and TRAINED_MODELS_AVAILABLE
                    },
                    suggested_alternatives=reverse_mappings[1:] if len(reverse_mappings) > 1 else []
                )
            except Exception as audit_error:
                print(f"Audit logging failed: {str(audit_error)}")
            
            # Create notification
            notification = Notification(
                user_id=current_user.id,
                title='Reverse Auto-Mapping Created',
                message=f'{"ML" if use_ml and TRAINED_MODELS_AVAILABLE else "AI"} created reverse mapping: {tradmed_term.term_name} → {icd11_term.icd_code}',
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
                'confidence_score': confidence_score,
                'mapping_type': 'ml_reverse' if use_ml and TRAINED_MODELS_AVAILABLE else 'indirect',
                'is_verified': mapping.is_verified,
                'reasoning': reasoning,
                'prediction_source': 'ml_models' if use_ml and TRAINED_MODELS_AVAILABLE else 'gemini_ai',
                'all_suggestions': reverse_mappings[:5]
            }), 201
        
        else:
            return jsonify({
                'success': False,
                'message': 'Invalid mapping type'
            }), 400
            
    except Exception as e:
        db.session.rollback()
        print(f"Auto-mapping error: {str(e)}")
        return jsonify({
            'success': False,
            'message': f'Auto-mapping failed: {str(e)}'
        }), 500

@mapping_bp.route('/create-from-chat', methods=['POST'])
@login_required
def create_from_chat():
    """Create mapping from AI chat suggestion"""
    try:
        data = request.get_json()
        icd_code = data.get('icd_code', '').strip()
        tradmed_term_name = data.get('tradmed_term', '').strip()
        confidence = float(data.get('confidence', 0.75))
        reasoning = data.get('reasoning', 'AI suggested from chat conversation')
        
        if not icd_code:
            return jsonify({
                'success': False,
                'message': 'ICD-11 code is required'
            }), 400
        
        if not tradmed_term_name:
            return jsonify({
                'success': False,
                'message': 'TRADMED term name is required'
            }), 400
        
        # Find or create TRADMED term
        tradmed_term = TradmedTerm.query.filter(
            TradmedTerm.term_name.ilike(f'%{tradmed_term_name}%')
        ).first()
        
        if not tradmed_term:
            return jsonify({
                'success': False,
                'message': f'TRADMED term "{tradmed_term_name}" not found. Please add it first.'
            }), 404
        
        # Find or create ICD-11 term
        icd11_term = ICD11Term.query.filter_by(icd_code=icd_code).first()
        
        if not icd11_term:
            # Try to get term name from data
            icd_term_name = data.get('icd_name', f'ICD {icd_code}')
            icd11_term = ICD11Term(
                icd_code=icd_code,
                term_name=icd_term_name,
                category='AI-suggested',
                description=f'Suggested from AI chat: {reasoning[:200]}'
            )
            db.session.add(icd11_term)
            db.session.flush()
        
        # Check if mapping already exists
        existing_mapping = Mapping.query.filter_by(
            tradmed_term_id=tradmed_term.id,
            icd11_term_id=icd11_term.id
        ).first()
        
        if existing_mapping:
            return jsonify({
                'success': False,
                'message': f'Mapping already exists between {tradmed_term.term_name} and {icd11_term.icd_code}'
            }), 409
        
        # Create mapping
        mapping = Mapping(
            user_id=current_user.id,
            tradmed_term_id=tradmed_term.id,
            icd11_term_id=icd11_term.id,
            mapping_type='suggested',
            reasoning=reasoning,
            confidence_score=confidence,
            is_verified=(confidence >= 0.75)
        )
        
        db.session.add(mapping)
        db.session.flush()
        
        # Log audit trail
        try:
            from app.utils.audit_logger import AuditLogger
            AuditLogger.log_mapping_creation(
                mapping_id=mapping.id,
                user_id=current_user.id,
                ai_response={'source': 'chat_suggestion', 'icd_code': icd_code},
                confidence_factors={'chat_suggested': True, 'confidence': confidence},
                suggested_alternatives=[]
            )
        except Exception as audit_error:
            print(f"Audit logging failed: {str(audit_error)}")
        
        # Create notification
        from app.models import Notification
        notification = Notification(
            user_id=current_user.id,
            title='Mapping Created from Chat',
            message=f'Created mapping: {tradmed_term.term_name} → {icd11_term.icd_code}',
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
            'message': 'Mapping created successfully from chat suggestion'
        }), 201
        
    except Exception as e:
        db.session.rollback()
        print(f"Create from chat error: {str(e)}")
        return jsonify({
            'success': False,
            'message': f'Failed to create mapping: {str(e)}'
        }), 500


# ============================================================================
# ML-POWERED MAPPING ROUTES - Using Trained Models
# ============================================================================

@mapping_bp.route('/ml-suggest', methods=['POST'])
@login_required
def ml_suggest_mapping():
    """
    ML-powered mapping suggestion using trained ensemble models
    Alternative to AI-suggest that uses trained ML models
    """
    if not TRAINED_MODELS_AVAILABLE:
        return jsonify({
            'success': False,
            'message': 'Trained models not available',
            'fallback_to_ai': True
        }), 503
    
    try:
        data = request.get_json()
        tradmed_term_id = data.get('tradmed_term_id')
        
        if not tradmed_term_id:
            return jsonify({
                'success': False,
                'message': 'TRADMED term ID is required'
            }), 400
        
        tradmed_term = TradmedTerm.query.get(tradmed_term_id)
        if not tradmed_term:
            return jsonify({
                'success': False,
                'message': 'TRADMED term not found'
            }), 404
        
        # Use trained models for prediction
        models_api = get_trained_models_api()
        result = models_api.predict_icd(
            tradmed_term=tradmed_term.term_name,
            symptoms=tradmed_term.symptoms or '',
            description=tradmed_term.description or '',
            top_k=5
        )
        
        if result['status'] == 'error':
            return jsonify({
                'success': False,
                'message': f"ML prediction failed: {result.get('message', 'Unknown error')}"
            }), 500
        
        return jsonify({
            'success': True,
            'suggestions': result.get('predictions', []),
            'tradmed_term': {
                'id': tradmed_term.id,
                'name': tradmed_term.term_name,
                'system': tradmed_term.system
            },
            'model_type': 'ensemble_ml'
        }), 200
        
    except Exception as e:
        print(f"ML suggestion error: {str(e)}")
        return jsonify({
            'success': False,
            'message': f'ML suggestion failed: {str(e)}',
            'fallback_to_ai': True
        }), 500


@mapping_bp.route('/ml-reverse-lookup-page')
@login_required
def ml_reverse_lookup_page():
    """ML-Powered Reverse Lookup Interface (alternative to AI-based)"""
    return render_template('mapping/reverse_lookup.html', ml_mode=True)


@mapping_bp.route('/ml-auto-map-page')
@login_required
def ml_auto_map_page():
    """ML-Powered Auto-Mapping Interface"""
    # Get all tradmed terms for dropdown
    tradmed_terms = TradmedTerm.query.all()
    return render_template('mapping/ml_auto_map.html', 
                         tradmed_terms=tradmed_terms,
                         ml_available=TRAINED_MODELS_AVAILABLE)


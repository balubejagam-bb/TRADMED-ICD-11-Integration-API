"""
FHIR Routes for TRADMED-ICD11 mapping export
Provides endpoints to export mappings as FHIR resources
"""

from flask import Blueprint, jsonify, request, send_file
from flask_login import login_required, current_user
from app.models import Mapping, TradmedTerm, ICD11Term
from app.utils.fhir_utils import FHIRUtils
import io
import json
from datetime import datetime

fhir_bp = Blueprint('fhir', __name__, url_prefix='/fhir')

@fhir_bp.route('/export/mapping/<int:mapping_id>', methods=['GET'])
@login_required
def export_mapping(mapping_id):
    """Export a single mapping as FHIR ConceptMap"""
    try:
        # Get mapping with related terms
        mapping = Mapping.query.get_or_404(mapping_id)
        
        # Check permissions
        if current_user.role not in ['admin', 'practitioner'] and mapping.created_by != current_user.id:
            return jsonify({'error': 'Unauthorized access'}), 403
        
        # Prepare mapping data for FHIR conversion
        mapping_data = {
            'mapping_id': mapping.id,
            'tradmed_term': mapping.tradmed_term.term_name,
            'icd11_code': mapping.icd11_term.icd_code,
            'icd11_name': mapping.icd11_term.term_name,
            'mapping_type': mapping.mapping_type,
            'confidence_score': mapping.confidence_score,
            'reasoning': mapping.reasoning or 'AI-generated mapping'
        }
        
        # Create FHIR ConceptMap
        concept_map = FHIRUtils.create_concept_map(mapping_data)
        
        # Validate FHIR resource
        validation = FHIRUtils.validate_fhir_resource(concept_map)
        if not validation['valid']:
            return jsonify({
                'error': 'FHIR validation failed',
                'validation_errors': validation['errors']
            }), 400
        
        return jsonify({
            'success': True,
            'fhir_resource': concept_map,
            'validation': validation
        })
        
    except Exception as e:
        return jsonify({'error': str(e)}), 500

@fhir_bp.route('/export/mappings', methods=['GET'])
@login_required
def export_mappings_bundle():
    """Export multiple mappings as FHIR Bundle"""
    try:
        # Get query parameters
        limit = min(int(request.args.get('limit', 50)), 100)  # Max 100 mappings
        verified_only = request.args.get('verified_only', 'false').lower() == 'true'
        
        # Build query
        query = Mapping.query.join(TradmedTerm).join(ICD11Term)
        
        if verified_only:
            query = query.filter(Mapping.is_verified == True)
        
        # Filter by user permissions
        if current_user.role not in ['admin', 'practitioner']:
            query = query.filter(Mapping.created_by == current_user.id)
        
        mappings = query.limit(limit).all()
        
        # Create FHIR resources
        concept_maps = []
        for mapping in mappings:
            mapping_data = {
                'mapping_id': mapping.id,
                'tradmed_term': mapping.tradmed_term.term_name,
                'icd11_code': mapping.icd11_term.icd_code,
                'icd11_name': mapping.icd11_term.term_name,
                'mapping_type': mapping.mapping_type,
                'confidence_score': mapping.confidence_score,
                'reasoning': mapping.reasoning or 'AI-generated mapping'
            }
            concept_map = FHIRUtils.create_concept_map(mapping_data)
            concept_maps.append(concept_map)
        
        # Create FHIR Bundle
        bundle = FHIRUtils.create_bundle(concept_maps, bundle_type='collection')
        
        # Validate bundle
        validation = FHIRUtils.validate_fhir_resource(bundle)
        
        return jsonify({
            'success': True,
            'fhir_bundle': bundle,
            'mapping_count': len(mappings),
            'validation': validation
        })
        
    except Exception as e:
        return jsonify({'error': str(e)}), 500

@fhir_bp.route('/export/download/<int:mapping_id>', methods=['GET'])
@login_required
def download_mapping_fhir(mapping_id):
    """Download mapping as FHIR JSON file"""
    try:
        # Get mapping
        mapping = Mapping.query.get_or_404(mapping_id)
        
        # Check permissions
        if current_user.role not in ['admin', 'practitioner'] and mapping.created_by != current_user.id:
            return jsonify({'error': 'Unauthorized access'}), 403
        
        # Create FHIR ConceptMap
        mapping_data = {
            'mapping_id': mapping.id,
            'tradmed_term': mapping.tradmed_term.term_name,
            'icd11_code': mapping.icd11_term.icd_code,
            'icd11_name': mapping.icd11_term.term_name,
            'mapping_type': mapping.mapping_type,
            'confidence_score': mapping.confidence_score,
            'reasoning': mapping.reasoning or 'AI-generated mapping'
        }
        
        concept_map = FHIRUtils.create_concept_map(mapping_data)
        
        # Create file-like object
        fhir_json = FHIRUtils.export_to_json(concept_map, pretty=True)
        file_obj = io.StringIO(fhir_json)
        
        # Create filename
        tradmed_safe = mapping.tradmed_term.term_name.replace(' ', '_').lower()
        filename = f"fhir_mapping_{tradmed_safe}_{mapping.id}.json"
        
        return send_file(
            io.BytesIO(fhir_json.encode('utf-8')),
            as_attachment=True,
            download_name=filename,
            mimetype='application/json'
        )
        
    except Exception as e:
        return jsonify({'error': str(e)}), 500

@fhir_bp.route('/codesystems', methods=['GET'])
@login_required
def get_code_systems():
    """Get FHIR CodeSystem resources for TRADMED and ICD-11"""
    try:
        tradmed_cs = FHIRUtils.create_code_system("tradmed")
        icd11_cs = FHIRUtils.create_code_system("icd11")
        
        return jsonify({
            'success': True,
            'code_systems': {
                'tradmed': tradmed_cs,
                'icd11': icd11_cs
            }
        })
        
    except Exception as e:
        return jsonify({'error': str(e)}), 500

@fhir_bp.route('/valuesets', methods=['GET'])
@login_required
def get_value_sets():
    """Get FHIR ValueSet resources"""
    try:
        system_type = request.args.get('system', 'tradmed')
        
        # Get sample concepts (in production, these would come from database)
        sample_concepts = []
        if system_type == 'tradmed':
            sample_concepts = [
                {'code': 'jwara', 'display': 'Jwara (Fever)'},
                {'code': 'kasa', 'display': 'Kasa (Cough)'},
                {'code': 'prameha', 'display': 'Prameha (Diabetes)'}
            ]
        
        value_set = FHIRUtils.create_value_set(system_type, sample_concepts)
        
        return jsonify({
            'success': True,
            'value_set': value_set
        })
        
    except Exception as e:
        return jsonify({'error': str(e)}), 500

@fhir_bp.route('/structure-definitions', methods=['GET'])
@login_required
def get_structure_definitions():
    """Get FHIR StructureDefinition for extensions"""
    try:
        confidence_ext = FHIRUtils.create_structure_definition()
        
        return jsonify({
            'success': True,
            'structure_definitions': {
                'mapping_confidence': confidence_ext
            }
        })
        
    except Exception as e:
        return jsonify({'error': str(e)}), 500

@fhir_bp.route('/validate', methods=['POST'])
@login_required
def validate_fhir_resource():
    """Validate a FHIR resource"""
    try:
        if not request.is_json:
            return jsonify({'error': 'Request must be JSON'}), 400
        
        fhir_resource = request.get_json()
        validation = FHIRUtils.validate_fhir_resource(fhir_resource)
        
        return jsonify({
            'success': True,
            'validation': validation
        })
        
    except Exception as e:
        return jsonify({'error': str(e)}), 500

# Register error handlers
@fhir_bp.errorhandler(404)
def not_found(error):
    return jsonify({'error': 'FHIR resource not found'}), 404

@fhir_bp.errorhandler(500)
def internal_error(error):
    return jsonify({'error': 'Internal server error in FHIR module'}), 500
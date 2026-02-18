"""
Ontology and Knowledge Graph API Routes
Provides REST endpoints for managing and querying the medical ontology
"""

from flask import Blueprint, request, jsonify, current_app
from flask_login import login_required, current_user
from app.utils.ontology import get_ontology_manager, RelationshipType
import logging

logger = logging.getLogger(__name__)

ontology_bp = Blueprint('ontology', __name__)

@ontology_bp.route('/concepts', methods=['GET'])
@login_required
def get_concepts():
    """Get all concepts or search concepts"""
    try:
        ontology_manager = get_ontology_manager()
        if not ontology_manager:
            return jsonify({'error': 'Ontology system not initialized'}), 500
        
        # Get query parameters
        query = request.args.get('q', '')
        system = request.args.get('system')  # 'tradmed' or 'icd11'
        concept_type = request.args.get('type')
        limit = int(request.args.get('limit', 50))
        
        if query:
            # Search concepts
            concepts = ontology_manager.knowledge_graph.search_concepts(
                query, system=system, concept_type=concept_type
            )
        else:
            # Get all concepts (limited)
            all_concepts = list(ontology_manager.knowledge_graph.nodes.values())
            
            # Apply filters
            if system:
                all_concepts = [c for c in all_concepts if c.system == system]
            if concept_type:
                all_concepts = [c for c in all_concepts if c.concept_type == concept_type]
            
            concepts = all_concepts[:limit]
        
        # Convert to serializable format
        concepts_data = []
        for concept in concepts:
            concepts_data.append({
                'id': concept.id,
                'name': concept.name,
                'system': concept.system,
                'concept_type': concept.concept_type,
                'description': concept.description,
                'synonyms': concept.synonyms,
                'metadata': concept.metadata,
                'created_at': concept.created_at
            })
        
        return jsonify({
            'concepts': concepts_data,
            'total': len(concepts_data),
            'query': query,
            'filters': {
                'system': system,
                'type': concept_type
            }
        })
        
    except Exception as e:
        logger.error(f"❌ Failed to get concepts: {e}")
        return jsonify({'error': str(e)}), 500

@ontology_bp.route('/concepts/<concept_id>', methods=['GET'])
@login_required
def get_concept_details(concept_id):
    """Get detailed information about a specific concept"""
    try:
        ontology_manager = get_ontology_manager()
        if not ontology_manager:
            return jsonify({'error': 'Ontology system not initialized'}), 500
        
        # Get concept context
        context = ontology_manager.get_concept_context(concept_id)
        
        if not context:
            return jsonify({'error': 'Concept not found'}), 404
        
        # Convert to serializable format
        concept_data = {
            'id': context['concept'].id,
            'name': context['concept'].name,
            'system': context['concept'].system,
            'concept_type': context['concept'].concept_type,
            'description': context['concept'].description,
            'synonyms': context['concept'].synonyms,
            'metadata': context['concept'].metadata,
            'created_at': context['concept'].created_at
        }
        
        # Process relationships
        relationships_data = {}
        for rel_type, neighbors in context['direct_relationships'].items():
            relationships_data[rel_type] = []
            for neighbor in neighbors:
                relationships_data[rel_type].append({
                    'concept': {
                        'id': neighbor['concept'].id,
                        'name': neighbor['concept'].name,
                        'system': neighbor['concept'].system,
                        'concept_type': neighbor['concept'].concept_type
                    },
                    'confidence': neighbor['relationship'].confidence,
                    'direction': neighbor['direction'],
                    'source': neighbor['relationship'].source,
                    'created_at': neighbor['relationship'].created_at
                })
        
        # Process cross-system paths
        cross_system_data = []
        for path_info in context['cross_system_paths']:
            cross_system_data.append({
                'target': {
                    'id': path_info['target'].id,
                    'name': path_info['target'].name,
                    'system': path_info['target'].system
                },
                'path_length': path_info['path_length'],
                'path': path_info['path']
            })
        
        return jsonify({
            'concept': concept_data,
            'relationships': relationships_data,
            'cross_system_paths': cross_system_data,
            'statistics': context['statistics']
        })
        
    except Exception as e:
        logger.error(f"❌ Failed to get concept details: {e}")
        return jsonify({'error': str(e)}), 500

@ontology_bp.route('/relationships', methods=['POST'])
@login_required
def create_relationship():
    """Create a new relationship between concepts"""
    try:
        if not current_user.role in ['admin', 'expert']:
            return jsonify({'error': 'Insufficient permissions'}), 403
        
        ontology_manager = get_ontology_manager()
        if not ontology_manager:
            return jsonify({'error': 'Ontology system not initialized'}), 500
        
        data = request.get_json()
        
        # Validate required fields
        required_fields = ['source_id', 'target_id', 'relationship_type', 'confidence']
        for field in required_fields:
            if field not in data:
                return jsonify({'error': f'Missing required field: {field}'}), 400
        
        # Validate relationship type
        try:
            rel_type = RelationshipType(data['relationship_type'])
        except ValueError:
            return jsonify({'error': 'Invalid relationship type'}), 400
        
        # Create relationship
        from app.utils.ontology import RelationshipEdge
        
        relationship = RelationshipEdge(
            source_id=data['source_id'],
            target_id=data['target_id'],
            relationship_type=rel_type,
            confidence=float(data['confidence']),
            source='user',
            metadata={
                'created_by': current_user.username,
                'notes': data.get('notes', '')
            }
        )
        
        success = ontology_manager.knowledge_graph.add_relationship(relationship)
        
        if success:
            # Save to persistent storage
            ontology_manager.knowledge_graph.save_to_storage()
            
            return jsonify({
                'success': True,
                'message': 'Relationship created successfully',
                'relationship': {
                    'source_id': relationship.source_id,
                    'target_id': relationship.target_id,
                    'relationship_type': relationship.relationship_type.value,
                    'confidence': relationship.confidence,
                    'created_at': relationship.created_at
                }
            })
        else:
            return jsonify({'error': 'Failed to create relationship'}), 500
        
    except Exception as e:
        logger.error(f"❌ Failed to create relationship: {e}")
        return jsonify({'error': str(e)}), 500

@ontology_bp.route('/taxonomy', methods=['GET'])
@login_required
def get_taxonomy():
    """Get hierarchical taxonomy for a medical system"""
    try:
        ontology_manager = get_ontology_manager()
        if not ontology_manager:
            return jsonify({'error': 'Ontology system not initialized'}), 500
        
        system = request.args.get('system')
        if not system:
            return jsonify({'error': 'System parameter required'}), 400
        
        if system not in ['tradmed', 'icd11']:
            return jsonify({'error': 'Invalid system. Must be tradmed or icd11'}), 400
        
        # Get taxonomy hierarchy
        hierarchy = ontology_manager.knowledge_graph.get_taxonomy_hierarchy(system)
        
        return jsonify({
            'system': system,
            'hierarchy': hierarchy,
            'timestamp': ontology_manager.knowledge_graph.get_statistics()
        })
        
    except Exception as e:
        logger.error(f"❌ Failed to get taxonomy: {e}")
        return jsonify({'error': str(e)}), 500

@ontology_bp.route('/statistics', methods=['GET'])
@login_required
def get_statistics():
    """Get knowledge graph statistics"""
    try:
        ontology_manager = get_ontology_manager()
        if not ontology_manager:
            return jsonify({'error': 'Ontology system not initialized'}), 500
        
        stats = ontology_manager.knowledge_graph.get_statistics()
        
        return jsonify({
            'statistics': stats,
            'timestamp': ontology_manager.knowledge_graph.get_statistics()
        })
        
    except Exception as e:
        logger.error(f"❌ Failed to get statistics: {e}")
        return jsonify({'error': str(e)}), 500

@ontology_bp.route('/populate', methods=['POST'])
@login_required
def populate_from_database():
    """Populate knowledge graph from database (admin only)"""
    try:
        if current_user.role != 'admin':
            return jsonify({'error': 'Admin access required'}), 403
        
        ontology_manager = get_ontology_manager()
        if not ontology_manager:
            return jsonify({'error': 'Ontology system not initialized'}), 500
        
        # Populate from database
        ontology_manager.populate_from_database()
        
        # Get updated statistics
        stats = ontology_manager.knowledge_graph.get_statistics()
        
        return jsonify({
            'success': True,
            'message': 'Knowledge graph populated from database',
            'statistics': stats
        })
        
    except Exception as e:
        logger.error(f"❌ Failed to populate knowledge graph: {e}")
        return jsonify({'error': str(e)}), 500

@ontology_bp.route('/search_paths', methods=['GET'])
@login_required
def search_paths():
    """Find paths between concepts"""
    try:
        ontology_manager = get_ontology_manager()
        if not ontology_manager:
            return jsonify({'error': 'Ontology system not initialized'}), 500
        
        source_id = request.args.get('source')
        target_id = request.args.get('target')
        max_depth = int(request.args.get('max_depth', 5))
        
        if not source_id or not target_id:
            return jsonify({'error': 'Source and target parameters required'}), 400
        
        # Find path
        path = ontology_manager.knowledge_graph.find_path(source_id, target_id, max_depth)
        
        if path:
            # Get concept details for each step in the path
            path_details = []
            for concept_id in path:
                concept = ontology_manager.knowledge_graph.get_concept(concept_id)
                if concept:
                    path_details.append({
                        'id': concept.id,
                        'name': concept.name,
                        'system': concept.system,
                        'concept_type': concept.concept_type
                    })
            
            return jsonify({
                'path_found': True,
                'path': path,
                'path_details': path_details,
                'path_length': len(path) - 1
            })
        else:
            return jsonify({
                'path_found': False,
                'message': f'No path found between {source_id} and {target_id} within {max_depth} steps'
            })
        
    except Exception as e:
        logger.error(f"❌ Failed to search paths: {e}")
        return jsonify({'error': str(e)}), 500

@ontology_bp.route('/export', methods=['GET'])
@login_required
def export_knowledge_graph():
    """Export knowledge graph data"""
    try:
        ontology_manager = get_ontology_manager()
        if not ontology_manager:
            return jsonify({'error': 'Ontology system not initialized'}), 500
        
        export_format = request.args.get('format', 'json')
        
        if export_format == 'json':
            # Export as JSON
            export_data = {
                'metadata': {
                    'exported_at': ontology_manager.knowledge_graph.get_statistics(),
                    'statistics': ontology_manager.knowledge_graph.get_statistics()
                },
                'concepts': {},
                'relationships': []
            }
            
            # Export concepts
            for concept_id, concept in ontology_manager.knowledge_graph.nodes.items():
                export_data['concepts'][concept_id] = {
                    'id': concept.id,
                    'name': concept.name,
                    'system': concept.system,
                    'concept_type': concept.concept_type,
                    'description': concept.description,
                    'synonyms': concept.synonyms,
                    'metadata': concept.metadata,
                    'created_at': concept.created_at
                }
            
            # Export relationships
            for relationship in ontology_manager.knowledge_graph.edges:
                export_data['relationships'].append({
                    'source_id': relationship.source_id,
                    'target_id': relationship.target_id,
                    'relationship_type': relationship.relationship_type.value,
                    'confidence': relationship.confidence,
                    'source': relationship.source,
                    'metadata': relationship.metadata,
                    'created_at': relationship.created_at
                })
            
            return jsonify(export_data)
        
        else:
            return jsonify({'error': 'Unsupported export format'}), 400
        
    except Exception as e:
        logger.error(f"❌ Failed to export knowledge graph: {e}")
        return jsonify({'error': str(e)}), 500
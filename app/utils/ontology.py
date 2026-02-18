"""
Knowledge Graph and Ontology Management for TRADMED-ICD11 Integration
Provides structured relationship management, taxonomy handling, and ontology services
"""

import json
import logging
from typing import Dict, List, Any, Optional, Set, Tuple
from datetime import datetime
from dataclasses import dataclass, asdict
from enum import Enum

logger = logging.getLogger(__name__)

class RelationshipType(Enum):
    """Types of relationships between medical concepts"""
    IS_A = "is_a"                    # Hierarchical relationship (child -> parent)
    PART_OF = "part_of"              # Component relationship
    RELATED_TO = "related_to"        # General association
    EQUIVALENT_TO = "equivalent_to"   # Mapping equivalence
    SIMILAR_TO = "similar_to"        # Semantic similarity
    CONTRAINDICATED = "contraindicated" # Medical contraindication
    TREATS = "treats"                # Treatment relationship
    CAUSES = "causes"                # Causation relationship
    SYMPTOM_OF = "symptom_of"        # Symptom-disease relationship

@dataclass
class ConceptNode:
    """Represents a medical concept in the knowledge graph"""
    id: str
    name: str
    system: str  # 'tradmed' or 'icd11'
    concept_type: str  # 'disease', 'symptom', 'treatment', etc.
    description: str = ""
    synonyms: List[str] = None
    metadata: Dict[str, Any] = None
    created_at: str = None
    
    def __post_init__(self):
        if self.synonyms is None:
            self.synonyms = []
        if self.metadata is None:
            self.metadata = {}
        if self.created_at is None:
            self.created_at = datetime.utcnow().isoformat()

@dataclass
class RelationshipEdge:
    """Represents a relationship between two concepts"""
    source_id: str
    target_id: str
    relationship_type: RelationshipType
    confidence: float
    source: str = "system"  # 'system', 'ai', 'expert', 'user'
    metadata: Dict[str, Any] = None
    created_at: str = None
    
    def __post_init__(self):
        if self.metadata is None:
            self.metadata = {}
        if self.created_at is None:
            self.created_at = datetime.utcnow().isoformat()

class KnowledgeGraph:
    """In-memory knowledge graph with persistence capabilities"""
    
    def __init__(self, storage_path: str = "data/knowledge_graph.json"):
        self.storage_path = storage_path
        self.nodes: Dict[str, ConceptNode] = {}
        self.edges: List[RelationshipEdge] = []
        self.adjacency_list: Dict[str, List[RelationshipEdge]] = {}
        
        # Load existing graph
        self._load_from_storage()
    
    def add_concept(self, concept: ConceptNode) -> bool:
        """Add a concept node to the graph"""
        try:
            if concept.id in self.nodes:
                logger.warning(f"⚠️ Concept {concept.id} already exists, updating...")
            
            self.nodes[concept.id] = concept
            
            # Initialize adjacency list entry
            if concept.id not in self.adjacency_list:
                self.adjacency_list[concept.id] = []
            
            logger.info(f"📦 Added concept: {concept.name} ({concept.id})")
            return True
            
        except Exception as e:
            logger.error(f"❌ Failed to add concept {concept.id}: {e}")
            return False
    
    def add_relationship(self, relationship: RelationshipEdge) -> bool:
        """Add a relationship between concepts"""
        try:
            # Validate that both concepts exist
            if relationship.source_id not in self.nodes:
                logger.error(f"❌ Source concept {relationship.source_id} not found")
                return False
            
            if relationship.target_id not in self.nodes:
                logger.error(f"❌ Target concept {relationship.target_id} not found")
                return False
            
            # Add edge
            self.edges.append(relationship)
            
            # Update adjacency list
            if relationship.source_id not in self.adjacency_list:
                self.adjacency_list[relationship.source_id] = []
            
            self.adjacency_list[relationship.source_id].append(relationship)
            
            logger.info(f"🔗 Added relationship: {relationship.source_id} --[{relationship.relationship_type.value}]--> {relationship.target_id}")
            return True
            
        except Exception as e:
            logger.error(f"❌ Failed to add relationship: {e}")
            return False
    
    def get_concept(self, concept_id: str) -> Optional[ConceptNode]:
        """Get a concept by ID"""
        return self.nodes.get(concept_id)
    
    def search_concepts(self, query: str, system: Optional[str] = None, 
                       concept_type: Optional[str] = None) -> List[ConceptNode]:
        """Search concepts by name, synonyms, or description"""
        query_lower = query.lower()
        results = []
        
        for concept in self.nodes.values():
            # Filter by system if specified
            if system and concept.system != system:
                continue
            
            # Filter by concept type if specified
            if concept_type and concept.concept_type != concept_type:
                continue
            
            # Search in name, description, and synonyms
            if (query_lower in concept.name.lower() or
                query_lower in concept.description.lower() or
                any(query_lower in synonym.lower() for synonym in concept.synonyms)):
                results.append(concept)
        
        return results
    
    def get_relationships(self, concept_id: str, 
                         relationship_type: Optional[RelationshipType] = None) -> List[RelationshipEdge]:
        """Get all relationships for a concept"""
        relationships = self.adjacency_list.get(concept_id, [])
        
        if relationship_type:
            relationships = [r for r in relationships if r.relationship_type == relationship_type]
        
        return relationships
    
    def find_path(self, source_id: str, target_id: str, 
                  max_depth: int = 5) -> Optional[List[str]]:
        """Find path between two concepts using BFS"""
        if source_id not in self.nodes or target_id not in self.nodes:
            return None
        
        if source_id == target_id:
            return [source_id]
        
        from collections import deque
        
        queue = deque([(source_id, [source_id])])
        visited = {source_id}
        
        while queue:
            current, path = queue.popleft()
            
            if len(path) > max_depth:
                continue
            
            # Explore neighbors
            for edge in self.adjacency_list.get(current, []):
                neighbor = edge.target_id
                
                if neighbor == target_id:
                    return path + [neighbor]
                
                if neighbor not in visited:
                    visited.add(neighbor)
                    queue.append((neighbor, path + [neighbor]))
        
        return None
    
    def get_taxonomy_hierarchy(self, system: str) -> Dict[str, Any]:
        """Get hierarchical structure for a medical system"""
        hierarchy = {}
        
        # Find root concepts (concepts with no incoming IS_A relationships)
        root_concepts = []
        
        # Build set of concepts that are targets of IS_A relationships
        is_a_targets = set()
        for edge in self.edges:
            if edge.relationship_type == RelationshipType.IS_A:
                is_a_targets.add(edge.target_id)
        
        # Root concepts are those not targeted by IS_A relationships
        for concept_id, concept in self.nodes.items():
            if concept.system == system and concept_id not in is_a_targets:
                root_concepts.append(concept_id)
        
        # Build hierarchy recursively
        def build_subtree(concept_id: str) -> Dict[str, Any]:
            concept = self.nodes[concept_id]
            
            # Find children (concepts that have IS_A relationship to this concept)
            children = []
            for edge in self.edges:
                if (edge.target_id == concept_id and 
                    edge.relationship_type == RelationshipType.IS_A):
                    children.append(build_subtree(edge.source_id))
            
            return {
                'id': concept_id,
                'name': concept.name,
                'type': concept.concept_type,
                'children': children
            }
        
        hierarchy[system] = [build_subtree(root_id) for root_id in root_concepts]
        
        return hierarchy
    
    def get_concept_neighbors(self, concept_id: str, 
                            relationship_types: List[RelationshipType] = None) -> List[Dict[str, Any]]:
        """Get neighboring concepts with relationship information"""
        neighbors = []
        
        if concept_id not in self.adjacency_list:
            return neighbors
        
        for edge in self.adjacency_list[concept_id]:
            if relationship_types and edge.relationship_type not in relationship_types:
                continue
            
            target_concept = self.nodes.get(edge.target_id)
            if target_concept:
                neighbors.append({
                    'concept': target_concept,
                    'relationship': edge,
                    'direction': 'outgoing'
                })
        
        # Also check for incoming relationships
        for edge in self.edges:
            if edge.target_id == concept_id:
                if relationship_types and edge.relationship_type not in relationship_types:
                    continue
                
                source_concept = self.nodes.get(edge.source_id)
                if source_concept:
                    neighbors.append({
                        'concept': source_concept,
                        'relationship': edge,
                        'direction': 'incoming'
                    })
        
        return neighbors
    
    def get_statistics(self) -> Dict[str, Any]:
        """Get knowledge graph statistics"""
        systems = {}
        concept_types = {}
        relationship_counts = {}
        
        for concept in self.nodes.values():
            systems[concept.system] = systems.get(concept.system, 0) + 1
            concept_types[concept.concept_type] = concept_types.get(concept.concept_type, 0) + 1
        
        for edge in self.edges:
            rel_type = edge.relationship_type.value
            relationship_counts[rel_type] = relationship_counts.get(rel_type, 0) + 1
        
        return {
            'total_concepts': len(self.nodes),
            'total_relationships': len(self.edges),
            'systems': systems,
            'concept_types': concept_types,
            'relationship_types': relationship_counts,
            'average_connections': len(self.edges) / len(self.nodes) if self.nodes else 0
        }
    
    def save_to_storage(self) -> bool:
        """Save knowledge graph to persistent storage"""
        try:
            import os
            os.makedirs(os.path.dirname(self.storage_path), exist_ok=True)
            
            # Convert to serializable format
            data = {
                'nodes': {
                    node_id: asdict(node) for node_id, node in self.nodes.items()
                },
                'edges': [
                    {
                        **asdict(edge),
                        'relationship_type': edge.relationship_type.value
                    }
                    for edge in self.edges
                ],
                'saved_at': datetime.utcnow().isoformat()
            }
            
            with open(self.storage_path, 'w', encoding='utf-8') as f:
                json.dump(data, f, indent=2, ensure_ascii=False)
            
            logger.info(f"💾 Knowledge graph saved to {self.storage_path}")
            return True
            
        except Exception as e:
            logger.error(f"❌ Failed to save knowledge graph: {e}")
            return False
    
    def _load_from_storage(self) -> bool:
        """Load knowledge graph from persistent storage"""
        try:
            import os
            if not os.path.exists(self.storage_path):
                logger.info(f"📝 No existing knowledge graph found at {self.storage_path}")
                return False
            
            with open(self.storage_path, 'r', encoding='utf-8') as f:
                data = json.load(f)
            
            # Load nodes
            for node_id, node_data in data.get('nodes', {}).items():
                concept = ConceptNode(**node_data)
                self.nodes[node_id] = concept
            
            # Load edges
            for edge_data in data.get('edges', []):
                edge_data['relationship_type'] = RelationshipType(edge_data['relationship_type'])
                edge = RelationshipEdge(**edge_data)
                self.edges.append(edge)
                
                # Rebuild adjacency list
                if edge.source_id not in self.adjacency_list:
                    self.adjacency_list[edge.source_id] = []
                self.adjacency_list[edge.source_id].append(edge)
            
            logger.info(f"📚 Loaded knowledge graph: {len(self.nodes)} concepts, {len(self.edges)} relationships")
            return True
            
        except Exception as e:
            logger.error(f"❌ Failed to load knowledge graph: {e}")
            return False

class OntologyManager:
    """High-level ontology management and services"""
    
    def __init__(self):
        self.knowledge_graph = KnowledgeGraph()
        self._initialize_base_ontology()
    
    def _initialize_base_ontology(self):
        """Initialize base ontology structure"""
        try:
            # Create root concepts for both systems
            tradmed_root = ConceptNode(
                id="tradmed_root",
                name="Traditional Medicine Root",
                system="tradmed",
                concept_type="root",
                description="Root concept for traditional medicine taxonomy"
            )
            
            icd11_root = ConceptNode(
                id="icd11_root",
                name="ICD-11 Root",
                system="icd11",
                concept_type="root",
                description="Root concept for ICD-11 classification"
            )
            
            self.knowledge_graph.add_concept(tradmed_root)
            self.knowledge_graph.add_concept(icd11_root)
            
            logger.info("🌳 Base ontology structure initialized")
            
        except Exception as e:
            logger.error(f"❌ Failed to initialize base ontology: {e}")
    
    def populate_from_database(self):
        """Populate knowledge graph from database models"""
        try:
            from app.models import TradmedTerm, ICD11Term, Mapping
            
            # Add TRADMED concepts
            tradmed_terms = TradmedTerm.query.all()
            for term in tradmed_terms:
                concept = ConceptNode(
                    id=f"tradmed_{term.id}",
                    name=term.term_name,
                    system="tradmed",
                    concept_type=term.term_type or "general",
                    description=term.description or "",
                    synonyms=term.symptoms.split(',') if term.symptoms else [],
                    metadata={
                        'db_id': term.id,
                        'system_name': term.system
                    }
                )
                self.knowledge_graph.add_concept(concept)
                
                # Add IS_A relationship to root
                if concept.id != "tradmed_root":
                    root_relationship = RelationshipEdge(
                        source_id=concept.id,
                        target_id="tradmed_root",
                        relationship_type=RelationshipType.IS_A,
                        confidence=1.0,
                        source="system"
                    )
                    self.knowledge_graph.add_relationship(root_relationship)
            
            # Add ICD-11 concepts
            icd11_terms = ICD11Term.query.all()
            for term in icd11_terms:
                concept = ConceptNode(
                    id=f"icd11_{term.id}",
                    name=term.term_name,
                    system="icd11",
                    concept_type=term.category or "general",
                    description=term.description or "",
                    synonyms=term.symptoms.split(',') if term.symptoms else [],
                    metadata={
                        'db_id': term.id,
                        'icd_code': term.icd_code
                    }
                )
                self.knowledge_graph.add_concept(concept)
                
                # Add IS_A relationship to root
                if concept.id != "icd11_root":
                    root_relationship = RelationshipEdge(
                        source_id=concept.id,
                        target_id="icd11_root",
                        relationship_type=RelationshipType.IS_A,
                        confidence=1.0,
                        source="system"
                    )
                    self.knowledge_graph.add_relationship(root_relationship)
            
            # Add mapping relationships
            mappings = Mapping.query.all()
            for mapping in mappings:
                mapping_relationship = RelationshipEdge(
                    source_id=f"tradmed_{mapping.tradmed_term_id}",
                    target_id=f"icd11_{mapping.icd11_term_id}",
                    relationship_type=RelationshipType.EQUIVALENT_TO,
                    confidence=mapping.confidence_score or 0.5,
                    source="system",
                    metadata={
                        'mapping_id': mapping.id,
                        'mapping_type': mapping.mapping_type
                    }
                )
                self.knowledge_graph.add_relationship(mapping_relationship)
            
            # Save updated graph
            self.knowledge_graph.save_to_storage()
            
            logger.info(f"🔄 Populated knowledge graph from database: {len(self.knowledge_graph.nodes)} concepts")
            
        except Exception as e:
            logger.error(f"❌ Failed to populate knowledge graph from database: {e}")
    
    def suggest_new_relationships(self, concept_id: str) -> List[Dict[str, Any]]:
        """Suggest new relationships for a concept using various heuristics"""
        suggestions = []
        
        concept = self.knowledge_graph.get_concept(concept_id)
        if not concept:
            return suggestions
        
        # Find concepts with similar names
        similar_concepts = self.knowledge_graph.search_concepts(concept.name)
        
        for similar_concept in similar_concepts:
            if similar_concept.id != concept_id:
                # Calculate similarity score (simple word overlap)
                name_words = set(concept.name.lower().split())
                similar_words = set(similar_concept.name.lower().split())
                
                overlap = len(name_words.intersection(similar_words))
                union = len(name_words.union(similar_words))
                similarity = overlap / union if union > 0 else 0
                
                if similarity > 0.3:  # Threshold for relevance
                    suggestions.append({
                        'target_concept': similar_concept,
                        'suggested_relationship': RelationshipType.SIMILAR_TO,
                        'confidence': similarity,
                        'reasoning': f'Name similarity: {similarity:.2f}'
                    })
        
        return suggestions
    
    def get_concept_context(self, concept_id: str) -> Dict[str, Any]:
        """Get rich context information for a concept"""
        concept = self.knowledge_graph.get_concept(concept_id)
        if not concept:
            return {}
        
        # Get relationships
        relationships = self.knowledge_graph.get_concept_neighbors(concept_id)
        
        # Group relationships by type
        relationship_groups = {}
        for neighbor in relationships:
            rel_type = neighbor['relationship']['relationship_type'].value
            if rel_type not in relationship_groups:
                relationship_groups[rel_type] = []
            relationship_groups[rel_type].append(neighbor)
        
        # Find potential paths to other systems
        cross_system_paths = []
        if concept.system == "tradmed":
            # Find ICD-11 concepts
            icd11_concepts = [c for c in self.knowledge_graph.nodes.values() if c.system == "icd11"]
            for icd_concept in icd11_concepts[:5]:  # Limit to 5 for performance
                path = self.knowledge_graph.find_path(concept_id, icd_concept.id)
                if path:
                    cross_system_paths.append({
                        'target': icd_concept,
                        'path': path,
                        'path_length': len(path) - 1
                    })
        
        return {
            'concept': concept,
            'direct_relationships': relationship_groups,
            'cross_system_paths': cross_system_paths,
            'suggested_relationships': self.suggest_new_relationships(concept_id),
            'statistics': {
                'total_connections': len(relationships),
                'outgoing_connections': len([r for r in relationships if r['direction'] == 'outgoing']),
                'incoming_connections': len([r for r in relationships if r['direction'] == 'incoming'])
            }
        }

# Global instance
ontology_manager = None

def initialize_ontology():
    """Initialize the ontology system"""
    global ontology_manager
    try:
        ontology_manager = OntologyManager()
        logger.info("🧠 Ontology system initialized")
        return ontology_manager
    except Exception as e:
        logger.error(f"❌ Failed to initialize ontology system: {e}")
        return None

def get_ontology_manager() -> Optional[OntologyManager]:
    """Get the global ontology manager instance"""
    return ontology_manager
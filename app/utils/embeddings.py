"""
Embeddings and Semantic Search utilities for TRADMED-ICD11 mapping
Provides vector embeddings for terms and semantic similarity search
"""

import os
import json
import numpy as np
import pickle
from typing import List, Dict, Any, Optional, Tuple
from datetime import datetime
from sklearn.feature_extraction.text import TfidfVectorizer
from sklearn.metrics.pairwise import cosine_similarity
import logging

logger = logging.getLogger(__name__)

class EmbeddingsEngine:
    """Handles embeddings generation and semantic search for medical terms"""
    
    def __init__(self, embeddings_dir: str = "data/embeddings"):
        self.embeddings_dir = embeddings_dir
        self.vectorizer = None
        self.term_embeddings = {}
        self.term_metadata = {}
        self.index_built = False
        
        # Ensure embeddings directory exists
        os.makedirs(embeddings_dir, exist_ok=True)
        
        # File paths for persistence
        self.vectorizer_path = os.path.join(embeddings_dir, "vectorizer.pkl")
        self.embeddings_path = os.path.join(embeddings_dir, "embeddings.pkl")
        self.metadata_path = os.path.join(embeddings_dir, "metadata.json")
        
    def build_index(self, terms_data: List[Dict[str, Any]], force_rebuild: bool = False):
        """Build or load embeddings index from term data"""
        
        if self.index_built and not force_rebuild:
            logger.info("📊 Embeddings index already loaded")
            return
        
        # Try to load existing index
        if not force_rebuild and self._load_existing_index():
            logger.info("✅ Loaded existing embeddings index")
            return
        
        logger.info(f"🔨 Building new embeddings index from {len(terms_data)} terms...")
        
        # Prepare text data for vectorization
        texts = []
        metadata = []
        
        for term_data in terms_data:
            # Combine term name, description, and system for better embeddings
            text_parts = [
                term_data.get('term_name', ''),
                term_data.get('description', ''),
                term_data.get('system', ''),
                term_data.get('synonyms', ''),
                term_data.get('category', '')
            ]
            
            combined_text = ' '.join(filter(None, text_parts))
            texts.append(combined_text)
            
            # Store metadata
            metadata.append({
                'term_id': term_data.get('id'),
                'term_name': term_data.get('term_name'),
                'system': term_data.get('system', 'unknown'),
                'category': term_data.get('category', 'general'),
                'icd_code': term_data.get('icd_code'),
                'original_data': term_data
            })
        
        # Create TF-IDF vectorizer with medical-specific settings
        self.vectorizer = TfidfVectorizer(
            max_features=5000,
            stop_words='english',
            ngram_range=(1, 3),  # Include bigrams and trigrams
            min_df=1,
            max_df=0.95,
            sublinear_tf=True,
            lowercase=True
        )
        
        # Fit and transform texts
        try:
            tfidf_matrix = self.vectorizer.fit_transform(texts)
            
            # Store embeddings
            self.term_embeddings = {
                'matrix': tfidf_matrix,
                'terms': texts
            }
            
            self.term_metadata = {
                i: meta for i, meta in enumerate(metadata)
            }
            
            self.index_built = True
            
            # Save to disk
            self._save_index()
            
            logger.info(f"✅ Built embeddings index with {len(texts)} terms")
            
        except Exception as e:
            logger.error(f"❌ Failed to build embeddings: {e}")
            raise
    
    def search_similar_terms(self, query: str, top_k: int = 5, min_similarity: float = 0.1) -> List[Dict[str, Any]]:
        """Find similar terms using semantic search"""
        
        if not self.index_built:
            logger.warning("⚠️ Embeddings index not built")
            return []
        
        try:
            # Transform query using the same vectorizer
            query_vector = self.vectorizer.transform([query])
            
            # Calculate similarities
            similarities = cosine_similarity(query_vector, self.term_embeddings['matrix']).flatten()
            
            # Get top K similar terms
            top_indices = np.argsort(similarities)[::-1][:top_k]
            
            results = []
            for idx in top_indices:
                similarity_score = similarities[idx]
                
                if similarity_score >= min_similarity:
                    metadata = self.term_metadata.get(idx, {})
                    results.append({
                        'term_name': metadata.get('term_name', ''),
                        'system': metadata.get('system', ''),
                        'category': metadata.get('category', ''),
                        'icd_code': metadata.get('icd_code'),
                        'similarity_score': float(similarity_score),
                        'term_id': metadata.get('term_id'),
                        'metadata': metadata
                    })
            
            logger.info(f"🔍 Found {len(results)} similar terms for query: '{query[:50]}...'")
            return results
            
        except Exception as e:
            logger.error(f"❌ Search failed: {e}")
            return []
    
    def find_best_icd_match(self, tradmed_term: str, icd_terms: List[Dict[str, Any]], threshold: float = 0.3) -> Optional[Dict[str, Any]]:
        """Find the best ICD-11 match for a TRADMED term"""
        
        # Search in ICD terms specifically
        icd_results = []
        
        for icd_term in icd_terms:
            icd_text = f"{icd_term.get('term_name', '')} {icd_term.get('description', '')}"
            
            try:
                query_vector = self.vectorizer.transform([tradmed_term])
                icd_vector = self.vectorizer.transform([icd_text])
                similarity = cosine_similarity(query_vector, icd_vector)[0][0]
                
                if similarity >= threshold:
                    icd_results.append({
                        'icd_term': icd_term,
                        'similarity': float(similarity),
                        'confidence': min(similarity * 1.2, 1.0)  # Boost confidence slightly
                    })
            except:
                continue
        
        # Return best match
        if icd_results:
            best_match = max(icd_results, key=lambda x: x['similarity'])
            logger.info(f"🎯 Best ICD match for '{tradmed_term}': {best_match['icd_term'].get('icd_code')} (similarity: {best_match['similarity']:.3f})")
            return best_match
        
        return None
    
    def get_embedding_stats(self) -> Dict[str, Any]:
        """Get statistics about the embeddings index"""
        
        if not self.index_built:
            return {'index_built': False}
        
        return {
            'index_built': True,
            'total_terms': len(self.term_metadata),
            'vocabulary_size': len(self.vectorizer.vocabulary_) if self.vectorizer else 0,
            'embedding_features': self.term_embeddings['matrix'].shape[1] if 'matrix' in self.term_embeddings else 0,
            'systems': list(set(meta.get('system', 'unknown') for meta in self.term_metadata.values())),
            'categories': list(set(meta.get('category', 'general') for meta in self.term_metadata.values()))
        }
    
    def add_new_term(self, term_data: Dict[str, Any]):
        """Add a new term to the index (requires rebuild for now)"""
        # For now, adding new terms requires a full rebuild
        # In production, consider incremental updates
        logger.info(f"📝 New term added: {term_data.get('term_name')} - rebuild required")
        
    def _save_index(self):
        """Save embeddings index to disk"""
        try:
            # Save vectorizer
            with open(self.vectorizer_path, 'wb') as f:
                pickle.dump(self.vectorizer, f)
            
            # Save embeddings (sparse matrix)
            with open(self.embeddings_path, 'wb') as f:
                pickle.dump(self.term_embeddings, f)
            
            # Save metadata
            serializable_metadata = {}
            for k, v in self.term_metadata.items():
                serializable_metadata[str(k)] = v
            
            with open(self.metadata_path, 'w', encoding='utf-8') as f:
                json.dump(serializable_metadata, f, ensure_ascii=False, indent=2)
            
            logger.info("💾 Embeddings index saved to disk")
            
        except Exception as e:
            logger.error(f"❌ Failed to save embeddings: {e}")
    
    def _load_existing_index(self) -> bool:
        """Load embeddings index from disk"""
        try:
            # Check if all files exist
            if not all(os.path.exists(path) for path in [self.vectorizer_path, self.embeddings_path, self.metadata_path]):
                return False
            
            # Load vectorizer
            with open(self.vectorizer_path, 'rb') as f:
                self.vectorizer = pickle.load(f)
            
            # Load embeddings
            with open(self.embeddings_path, 'rb') as f:
                self.term_embeddings = pickle.load(f)
            
            # Load metadata
            with open(self.metadata_path, 'r', encoding='utf-8') as f:
                loaded_metadata = json.load(f)
            
            # Convert keys back to integers
            self.term_metadata = {
                int(k): v for k, v in loaded_metadata.items()
            }
            
            self.index_built = True
            logger.info("📚 Loaded existing embeddings index from disk")
            return True
            
        except Exception as e:
            logger.error(f"❌ Failed to load embeddings: {e}")
            return False

class SemanticMappingEnhancer:
    """Enhances AI mappings using semantic similarity"""
    
    def __init__(self, embeddings_engine: EmbeddingsEngine):
        self.embeddings = embeddings_engine
    
    def enhance_mapping_suggestions(self, tradmed_term: str, ai_suggestions: List[Dict[str, Any]], 
                                   icd_terms: List[Dict[str, Any]]) -> List[Dict[str, Any]]:
        """Enhance AI mapping suggestions with semantic similarity scores"""
        
        enhanced_suggestions = []
        
        for suggestion in ai_suggestions:
            # Find semantic similarity
            semantic_match = self.embeddings.find_best_icd_match(tradmed_term, icd_terms)
            
            # Combine AI confidence with semantic similarity
            ai_confidence = suggestion.get('confidence', 0.5)
            semantic_score = semantic_match['similarity'] if semantic_match else 0.0
            
            # Weighted combination (70% AI, 30% semantic)
            combined_confidence = (ai_confidence * 0.7) + (semantic_score * 0.3)
            
            enhanced_suggestion = suggestion.copy()
            enhanced_suggestion.update({
                'semantic_similarity': semantic_score,
                'combined_confidence': combined_confidence,
                'enhancement_method': 'ai_semantic_hybrid'
            })
            
            enhanced_suggestions.append(enhanced_suggestion)
        
        # Sort by combined confidence
        enhanced_suggestions.sort(key=lambda x: x.get('combined_confidence', 0), reverse=True)
        
        logger.info(f"🔮 Enhanced {len(enhanced_suggestions)} mapping suggestions")
        return enhanced_suggestions
    
    def suggest_alternative_mappings(self, tradmed_term: str, max_suggestions: int = 3) -> List[Dict[str, Any]]:
        """Suggest alternative mappings based purely on semantic similarity"""
        
        similar_terms = self.embeddings.search_similar_terms(
            tradmed_term, 
            top_k=max_suggestions * 2,  # Get more to filter
            min_similarity=0.2
        )
        
        # Filter for ICD terms only
        icd_suggestions = [
            term for term in similar_terms 
            if term.get('system') == 'icd11' and term.get('icd_code')
        ][:max_suggestions]
        
        # Format as mapping suggestions
        suggestions = []
        for term in icd_suggestions:
            suggestions.append({
                'icd_code': term['icd_code'],
                'term_name': term['term_name'],
                'confidence': term['similarity_score'],
                'mapping_type': 'semantic',
                'reasoning': f"Semantic similarity match (score: {term['similarity_score']:.3f})"
            })
        
        logger.info(f"🎲 Generated {len(suggestions)} semantic-only suggestions")
        return suggestions

# Global instance (will be initialized by app)
embeddings_engine = None

def initialize_embeddings(app_context=None):
    """Initialize embeddings engine with app context"""
    global embeddings_engine
    
    try:
        embeddings_engine = EmbeddingsEngine()
        
        # In a real implementation, load terms from database
        # For now, create sample data
        sample_terms = [
            {
                'id': 1,
                'term_name': 'Jwara',
                'description': 'Fever, elevated body temperature, hyperthermia',
                'system': 'tradmed',
                'category': 'symptom',
                'synonyms': 'fever, hyperthermia'
            },
            {
                'id': 2,
                'term_name': 'Kasa',
                'description': 'Cough, respiratory symptom',
                'system': 'tradmed', 
                'category': 'symptom',
                'synonyms': 'cough, respiratory'
            },
            # Add ICD-11 terms
            {
                'id': 101,
                'term_name': 'Fever, unspecified',
                'icd_code': 'MG22',
                'description': 'Elevation of body temperature above normal',
                'system': 'icd11',
                'category': 'symptom'
            }
        ]
        
        # Build initial index
        embeddings_engine.build_index(sample_terms)
        
        logger.info("🚀 Embeddings system initialized")
        return embeddings_engine
        
    except Exception as e:
        logger.error(f"❌ Failed to initialize embeddings: {e}")
        return None

def get_embeddings_engine() -> Optional[EmbeddingsEngine]:
    """Get the global embeddings engine instance"""
    return embeddings_engine
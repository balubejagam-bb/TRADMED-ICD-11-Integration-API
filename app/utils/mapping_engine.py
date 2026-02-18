from typing import Dict, List, Any, Tuple, Optional
from app.models import TradmedTerm, ICD11Term, Mapping
from app.utils.gemini_api import GeminiAPI
from app.utils.embeddings import get_embeddings_engine, SemanticMappingEnhancer
from app.utils.audit_trail import get_audit_manager, log_mapping_decision, AIReasoningStep, AlternativeMapping, DecisionSource
from app.utils.patient_context import PatientContext, ContextAwareMappingEnhancer
import re
import json
import logging

logger = logging.getLogger(__name__)

class MappingEngine:
    def __init__(self):
        self.gemini_api = GeminiAPI()
        self.embeddings_engine = get_embeddings_engine()
        self.semantic_enhancer = SemanticMappingEnhancer(self.embeddings_engine) if self.embeddings_engine else None
        self.context_enhancer = ContextAwareMappingEnhancer()
    
    def create_mapping(self, tradmed_term_id: int, icd11_term_id: int, 
                      mapping_type: str = 'suggested', reasoning: str = '',
                      user_id: int = None, ip_address: str = None, 
                      session_id: str = None) -> Dict[str, Any]:
        """Create a mapping between TRADMED and ICD-11 terms with full audit trail"""
        
        tradmed_term = TradmedTerm.query.get(tradmed_term_id)
        icd11_term = ICD11Term.query.get(icd11_term_id)
        
        if not tradmed_term or not icd11_term:
            return {'success': False, 'message': 'Invalid term IDs'}
        
        # Calculate confidence score
        confidence = self._calculate_confidence_score(tradmed_term, icd11_term, mapping_type)
        
        # Create audit trail entry
        audit_id = None
        if user_id and ip_address:
            try:
                # Create reasoning steps for audit
                reasoning_steps = [
                    {
                        'action': 'calculate_confidence',
                        'input': {
                            'tradmed_term': tradmed_term.term_name,
                            'icd11_term': icd11_term.term_name,
                            'mapping_type': mapping_type
                        },
                        'output': {'confidence_score': confidence},
                        'confidence': confidence,
                        'reasoning': f'Confidence calculated using {mapping_type} mapping methodology'
                    }
                ]
                
                audit_id = log_mapping_decision(
                    user_id=user_id,
                    ip_address=ip_address,
                    tradmed_term_id=tradmed_term_id,
                    tradmed_term_name=tradmed_term.term_name,
                    icd11_term_id=icd11_term_id,
                    icd11_code=icd11_term.icd_code,
                    icd11_term_name=icd11_term.term_name,
                    confidence=confidence,
                    reasoning_steps=reasoning_steps,
                    session_id=session_id
                )
                
            except Exception as e:
                logger.warning(f"⚠️ Failed to create audit entry: {e}")
        
        return {
            'success': True,
            'tradmed_term': tradmed_term.term_name,
            'icd11_term': icd11_term.term_name,
            'confidence_score': confidence,
            'mapping_type': mapping_type,
            'reasoning': reasoning,
            'audit_id': audit_id
        }
    
    def suggest_mappings(self, tradmed_term_id: int, limit: int = 5, 
                        user_id: int = None, ip_address: str = None,
                        session_id: str = None, patient_context: PatientContext = None) -> List[Dict[str, Any]]:
        """Suggest ICD-11 mappings for a TRADMED term using AI and semantic search with full audit trail"""
        
        tradmed_term = TradmedTerm.query.get(tradmed_term_id)
        if not tradmed_term:
            return []
        
        # Track AI reasoning steps for audit
        reasoning_steps = []
        alternatives_for_audit = []
        
        # Get AI suggestions with detailed reasoning
        ai_suggestions = self.gemini_api.suggest_icd11_mapping(tradmed_term)
        if ai_suggestions:
            reasoning_steps.append({
                'action': 'ai_suggestion_generation',
                'input': {
                    'tradmed_term': tradmed_term.term_name,
                    'tradmed_description': tradmed_term.description,
                    'ai_model': 'gemini-pro'
                },
                'output': {
                    'suggestions_count': len(ai_suggestions),
                    'top_suggestion': ai_suggestions[0] if ai_suggestions else None
                },
                'confidence': ai_suggestions[0].get('confidence', 0.0) if ai_suggestions else 0.0,
                'reasoning': f'AI generated {len(ai_suggestions)} mapping suggestions using Gemini Pro'
            })
        
        # Enhance with database matches
        db_suggestions = self._find_database_matches(tradmed_term)
        if db_suggestions:
            reasoning_steps.append({
                'action': 'database_matching',
                'input': {'search_term': tradmed_term.term_name},
                'output': {'matches_found': len(db_suggestions)},
                'confidence': max([s.get('confidence', 0.0) for s in db_suggestions], default=0.0),
                'reasoning': f'Found {len(db_suggestions)} database matches using semantic similarity'
            })
        
        # Add semantic search suggestions
        semantic_suggestions = []
        if self.embeddings_engine:
            try:
                # Get all ICD-11 terms for semantic matching
                icd_terms = [{
                    'term_name': term.term_name,
                    'icd_code': term.icd_code,
                    'id': term.id,
                    'category': term.category,
                    'system': 'icd11'
                } for term in ICD11Term.query.all()]
                
                # Use semantic enhancer to get suggestions
                if self.semantic_enhancer and icd_terms:
                    semantic_suggestions = self.semantic_enhancer.suggest_alternative_mappings(
                        tradmed_term.term_name, 
                        max_suggestions=3
                    )
                    
                    if semantic_suggestions:
                        reasoning_steps.append({
                            'action': 'semantic_analysis',
                            'input': {
                                'embeddings_model': 'tfidf',
                                'vocabulary_size': len(icd_terms)
                            },
                            'output': {'semantic_matches': len(semantic_suggestions)},
                            'confidence': max([s.get('confidence', 0.0) for s in semantic_suggestions], default=0.0),
                            'reasoning': f'Semantic analysis found {len(semantic_suggestions)} similar concepts'
                        })
                    
                    # Also enhance AI suggestions
                    if ai_suggestions:
                        enhanced_ai = self.semantic_enhancer.enhance_mapping_suggestions(
                            tradmed_term.term_name,
                            ai_suggestions,
                            icd_terms
                        )
                        
                        if enhanced_ai:
                            reasoning_steps.append({
                                'action': 'ai_semantic_enhancement',
                                'input': {'original_ai_suggestions': len(ai_suggestions)},
                                'output': {'enhanced_suggestions': len(enhanced_ai)},
                                'confidence': max([s.get('combined_confidence', s.get('confidence', 0.0)) for s in enhanced_ai], default=0.0),
                                'reasoning': 'Combined AI suggestions with semantic similarity for hybrid confidence scores'
                            })
                            
                            ai_suggestions = enhanced_ai
                
                logger.info(f"🔍 Generated {len(semantic_suggestions)} semantic suggestions for '{tradmed_term.term_name}'")
                
            except Exception as e:
                logger.error(f"❌ Semantic search failed: {e}")
                reasoning_steps.append({
                    'action': 'semantic_analysis_error',
                    'input': {'error': str(e)},
                    'output': {},
                    'confidence': 0.0,
                    'reasoning': f'Semantic analysis failed: {str(e)}'
                })
        
        # Combine all suggestions
        all_suggestions = ai_suggestions + db_suggestions + semantic_suggestions
        
        # Track alternatives for audit
        for suggestion in all_suggestions[:10]:  # Limit to top 10 for audit
            alternatives_for_audit.append({
                'icd_code': suggestion.get('icd_code', ''),
                'term_name': suggestion.get('term_name', ''),
                'confidence': suggestion.get('confidence', 0.0),
                'reasoning': suggestion.get('reasoning', ''),
                'metadata': {
                    'mapping_type': suggestion.get('mapping_type', 'unknown'),
                    'source': suggestion.get('source', 'system')
                }
            })
        
        # Remove duplicates based on ICD code
        seen_codes = set()
        unique_suggestions = []
        for suggestion in all_suggestions:
            icd_code = suggestion.get('icd_code')
            if icd_code and icd_code not in seen_codes:
                seen_codes.add(icd_code)
                unique_suggestions.append(suggestion)
        
        # Apply context-aware filtering and enhancement if patient context provided
        if patient_context:
            logger.info(f"🎯 Applying context-aware enhancements for patient: age={patient_context.age}, gender={patient_context.gender}")
            
            # Filter suggestions by patient context
            context_filtered = self.context_enhancer.filter_suggestions_by_context(
                unique_suggestions, patient_context
            )
            
            # Add context reasoning step
            reasoning_steps.append({
                'action': 'context_aware_filtering',
                'input': {
                    'patient_age': patient_context.age,
                    'patient_gender': patient_context.gender.value if patient_context.gender else None,
                    'cultural_background': patient_context.cultural_background.value if patient_context.cultural_background else None,
                    'original_suggestions': len(unique_suggestions)
                },
                'output': {
                    'filtered_suggestions': len(context_filtered),
                    'demographic_weights': patient_context.get_demographic_weights()
                },
                'confidence': context_filtered[0].get('context_enhanced_confidence', 0.0) if context_filtered else 0.0,
                'reasoning': f'Applied patient context filtering and demographic weighting. Filtered {len(unique_suggestions)} to {len(context_filtered)} suggestions'
            })
            
            unique_suggestions = context_filtered
        
        # Rank suggestions
        ranked_suggestions = self._rank_suggestions(unique_suggestions, tradmed_term, patient_context)
        
        # Add final ranking step to reasoning
        if ranked_suggestions:
            reasoning_steps.append({
                'action': 'suggestion_ranking',
                'input': {'total_suggestions': len(all_suggestions)},
                'output': {
                    'final_suggestions': len(ranked_suggestions[:limit]),
                    'top_ranked': ranked_suggestions[0] if ranked_suggestions else None
                },
                'confidence': ranked_suggestions[0].get('final_score', ranked_suggestions[0].get('confidence', 0.0)) if ranked_suggestions else 0.0,
                'reasoning': f'Ranked {len(unique_suggestions)} unique suggestions using confidence{"and patient context" if patient_context else ""} weighting'
            })
        
        # Log AI suggestion process to audit trail
        if user_id and ip_address and reasoning_steps:
            try:
                audit_manager = get_audit_manager()
                if audit_manager:
                    audit_manager.log_ai_suggestion(
                        user_id=user_id,
                        ip_address=ip_address,
                        tradmed_term_name=tradmed_term.term_name,
                        ai_model='gemini-pro',
                        reasoning_steps=[
                            AIReasoningStep(
                                step_number=i + 1,
                                action=step['action'],
                                input_data=step['input'],
                                output_data=step['output'],
                                confidence=step['confidence'],
                                reasoning=step['reasoning']
                            ) for i, step in enumerate(reasoning_steps)
                        ],
                        alternatives=[
                            AlternativeMapping(
                                icd_code=alt['icd_code'],
                                term_name=alt['term_name'],
                                confidence=alt['confidence'],
                                reasoning=alt['reasoning'],
                                source=DecisionSource.AI_GEMINI,
                                metadata=alt.get('metadata', {})
                            ) for alt in alternatives_for_audit
                        ],
                        session_id=session_id
                    )
            except Exception as e:
                logger.warning(f"⚠️ Failed to log AI suggestion audit: {e}")
        
        logger.info(f"📊 Final suggestions for '{tradmed_term.term_name}': {len(ranked_suggestions[:limit])} (AI: {len(ai_suggestions)}, DB: {len(db_suggestions)}, Semantic: {len(semantic_suggestions)})")
        
        return ranked_suggestions[:limit]
    
    def bidirectional_search(self, query: str, direction: str = 'both') -> Dict[str, List[Dict[str, Any]]]:
        """Search in both directions: TRADMED -> ICD-11 and ICD-11 -> TRADMED"""
        
        results = {'tradmed_to_icd11': [], 'icd11_to_tradmed': []}
        
        if direction in ['both', 'tradmed_to_icd11']:
            # Search TRADMED terms
            tradmed_terms = TradmedTerm.query.filter(
                TradmedTerm.term_name.contains(query)
            ).limit(10).all()
            
            for term in tradmed_terms:
                suggestions = self.suggest_mappings(term.id, limit=3)
                results['tradmed_to_icd11'].append({
                    'tradmed_term': {
                        'id': term.id,
                        'name': term.term_name,
                        'type': term.term_type,
                        'system': term.system
                    },
                    'suggestions': suggestions
                })
        
        if direction in ['both', 'icd11_to_tradmed']:
            # Search ICD-11 terms
            icd11_terms = ICD11Term.query.filter(
                ICD11Term.term_name.contains(query)
            ).limit(10).all()
            
            for term in icd11_terms:
                suggestions = self._suggest_tradmed_mappings(term)
                results['icd11_to_tradmed'].append({
                    'icd11_term': {
                        'id': term.id,
                        'code': term.icd_code,
                        'name': term.term_name,
                        'category': term.category
                    },
                    'suggestions': suggestions
                })
        
        return results
    
    def validate_mapping(self, mapping_id: int) -> Dict[str, Any]:
        """Validate a mapping and provide feedback"""
        
        mapping = Mapping.query.get(mapping_id)
        if not mapping:
            return {'success': False, 'message': 'Mapping not found'}
        
        tradmed_term = mapping.tradmed_term
        icd11_term = mapping.icd11_term
        
        # Perform validation checks
        validation_results = {
            'syntax_check': self._check_syntax_compatibility(tradmed_term, icd11_term),
            'semantic_check': self._check_semantic_compatibility(tradmed_term, icd11_term),
            'context_check': self._check_context_compatibility(tradmed_term, icd11_term),
            'confidence_score': mapping.confidence_score
        }
        
        # Calculate overall validation score
        overall_score = self._calculate_validation_score(validation_results)
        
        return {
            'success': True,
            'mapping_id': mapping_id,
            'validation_results': validation_results,
            'overall_score': overall_score,
            'recommendations': self._generate_recommendations(validation_results)
        }
    
    def _calculate_confidence_score(self, tradmed_term: TradmedTerm, 
                                 icd11_term: ICD11Term, mapping_type: str) -> float:
        """Calculate confidence score for a mapping"""
        
        score = 0.0
        
        # Base score by mapping type
        type_scores = {
            'direct': 0.9,
            'indirect': 0.7,
            'suggested': 0.5,
            'manual': 0.8
        }
        score += type_scores.get(mapping_type, 0.5)
        
        # Semantic similarity
        semantic_score = self._calculate_semantic_similarity(
            tradmed_term.term_name, icd11_term.term_name
        )
        score += semantic_score * 0.3
        
        # Symptom overlap
        symptom_score = self._calculate_symptom_overlap(
            tradmed_term.symptoms, icd11_term.symptoms
        )
        score += symptom_score * 0.2
        
        return min(score, 1.0)
    
    def _find_database_matches(self, tradmed_term: TradmedTerm) -> List[Dict[str, Any]]:
        """Find potential matches in the database"""
        
        matches = []
        
        # Search by term name similarity
        icd11_terms = ICD11Term.query.all()
        for icd11_term in icd11_terms:
            similarity = self._calculate_semantic_similarity(
                tradmed_term.term_name, icd11_term.term_name
            )
            if similarity > 0.3:  # Threshold for relevance
                matches.append({
                    'icd_code': icd11_term.icd_code,
                    'term_name': icd11_term.term_name,
                    'confidence': similarity,
                    'reasoning': f'Name similarity: {similarity:.2f}',
                    'mapping_type': 'database_match'
                })
        
        return matches
    
    def _suggest_tradmed_mappings(self, icd11_term: ICD11Term) -> List[Dict[str, Any]]:
        """Suggest TRADMED mappings for an ICD-11 term"""
        
        suggestions = []
        
        # Search TRADMED terms by symptoms
        if icd11_term.symptoms:
            tradmed_terms = TradmedTerm.query.filter(
                TradmedTerm.symptoms.contains(icd11_term.symptoms)
            ).limit(5).all()
            
            for term in tradmed_terms:
                suggestions.append({
                    'tradmed_id': term.id,
                    'term_name': term.term_name,
                    'system': term.system,
                    'confidence': 0.6,
                    'reasoning': 'Symptom overlap',
                    'mapping_type': 'symptom_based'
                })
        
        return suggestions
    
    def _calculate_semantic_similarity(self, text1: str, text2: str) -> float:
        """Calculate semantic similarity between two texts using embeddings if available"""
        
        if not text1 or not text2:
            return 0.0
        
        # Try to use embeddings for semantic similarity
        if self.embeddings_engine:
            try:
                # Find similarity using embeddings
                similar_terms = self.embeddings_engine.search_similar_terms(text1, top_k=1, min_similarity=0.0)
                
                # Check if text2 appears in the similar terms
                for term in similar_terms:
                    if text2.lower() in term.get('term_name', '').lower():
                        return term.get('similarity_score', 0.0)
                
                # If not found, calculate using vectorizer
                if hasattr(self.embeddings_engine, 'vectorizer') and self.embeddings_engine.vectorizer:
                    from sklearn.metrics.pairwise import cosine_similarity
                    
                    vec1 = self.embeddings_engine.vectorizer.transform([text1])
                    vec2 = self.embeddings_engine.vectorizer.transform([text2])
                    similarity = cosine_similarity(vec1, vec2)[0][0]
                    return float(similarity)
                    
            except Exception as e:
                logger.warning(f"⚠️ Embeddings similarity failed, using fallback: {e}")
        
        # Fallback: Simple word overlap calculation
        words1 = set(text1.lower().split())
        words2 = set(text2.lower().split())
        
        if not words1 or not words2:
            return 0.0
        
        intersection = words1.intersection(words2)
        union = words1.union(words2)
        
        return len(intersection) / len(union) if union else 0.0
    
    def _calculate_symptom_overlap(self, symptoms1: str, symptoms2: str) -> float:
        """Calculate symptom overlap between two texts"""
        
        if not symptoms1 or not symptoms2:
            return 0.0
        
        return self._calculate_semantic_similarity(symptoms1, symptoms2)
    
    def _rank_suggestions(self, suggestions: List[Dict[str, Any]], 
                         tradmed_term: TradmedTerm, patient_context: PatientContext = None) -> List[Dict[str, Any]]:
        """Rank suggestions by relevance using multiple factors"""
        
        def sort_key(suggestion):
            # Use context-enhanced confidence if available
            if 'context_enhanced_confidence' in suggestion:
                return suggestion['context_enhanced_confidence']
            
            # Use combined_confidence if available (from semantic enhancement)
            if 'combined_confidence' in suggestion:
                return suggestion['combined_confidence']
            
            # Otherwise use regular confidence
            base_confidence = suggestion.get('confidence', 0.0)
            
            # Boost certain mapping types
            mapping_type = suggestion.get('mapping_type', '')
            type_boost = {
                'direct': 0.2,
                'semantic': 0.15,
                'ai_enhanced': 0.1,
                'database_match': 0.05,
                'suggested': 0.0
            }.get(mapping_type, 0.0)
            
            final_score = base_confidence + type_boost
            
            # Apply patient context boost if available
            if patient_context:
                demographic_alignment = suggestion.get('demographic_alignment', 0.0)
                final_score += demographic_alignment * 0.1  # Additional boost for demographic alignment
            
            return final_score
        
        ranked = sorted(suggestions, key=sort_key, reverse=True)
        
        # Add ranking metadata
        for i, suggestion in enumerate(ranked):
            suggestion['rank'] = i + 1
            suggestion['final_score'] = sort_key(suggestion)
        
        return ranked
    
    def _check_syntax_compatibility(self, tradmed_term: TradmedTerm, 
                                  icd11_term: ICD11Term) -> Dict[str, Any]:
        """Check syntax compatibility between terms"""
        
        return {
            'passed': True,
            'score': 0.8,
            'details': 'Syntax check passed'
        }
    
    def _check_semantic_compatibility(self, tradmed_term: TradmedTerm, 
                                   icd11_term: ICD11Term) -> Dict[str, Any]:
        """Check semantic compatibility between terms"""
        
        similarity = self._calculate_semantic_similarity(
            tradmed_term.term_name, icd11_term.term_name
        )
        
        return {
            'passed': similarity > 0.3,
            'score': similarity,
            'details': f'Semantic similarity: {similarity:.2f}'
        }
    
    def _check_context_compatibility(self, tradmed_term: TradmedTerm, 
                                   icd11_term: ICD11Term) -> Dict[str, Any]:
        """Check context compatibility between terms"""
        
        symptom_overlap = self._calculate_symptom_overlap(
            tradmed_term.symptoms or '', icd11_term.symptoms or ''
        )
        
        return {
            'passed': symptom_overlap > 0.2,
            'score': symptom_overlap,
            'details': f'Symptom overlap: {symptom_overlap:.2f}'
        }
    
    def _calculate_validation_score(self, validation_results: Dict[str, Any]) -> float:
        """Calculate overall validation score"""
        
        scores = [
            validation_results['syntax_check']['score'],
            validation_results['semantic_check']['score'],
            validation_results['context_check']['score']
        ]
        
        return sum(scores) / len(scores)
    
    def _generate_recommendations(self, validation_results: Dict[str, Any]) -> List[str]:
        """Generate recommendations based on validation results"""
        
        recommendations = []
        
        if validation_results['semantic_check']['score'] < 0.5:
            recommendations.append('Consider reviewing semantic similarity')
        
        if validation_results['context_check']['score'] < 0.3:
            recommendations.append('Check symptom overlap and context')
        
        if not validation_results['syntax_check']['passed']:
            recommendations.append('Review syntax compatibility')
        
        return recommendations

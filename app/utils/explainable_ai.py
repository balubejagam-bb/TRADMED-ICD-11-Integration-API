"""
Explainable AI Insights System - HACKATHON REQUIREMENT #5
Provides confidence scores, feature attribution, alternative suggestions, and decision pathways
"""

from dataclasses import dataclass, field
from typing import Dict, List, Any, Optional, Tuple
from enum import Enum
import logging
import json
from datetime import datetime

logger = logging.getLogger(__name__)

class ConfidenceLevel(Enum):
    VERY_LOW = "very_low"      # 0.0 - 0.2
    LOW = "low"                # 0.2 - 0.4
    MEDIUM = "medium"          # 0.4 - 0.6
    HIGH = "high"              # 0.6 - 0.8
    VERY_HIGH = "very_high"    # 0.8 - 1.0

class FeatureType(Enum):
    SEMANTIC_SIMILARITY = "semantic_similarity"
    SYMPTOM_OVERLAP = "symptom_overlap"
    TREATMENT_CORRELATION = "treatment_correlation"
    CULTURAL_ALIGNMENT = "cultural_alignment"
    DEMOGRAPHIC_FIT = "demographic_fit"
    MEDICAL_SAFETY = "medical_safety"
    AI_REASONING = "ai_reasoning"
    SYSTEM_PREFERENCE = "system_preference"

@dataclass
class FeatureAttribution:
    """Individual feature contributing to mapping confidence"""
    feature_type: FeatureType
    feature_name: str
    contribution_score: float  # -1.0 to 1.0
    weight: float             # 0.0 to 1.0
    explanation: str
    evidence: Dict[str, Any] = field(default_factory=dict)

@dataclass
class AlternativeSuggestion:
    """Alternative mapping suggestion with explanation"""
    icd_code: str
    term_name: str
    confidence: float
    reasoning: str
    feature_attributions: List[FeatureAttribution] = field(default_factory=list)
    why_not_selected: str = ""

@dataclass
class DecisionPathway:
    """Step-by-step decision pathway for mapping"""
    step_number: int
    action: str
    input_data: Dict[str, Any]
    output_data: Dict[str, Any]
    reasoning: str
    confidence_impact: float
    alternatives_considered: List[str] = field(default_factory=list)

@dataclass
class ExplainableMapping:
    """Complete explainable mapping with all insights"""
    tradmed_term: str
    selected_icd_code: str
    selected_term: str
    overall_confidence: float
    confidence_level: ConfidenceLevel
    
    # Feature Analysis
    feature_attributions: List[FeatureAttribution] = field(default_factory=list)
    feature_importance_ranking: Dict[str, float] = field(default_factory=dict)
    
    # Decision Process
    decision_pathway: List[DecisionPathway] = field(default_factory=list)
    
    # Alternatives
    alternative_suggestions: List[AlternativeSuggestion] = field(default_factory=list)
    
    # Safety & Context
    safety_warnings: List[str] = field(default_factory=list)
    context_considerations: Dict[str, Any] = field(default_factory=dict)
    
    # Metadata
    explanation_timestamp: datetime = field(default_factory=datetime.now)
    ai_model_version: str = ""
    
class ExplainableAIEngine:
    """
    Engine for generating comprehensive explanations of AI mapping decisions
    """
    
    def __init__(self):
        self.logger = logging.getLogger(__name__)
    
    def explain_mapping(self, tradmed_term: str, mapping_result: Dict[str, Any], 
                       all_suggestions: List[Dict[str, Any]], 
                       reasoning_steps: List[Dict[str, Any]] = None,
                       patient_context: Any = None) -> ExplainableMapping:
        """
        Generate comprehensive explanation for a mapping decision
        """
        self.logger.info(f"🔍 Generating explanation for mapping: {tradmed_term} -> {mapping_result.get('icd_code', 'N/A')}")
        
        # Extract basic information
        selected_icd = mapping_result.get('icd_code', '')
        selected_term = mapping_result.get('term_name', '')
        confidence = mapping_result.get('confidence', 0.0)
        confidence_level = self._determine_confidence_level(confidence)
        
        # Analyze feature contributions
        feature_attributions = self._analyze_feature_attributions(mapping_result, patient_context)
        
        # Generate decision pathway
        decision_pathway = self._generate_decision_pathway(reasoning_steps or [])
        
        # Create alternative suggestions
        alternatives = self._create_alternative_suggestions(
            all_suggestions, selected_icd, tradmed_term
        )
        
        # Identify safety warnings
        safety_warnings = self._identify_safety_warnings(mapping_result, patient_context)
        
        # Generate context considerations
        context_considerations = self._analyze_context_considerations(mapping_result, patient_context)
        
        # Calculate feature importance ranking
        importance_ranking = self._calculate_feature_importance(feature_attributions)
        
        explanation = ExplainableMapping(
            tradmed_term=tradmed_term,
            selected_icd_code=selected_icd,
            selected_term=selected_term,
            overall_confidence=confidence,
            confidence_level=confidence_level,
            feature_attributions=feature_attributions,
            feature_importance_ranking=importance_ranking,
            decision_pathway=decision_pathway,
            alternative_suggestions=alternatives,
            safety_warnings=safety_warnings,
            context_considerations=context_considerations,
            ai_model_version="gemini-pro-v1.0"
        )
        
        self.logger.info(f"✅ Generated explanation with {len(feature_attributions)} features, "
                        f"{len(alternatives)} alternatives, {len(safety_warnings)} warnings")
        
        return explanation
    
    def _determine_confidence_level(self, confidence: float) -> ConfidenceLevel:
        """Categorize confidence score into levels"""
        if confidence >= 0.8:
            return ConfidenceLevel.VERY_HIGH
        elif confidence >= 0.6:
            return ConfidenceLevel.HIGH
        elif confidence >= 0.4:
            return ConfidenceLevel.MEDIUM
        elif confidence >= 0.2:
            return ConfidenceLevel.LOW
        else:
            return ConfidenceLevel.VERY_LOW
    
    def _analyze_feature_attributions(self, mapping_result: Dict[str, Any], 
                                    patient_context: Any = None) -> List[FeatureAttribution]:
        """Analyze individual feature contributions to the mapping decision"""
        attributions = []
        
        # Semantic Similarity Feature
        semantic_score = mapping_result.get('semantic_similarity', 0.0)
        if semantic_score > 0:
            attributions.append(FeatureAttribution(
                feature_type=FeatureType.SEMANTIC_SIMILARITY,
                feature_name="Semantic Text Similarity",
                contribution_score=semantic_score,
                weight=0.3,
                explanation=f"Text similarity analysis shows {semantic_score:.1%} match between terms",
                evidence={"similarity_score": semantic_score, "method": "embedding_cosine"}
            ))
        
        # AI Reasoning Feature
        ai_confidence = mapping_result.get('confidence', 0.0)
        attributions.append(FeatureAttribution(
            feature_type=FeatureType.AI_REASONING,
            feature_name="AI Model Confidence",
            contribution_score=ai_confidence,
            weight=0.4,
            explanation=f"AI model assessment indicates {ai_confidence:.1%} confidence in this mapping",
            evidence={"ai_model": "gemini-pro", "reasoning": mapping_result.get('reasoning', '')}
        ))
        
        # Symptom Overlap Feature
        symptom_overlap = mapping_result.get('symptom_overlap', 0.0)
        if symptom_overlap > 0:
            attributions.append(FeatureAttribution(
                feature_type=FeatureType.SYMPTOM_OVERLAP,
                feature_name="Clinical Symptom Alignment",
                contribution_score=symptom_overlap,
                weight=0.25,
                explanation=f"Clinical symptoms show {symptom_overlap:.1%} overlap between traditional and modern descriptions",
                evidence={"overlap_score": symptom_overlap}
            ))
        
        # Cultural Alignment (if patient context available)
        if patient_context:
            cultural_weight = mapping_result.get('demographic_alignment', 0.0)
            if cultural_weight > 0:
                attributions.append(FeatureAttribution(
                    feature_type=FeatureType.CULTURAL_ALIGNMENT,
                    feature_name="Cultural Background Alignment",
                    contribution_score=cultural_weight,
                    weight=0.15,
                    explanation=f"Treatment approach aligns well with patient's cultural background ({cultural_weight:.1%} match)",
                    evidence={"cultural_score": cultural_weight, "patient_background": getattr(patient_context, 'cultural_background', 'unknown')}
                ))
            
            # Medical Safety Feature
            if hasattr(patient_context, 'medical_history'):
                safety_score = 0.9  # Default high safety
                if patient_context.medical_history.allergies or patient_context.medical_history.current_medications:
                    safety_score = 0.7  # Reduced due to potential interactions
                
                attributions.append(FeatureAttribution(
                    feature_type=FeatureType.MEDICAL_SAFETY,
                    feature_name="Medical Safety Assessment",
                    contribution_score=safety_score,
                    weight=0.2,
                    explanation=f"Medical safety analysis shows {safety_score:.1%} safety confidence considering patient history",
                    evidence={
                        "allergies_count": len(patient_context.medical_history.allergies),
                        "medications_count": len(patient_context.medical_history.current_medications)
                    }
                ))
        
        # System Preference Feature
        mapping_type = mapping_result.get('mapping_type', '')
        system_boost = {
            'direct': 0.9,
            'semantic': 0.7,
            'ai_enhanced': 0.6,
            'database_match': 0.5
        }.get(mapping_type, 0.3)
        
        attributions.append(FeatureAttribution(
            feature_type=FeatureType.SYSTEM_PREFERENCE,
            feature_name="Mapping Method Reliability",
            contribution_score=system_boost,
            weight=0.1,
            explanation=f"Mapping method '{mapping_type}' has {system_boost:.1%} reliability rating",
            evidence={"mapping_type": mapping_type}
        ))
        
        return attributions
    
    def _generate_decision_pathway(self, reasoning_steps: List[Dict[str, Any]]) -> List[DecisionPathway]:
        """Convert reasoning steps into structured decision pathway"""
        pathway = []
        
        for i, step in enumerate(reasoning_steps):
            pathway.append(DecisionPathway(
                step_number=i + 1,
                action=step.get('action', 'unknown'),
                input_data=step.get('input', {}),
                output_data=step.get('output', {}),
                reasoning=step.get('reasoning', ''),
                confidence_impact=step.get('confidence', 0.0),
                alternatives_considered=step.get('alternatives', [])
            ))
        
        return pathway
    
    def _create_alternative_suggestions(self, all_suggestions: List[Dict[str, Any]], 
                                      selected_icd: str, tradmed_term: str) -> List[AlternativeSuggestion]:
        """Create alternative suggestions with explanations"""
        alternatives = []
        
        for suggestion in all_suggestions[:5]:  # Top 5 alternatives
            icd_code = suggestion.get('icd_code', '')
            
            # Skip the selected mapping
            if icd_code == selected_icd:
                continue
            
            # Create feature attributions for this alternative
            alt_features = self._analyze_feature_attributions(suggestion)
            
            # Generate explanation for why it wasn't selected
            confidence_diff = suggestion.get('confidence', 0.0)
            selected_confidence = max([s.get('confidence', 0.0) for s in all_suggestions if s.get('icd_code') == selected_icd], default=0.0)
            
            why_not = f"Lower confidence score ({confidence_diff:.1%} vs {selected_confidence:.1%})"
            if confidence_diff < 0.3:
                why_not = "Significantly lower confidence score indicates weaker evidence"
            elif suggestion.get('mapping_type') == 'suggested':
                why_not = "Less reliable mapping method compared to selected option"
            
            alternatives.append(AlternativeSuggestion(
                icd_code=icd_code,
                term_name=suggestion.get('term_name', ''),
                confidence=confidence_diff,
                reasoning=suggestion.get('reasoning', ''),
                feature_attributions=alt_features,
                why_not_selected=why_not
            ))
        
        return alternatives
    
    def _identify_safety_warnings(self, mapping_result: Dict[str, Any], 
                                patient_context: Any = None) -> List[str]:
        """Identify potential safety warnings for the mapping"""
        warnings = []
        
        # Low confidence warning
        confidence = mapping_result.get('confidence', 0.0)
        if confidence < 0.4:
            warnings.append(f"Low confidence mapping ({confidence:.1%}) - consider expert verification")
        
        # Patient context warnings
        if patient_context:
            if hasattr(patient_context, 'age') and patient_context.age:
                if patient_context.age < 18:
                    warnings.append("Pediatric patient - verify dosages and treatment suitability")
                elif patient_context.age > 70:
                    warnings.append("Elderly patient - monitor for age-related contraindications")
            
            if hasattr(patient_context, 'medical_history'):
                if patient_context.medical_history.allergies:
                    warnings.append("Patient has known allergies - check ingredient compatibility")
                
                if patient_context.medical_history.current_medications:
                    warnings.append("Patient taking medications - verify no interactions")
                
                if patient_context.medical_history.chronic_conditions:
                    warnings.append("Patient has chronic conditions - ensure treatment compatibility")
        
        # Mapping type warnings
        mapping_type = mapping_result.get('mapping_type', '')
        if mapping_type == 'suggested':
            warnings.append("AI-suggested mapping - clinical validation recommended")
        
        return warnings
    
    def _analyze_context_considerations(self, mapping_result: Dict[str, Any], 
                                      patient_context: Any = None) -> Dict[str, Any]:
        """Analyze context-specific considerations"""
        considerations = {
            'demographic_factors': [],
            'medical_factors': [],
            'cultural_factors': [],
            'lifestyle_factors': [],
            'treatment_modifications': []
        }
        
        if not patient_context:
            return considerations
        
        # Demographic considerations
        if hasattr(patient_context, 'age') and patient_context.age:
            considerations['demographic_factors'].append({
                'factor': 'Age',
                'value': patient_context.age,
                'implication': self._get_age_implication(patient_context.age)
            })
        
        if hasattr(patient_context, 'gender'):
            considerations['demographic_factors'].append({
                'factor': 'Gender',
                'value': patient_context.gender.value if patient_context.gender else 'not_specified',
                'implication': 'Gender-specific treatment protocols may apply'
            })
        
        # Medical considerations
        if hasattr(patient_context, 'medical_history'):
            if patient_context.medical_history.chronic_conditions:
                considerations['medical_factors'].append({
                    'factor': 'Chronic Conditions',
                    'value': len(patient_context.medical_history.chronic_conditions),
                    'implication': 'Treatment approach modified for comorbidities'
                })
        
        # Cultural considerations
        if hasattr(patient_context, 'cultural_background'):
            considerations['cultural_factors'].append({
                'factor': 'Cultural Background',
                'value': patient_context.cultural_background.value if patient_context.cultural_background else 'unknown',
                'implication': 'Traditional medicine system selection culturally aligned'
            })
        
        return considerations
    
    def _calculate_feature_importance(self, attributions: List[FeatureAttribution]) -> Dict[str, float]:
        """Calculate relative importance of each feature"""
        importance = {}
        
        for attr in attributions:
            weighted_contribution = attr.contribution_score * attr.weight
            importance[attr.feature_name] = weighted_contribution
        
        # Normalize to percentages
        total_importance = sum(importance.values())
        if total_importance > 0:
            importance = {k: (v / total_importance) for k, v in importance.items()}
        
        return dict(sorted(importance.items(), key=lambda x: x[1], reverse=True))
    
    def _get_age_implication(self, age: int) -> str:
        """Get age-specific treatment implications"""
        if age < 12:
            return "Pediatric dosing and gentle treatment methods required"
        elif age < 18:
            return "Adolescent physiology considerations for treatment selection"
        elif age < 65:
            return "Standard adult treatment protocols applicable"
        elif age < 80:
            return "Senior adult considerations for dosing and monitoring"
        else:
            return "Geriatric protocols with enhanced safety monitoring required"
    
    def generate_confidence_explanation(self, confidence: float) -> Dict[str, str]:
        """Generate human-readable explanation for confidence score"""
        level = self._determine_confidence_level(confidence)
        
        explanations = {
            ConfidenceLevel.VERY_HIGH: {
                "level": "Very High Confidence",
                "meaning": "Strong evidence supports this mapping with multiple confirming factors",
                "recommendation": "Suitable for clinical use with standard verification",
                "color": "#28a745"  # Green
            },
            ConfidenceLevel.HIGH: {
                "level": "High Confidence", 
                "meaning": "Good evidence supports this mapping with most factors aligned",
                "recommendation": "Appropriate for use with routine clinical oversight",
                "color": "#6cb2eb"  # Light blue
            },
            ConfidenceLevel.MEDIUM: {
                "level": "Medium Confidence",
                "meaning": "Moderate evidence with some supporting factors",
                "recommendation": "Consider additional verification or expert consultation",
                "color": "#ffc107"  # Yellow
            },
            ConfidenceLevel.LOW: {
                "level": "Low Confidence",
                "meaning": "Limited evidence or conflicting factors identified",
                "recommendation": "Requires expert review before clinical application",
                "color": "#fd7e14"  # Orange
            },
            ConfidenceLevel.VERY_LOW: {
                "level": "Very Low Confidence",
                "meaning": "Insufficient evidence or significant concerns identified",
                "recommendation": "Not recommended without extensive expert validation",
                "color": "#dc3545"  # Red
            }
        }
        
        return explanations.get(level, explanations[ConfidenceLevel.MEDIUM])

class ExplanationVisualizer:
    """
    Generate visualizations for explainable AI insights
    """
    
    def generate_feature_attribution_chart(self, attributions: List[FeatureAttribution]) -> Dict[str, Any]:
        """Generate data for feature attribution bar chart"""
        chart_data = {
            'type': 'bar',
            'labels': [attr.feature_name for attr in attributions],
            'datasets': [{
                'label': 'Feature Contribution',
                'data': [attr.contribution_score * attr.weight for attr in attributions],
                'backgroundColor': [
                    '#4CAF50' if score > 0.5 else '#FFC107' if score > 0.3 else '#FF5722'
                    for score in [attr.contribution_score for attr in attributions]
                ]
            }],
            'options': {
                'responsive': True,
                'scales': {
                    'y': {
                        'beginAtZero': True,
                        'max': 1.0,
                        'title': {'display': True, 'text': 'Contribution Score'}
                    }
                },
                'plugins': {
                    'title': {'display': True, 'text': 'Feature Attribution Analysis'},
                    'legend': {'display': False}
                }
            }
        }
        return chart_data
    
    def generate_confidence_gauge(self, confidence: float) -> Dict[str, Any]:
        """Generate data for confidence gauge chart"""
        return {
            'type': 'doughnut',
            'data': {
                'datasets': [{
                    'data': [confidence, 1 - confidence],
                    'backgroundColor': ['#28a745', '#e9ecef'],
                    'borderWidth': 0
                }]
            },
            'options': {
                'responsive': True,
                'circumference': 180,
                'rotation': 270,
                'cutout': '80%',
                'plugins': {
                    'legend': {'display': False},
                    'tooltip': {'enabled': False}
                }
            }
        }
    
    def generate_decision_pathway_timeline(self, pathway: List[DecisionPathway]) -> List[Dict[str, Any]]:
        """Generate timeline data for decision pathway"""
        timeline_data = []
        
        for i, step in enumerate(pathway):
            timeline_data.append({
                'step': step.step_number,
                'title': step.action.replace('_', ' ').title(),
                'description': step.reasoning,
                'confidence_impact': step.confidence_impact,
                'status': 'completed',
                'details': {
                    'input': step.input_data,
                    'output': step.output_data,
                    'alternatives': step.alternatives_considered
                }
            })
        
        return timeline_data
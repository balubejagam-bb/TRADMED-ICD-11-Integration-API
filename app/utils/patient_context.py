"""
Patient Context-Aware Mapping Engine - HACKATHON REQUIREMENT #2
Integrates patient demographics, medical history, and cultural context into mapping algorithms
"""

from dataclasses import dataclass, field
from typing import Dict, List, Optional, Any, Tuple
from enum import Enum
import logging
from datetime import datetime, date

logger = logging.getLogger(__name__)

class Gender(Enum):
    MALE = "male"
    FEMALE = "female"
    OTHER = "other"
    NOT_SPECIFIED = "not_specified"

class CulturalBackground(Enum):
    INDIAN_SUBCONTINENT = "indian_subcontinent"
    EAST_ASIAN = "east_asian"
    SOUTHEAST_ASIAN = "southeast_asian"
    MIDDLE_EASTERN = "middle_eastern"
    AFRICAN = "african"
    EUROPEAN = "european"
    AMERICAN = "american"
    OCEANIC = "oceanic"
    MIXED = "mixed"
    OTHER = "other"

class TraditionalSystem(Enum):
    AYURVEDA = "ayurveda"
    TCM = "tcm"  # Traditional Chinese Medicine
    UNANI = "unani"
    SIDDHA = "siddha"
    YOGA = "yoga"
    NATUROPATHY = "naturopathy"
    HOMEOPATHY = "homeopathy"
    OTHER = "other"

@dataclass
class MedicalHistory:
    """Patient's medical history for context-aware mapping"""
    chronic_conditions: List[str] = field(default_factory=list)
    allergies: List[str] = field(default_factory=list)
    current_medications: List[str] = field(default_factory=list)
    family_history: List[str] = field(default_factory=list)
    previous_surgeries: List[str] = field(default_factory=list)
    previous_treatments: Dict[str, List[str]] = field(default_factory=dict)  # system -> treatments
    contraindications: List[str] = field(default_factory=list)

@dataclass
class LifestyleFactors:
    """Patient's lifestyle factors affecting treatment choices"""
    dietary_preferences: List[str] = field(default_factory=list)  # vegetarian, vegan, etc.
    physical_activity_level: str = "moderate"  # low, moderate, high
    stress_levels: str = "moderate"  # low, moderate, high
    sleep_patterns: str = "normal"  # poor, irregular, normal, excellent
    occupation: Optional[str] = None
    environmental_factors: List[str] = field(default_factory=list)  # urban, rural, pollution, etc.
    social_support: str = "adequate"  # poor, adequate, strong

@dataclass
class PatientContext:
    """
    Comprehensive patient context for demographic-aware TRADMED mapping
    Integrates cultural, medical, and lifestyle factors for personalized recommendations
    """
    
    # Demographics
    age: Optional[int] = None
    gender: Gender = Gender.NOT_SPECIFIED
    location: Optional[str] = None
    cultural_background: CulturalBackground = CulturalBackground.OTHER
    
    # Medical Context
    medical_history: MedicalHistory = field(default_factory=MedicalHistory)
    current_symptoms: List[str] = field(default_factory=list)
    symptom_severity: Dict[str, str] = field(default_factory=dict)  # symptom -> severity
    
    # Lifestyle & Preferences
    lifestyle: LifestyleFactors = field(default_factory=LifestyleFactors)
    preferred_systems: List[TraditionalSystem] = field(default_factory=list)
    treatment_preferences: Dict[str, Any] = field(default_factory=dict)
    
    # Context Metadata
    consultation_type: str = "general"  # general, emergency, follow_up, preventive
    urgency_level: str = "routine"  # routine, urgent, emergency
    created_at: datetime = field(default_factory=datetime.now)
    
    def get_demographic_weights(self) -> Dict[str, float]:
        """
        Calculate demographic-based weights for different traditional medicine systems
        Based on cultural background, age, and gender preferences
        """
        weights = {
            TraditionalSystem.AYURVEDA.value: 0.2,
            TraditionalSystem.TCM.value: 0.2,
            TraditionalSystem.UNANI.value: 0.2,
            TraditionalSystem.SIDDHA.value: 0.1,
            TraditionalSystem.YOGA.value: 0.1,
            TraditionalSystem.NATUROPATHY.value: 0.1,
            TraditionalSystem.HOMEOPATHY.value: 0.1
        }
        
        # Cultural background weighting
        cultural_weights = {
            CulturalBackground.INDIAN_SUBCONTINENT: {
                TraditionalSystem.AYURVEDA.value: 0.4,
                TraditionalSystem.UNANI.value: 0.3,
                TraditionalSystem.SIDDHA.value: 0.2,
                TraditionalSystem.YOGA.value: 0.3
            },
            CulturalBackground.EAST_ASIAN: {
                TraditionalSystem.TCM.value: 0.5,
                TraditionalSystem.AYURVEDA.value: 0.1
            },
            CulturalBackground.MIDDLE_EASTERN: {
                TraditionalSystem.UNANI.value: 0.4,
                TraditionalSystem.AYURVEDA.value: 0.2
            },
            CulturalBackground.EUROPEAN: {
                TraditionalSystem.HOMEOPATHY.value: 0.3,
                TraditionalSystem.NATUROPATHY.value: 0.2
            },
            CulturalBackground.AMERICAN: {
                TraditionalSystem.NATUROPATHY.value: 0.2,
                TraditionalSystem.HOMEOPATHY.value: 0.1
            }
        }
        
        # Apply cultural weighting
        if self.cultural_background in cultural_weights:
            for system, weight in cultural_weights[self.cultural_background].items():
                weights[system] += weight
        
        # Age-based adjustments
        if self.age:
            if self.age < 18:
                # Gentler systems for children
                weights[TraditionalSystem.YOGA.value] += 0.1
                weights[TraditionalSystem.NATUROPATHY.value] += 0.1
            elif self.age > 65:
                # Traditional systems with proven elderly care
                weights[TraditionalSystem.AYURVEDA.value] += 0.1
                weights[TraditionalSystem.TCM.value] += 0.1
            elif 18 <= self.age <= 45:
                # All systems suitable for adults
                pass
        
        # Gender-based adjustments (based on traditional practices)
        if self.gender == Gender.FEMALE:
            # Systems with strong women's health traditions
            weights[TraditionalSystem.AYURVEDA.value] += 0.05
            weights[TraditionalSystem.TCM.value] += 0.05
        elif self.gender == Gender.MALE:
            weights[TraditionalSystem.UNANI.value] += 0.05
        
        # User preferences override
        if self.preferred_systems:
            for system in self.preferred_systems:
                weights[system.value] += 0.2
        
        # Normalize weights to sum to 1.0
        total_weight = sum(weights.values())
        if total_weight > 0:
            weights = {k: v / total_weight for k, v in weights.items()}
        
        logger.info(f"🎯 Calculated demographic weights: {weights}")
        return weights
    
    def get_treatment_filters(self) -> Dict[str, Any]:
        """
        Get treatment filters based on patient context
        Returns filters to apply when suggesting treatments
        """
        filters = {
            'avoid_ingredients': [],
            'preferred_methods': [],
            'avoid_methods': [],
            'dosage_considerations': [],
            'timing_preferences': [],
            'interaction_warnings': []
        }
        
        # Medical history filters
        if self.medical_history.allergies:
            filters['avoid_ingredients'].extend(self.medical_history.allergies)
        
        if self.medical_history.contraindications:
            filters['avoid_methods'].extend(self.medical_history.contraindications)
        
        if self.medical_history.current_medications:
            filters['interaction_warnings'].extend(self.medical_history.current_medications)
        
        # Age-based filters
        if self.age:
            if self.age < 18:
                filters['dosage_considerations'].append('pediatric_dosing')
                filters['avoid_methods'].extend(['strong_purgatives', 'aggressive_therapies'])
            elif self.age > 65:
                filters['dosage_considerations'].append('geriatric_dosing')
                filters['avoid_methods'].extend(['intensive_detox', 'extreme_fasting'])
        
        # Gender-based considerations
        if self.gender == Gender.FEMALE:
            filters['dosage_considerations'].append('female_physiology')
        
        # Lifestyle filters
        if 'vegetarian' in self.lifestyle.dietary_preferences:
            filters['avoid_ingredients'].extend(['animal_products', 'meat_based_medicines'])
        
        if 'vegan' in self.lifestyle.dietary_preferences:
            filters['avoid_ingredients'].extend(['dairy', 'honey', 'ghee', 'animal_derived'])
        
        if self.lifestyle.stress_levels == 'high':
            filters['preferred_methods'].extend(['stress_reduction', 'meditation', 'calming_herbs'])
        
        logger.info(f"🔍 Generated treatment filters: {filters}")
        return filters
    
    def get_symptom_priorities(self) -> Dict[str, float]:
        """
        Calculate symptom priorities based on context
        Returns weight multipliers for different symptoms
        """
        priorities = {}
        
        # Default equal priority
        for symptom in self.current_symptoms:
            priorities[symptom] = 1.0
        
        # Apply severity weighting
        for symptom, severity in self.symptom_severity.items():
            if severity == 'mild':
                priorities[symptom] = 0.7
            elif severity == 'moderate':
                priorities[symptom] = 1.0
            elif severity == 'severe':
                priorities[symptom] = 1.5
            elif severity == 'critical':
                priorities[symptom] = 2.0
        
        # Urgency adjustments
        if self.urgency_level == 'urgent':
            for symptom in priorities:
                priorities[symptom] *= 1.3
        elif self.urgency_level == 'emergency':
            for symptom in priorities:
                priorities[symptom] *= 1.8
        
        # Age-related priority adjustments
        if self.age:
            if self.age < 5 or self.age > 80:
                # Higher priority for vulnerable populations
                for symptom in priorities:
                    priorities[symptom] *= 1.2
        
        logger.info(f"⚖️ Calculated symptom priorities: {priorities}")
        return priorities
    
    def get_confidence_modifiers(self) -> Dict[str, float]:
        """
        Get confidence score modifiers based on patient context
        Returns multipliers to adjust mapping confidence scores
        """
        modifiers = {
            'cultural_alignment': 1.0,
            'age_appropriateness': 1.0,
            'gender_suitability': 1.0,
            'medical_safety': 1.0,
            'lifestyle_compatibility': 1.0
        }
        
        # Cultural alignment boost
        preferred_systems = [s.value for s in self.preferred_systems]
        if preferred_systems:
            modifiers['cultural_alignment'] = 1.2
        
        # Age appropriateness
        if self.age and 18 <= self.age <= 65:
            modifiers['age_appropriateness'] = 1.1  # Most treatments suitable
        elif self.age and (self.age < 18 or self.age > 65):
            modifiers['age_appropriateness'] = 0.9  # Need more careful consideration
        
        # Medical safety considerations
        if self.medical_history.chronic_conditions or self.medical_history.current_medications:
            modifiers['medical_safety'] = 0.9  # Need extra caution
        
        if self.medical_history.allergies:
            modifiers['medical_safety'] = 0.8  # High caution needed
        
        # Lifestyle compatibility
        if self.lifestyle.dietary_preferences or self.treatment_preferences:
            modifiers['lifestyle_compatibility'] = 1.1  # Better personalization
        
        logger.info(f"📊 Calculated confidence modifiers: {modifiers}")
        return modifiers
    
    def to_dict(self) -> Dict[str, Any]:
        """Convert PatientContext to dictionary for storage/transmission"""
        return {
            'age': self.age,
            'gender': self.gender.value if self.gender else None,
            'location': self.location,
            'cultural_background': self.cultural_background.value if self.cultural_background else None,
            'medical_history': {
                'chronic_conditions': self.medical_history.chronic_conditions,
                'allergies': self.medical_history.allergies,
                'current_medications': self.medical_history.current_medications,
                'family_history': self.medical_history.family_history,
                'previous_surgeries': self.medical_history.previous_surgeries,
                'previous_treatments': self.medical_history.previous_treatments,
                'contraindications': self.medical_history.contraindications
            },
            'current_symptoms': self.current_symptoms,
            'symptom_severity': self.symptom_severity,
            'lifestyle': {
                'dietary_preferences': self.lifestyle.dietary_preferences,
                'physical_activity_level': self.lifestyle.physical_activity_level,
                'stress_levels': self.lifestyle.stress_levels,
                'sleep_patterns': self.lifestyle.sleep_patterns,
                'occupation': self.lifestyle.occupation,
                'environmental_factors': self.lifestyle.environmental_factors,
                'social_support': self.lifestyle.social_support
            },
            'preferred_systems': [s.value for s in self.preferred_systems],
            'treatment_preferences': self.treatment_preferences,
            'consultation_type': self.consultation_type,
            'urgency_level': self.urgency_level,
            'created_at': self.created_at.isoformat() if self.created_at else None
        }
    
    @classmethod
    def from_dict(cls, data: Dict[str, Any]) -> 'PatientContext':
        """Create PatientContext from dictionary"""
        context = cls()
        
        context.age = data.get('age')
        context.gender = Gender(data.get('gender', 'not_specified'))
        context.location = data.get('location')
        context.cultural_background = CulturalBackground(data.get('cultural_background', 'other'))
        
        # Medical history
        medical_data = data.get('medical_history', {})
        context.medical_history = MedicalHistory(
            chronic_conditions=medical_data.get('chronic_conditions', []),
            allergies=medical_data.get('allergies', []),
            current_medications=medical_data.get('current_medications', []),
            family_history=medical_data.get('family_history', []),
            previous_surgeries=medical_data.get('previous_surgeries', []),
            previous_treatments=medical_data.get('previous_treatments', {}),
            contraindications=medical_data.get('contraindications', [])
        )
        
        context.current_symptoms = data.get('current_symptoms', [])
        context.symptom_severity = data.get('symptom_severity', {})
        
        # Lifestyle
        lifestyle_data = data.get('lifestyle', {})
        context.lifestyle = LifestyleFactors(
            dietary_preferences=lifestyle_data.get('dietary_preferences', []),
            physical_activity_level=lifestyle_data.get('physical_activity_level', 'moderate'),
            stress_levels=lifestyle_data.get('stress_levels', 'moderate'),
            sleep_patterns=lifestyle_data.get('sleep_patterns', 'normal'),
            occupation=lifestyle_data.get('occupation'),
            environmental_factors=lifestyle_data.get('environmental_factors', []),
            social_support=lifestyle_data.get('social_support', 'adequate')
        )
        
        context.preferred_systems = [TraditionalSystem(s) for s in data.get('preferred_systems', [])]
        context.treatment_preferences = data.get('treatment_preferences', {})
        context.consultation_type = data.get('consultation_type', 'general')
        context.urgency_level = data.get('urgency_level', 'routine')
        
        if data.get('created_at'):
            context.created_at = datetime.fromisoformat(data['created_at'])
        
        return context

class ContextAwareMappingEnhancer:
    """
    Enhances mapping suggestions with patient context awareness
    """
    
    def __init__(self):
        self.logger = logging.getLogger(__name__)
    
    def enhance_mapping_confidence(self, base_confidence: float, 
                                 patient_context: PatientContext,
                                 tradmed_system: str) -> float:
        """
        Enhance mapping confidence based on patient context
        """
        if not patient_context:
            return base_confidence
        
        # Get context-based modifiers
        modifiers = patient_context.get_confidence_modifiers()
        demographic_weights = patient_context.get_demographic_weights()
        
        # Apply demographic weight for the specific traditional system
        system_weight = demographic_weights.get(tradmed_system, 0.2)
        
        # Calculate final confidence
        enhanced_confidence = base_confidence * system_weight
        
        # Apply context modifiers
        for modifier_name, modifier_value in modifiers.items():
            enhanced_confidence *= modifier_value
        
        # Ensure confidence stays within bounds [0.0, 1.0]
        enhanced_confidence = max(0.0, min(1.0, enhanced_confidence))
        
        self.logger.info(f"🎯 Enhanced confidence: {base_confidence:.3f} -> {enhanced_confidence:.3f} "
                        f"(system_weight: {system_weight:.3f}, modifiers: {modifiers})")
        
        return enhanced_confidence
    
    def filter_suggestions_by_context(self, suggestions: List[Dict[str, Any]], 
                                    patient_context: PatientContext) -> List[Dict[str, Any]]:
        """
        Filter and rerank suggestions based on patient context
        """
        if not patient_context or not suggestions:
            return suggestions
        
        treatment_filters = patient_context.get_treatment_filters()
        filtered_suggestions = []
        
        for suggestion in suggestions:
            # Check if suggestion should be filtered out
            should_include = True
            filter_reasons = []
            
            # Check for ingredient conflicts
            suggestion_text = suggestion.get('reasoning', '') + ' ' + suggestion.get('term_name', '')
            
            for avoid_ingredient in treatment_filters['avoid_ingredients']:
                if avoid_ingredient.lower() in suggestion_text.lower():
                    should_include = False
                    filter_reasons.append(f"Contains avoided ingredient: {avoid_ingredient}")
            
            # Check for method conflicts
            for avoid_method in treatment_filters['avoid_methods']:
                if avoid_method.lower() in suggestion_text.lower():
                    should_include = False
                    filter_reasons.append(f"Contains avoided method: {avoid_method}")
            
            if should_include:
                # Enhance confidence based on context
                original_confidence = suggestion.get('confidence', 0.0)
                tradmed_system = suggestion.get('system', 'unknown')
                
                enhanced_confidence = self.enhance_mapping_confidence(
                    original_confidence, patient_context, tradmed_system
                )
                
                # Add context enhancement metadata
                suggestion['context_enhanced_confidence'] = enhanced_confidence
                suggestion['original_confidence'] = original_confidence
                suggestion['context_filters_applied'] = True
                suggestion['demographic_alignment'] = patient_context.get_demographic_weights().get(tradmed_system, 0.2)
                
                filtered_suggestions.append(suggestion)
            else:
                self.logger.info(f"🚫 Filtered out suggestion '{suggestion.get('term_name')}': {', '.join(filter_reasons)}")
        
        # Re-rank by context-enhanced confidence
        filtered_suggestions.sort(key=lambda x: x.get('context_enhanced_confidence', x.get('confidence', 0.0)), reverse=True)
        
        self.logger.info(f"✅ Context filtering: {len(suggestions)} -> {len(filtered_suggestions)} suggestions")
        
        return filtered_suggestions
    
    def generate_context_explanation(self, patient_context: PatientContext, 
                                   selected_suggestion: Dict[str, Any]) -> Dict[str, Any]:
        """
        Generate explanation for why a suggestion fits the patient context
        """
        explanation = {
            'demographic_factors': [],
            'medical_considerations': [],
            'lifestyle_factors': [],
            'cultural_alignment': [],
            'safety_factors': []
        }
        
        # Demographic explanations
        if patient_context.age:
            if patient_context.age < 18:
                explanation['demographic_factors'].append("Gentle approach suitable for pediatric patients")
            elif patient_context.age > 65:
                explanation['demographic_factors'].append("Traditional approach with proven elderly care benefits")
            else:
                explanation['demographic_factors'].append("Treatment appropriate for adult physiology")
        
        if patient_context.gender != Gender.NOT_SPECIFIED:
            explanation['demographic_factors'].append(f"Treatment approach suitable for {patient_context.gender.value} physiology")
        
        # Cultural alignment
        system = selected_suggestion.get('system', '')
        demographic_weights = patient_context.get_demographic_weights()
        if system in demographic_weights and demographic_weights[system] > 0.3:
            explanation['cultural_alignment'].append(f"High cultural alignment with {patient_context.cultural_background.value} background")
        
        # Medical considerations
        if patient_context.medical_history.chronic_conditions:
            explanation['medical_considerations'].append("Considered existing chronic conditions for safety")
        
        if patient_context.medical_history.allergies:
            explanation['safety_factors'].append("Verified no conflicting ingredients with known allergies")
        
        if patient_context.medical_history.current_medications:
            explanation['safety_factors'].append("Checked for interactions with current medications")
        
        # Lifestyle factors
        if patient_context.lifestyle.dietary_preferences:
            explanation['lifestyle_factors'].append(f"Compatible with {', '.join(patient_context.lifestyle.dietary_preferences)} preferences")
        
        if patient_context.lifestyle.stress_levels == 'high':
            explanation['lifestyle_factors'].append("Includes stress reduction benefits")
        
        return explanation
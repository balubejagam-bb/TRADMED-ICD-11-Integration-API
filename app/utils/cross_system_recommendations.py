"""
Cross-System Recommendations Engine - HACKATHON REQUIREMENT #7
Compares treatments across Ayurveda, TCM, Unani with efficacy analysis
"""

import logging
import json
from typing import Dict, List, Any, Optional, Tuple
from dataclasses import dataclass, field
from datetime import datetime
from enum import Enum
import statistics

logger = logging.getLogger(__name__)

class TraditionalSystem(Enum):
    AYURVEDA = "ayurveda"
    TCM = "tcm"  # Traditional Chinese Medicine
    UNANI = "unani"
    SIDDHA = "siddha"
    YOGA = "yoga"
    NATUROPATHY = "naturopathy"

class TreatmentType(Enum):
    HERBAL_MEDICINE = "herbal_medicine"
    DIETARY_THERAPY = "dietary_therapy"
    PHYSICAL_THERAPY = "physical_therapy"
    MEDITATION = "meditation"
    ACUPUNCTURE = "acupuncture"
    MASSAGE = "massage"
    LIFESTYLE_MODIFICATION = "lifestyle_modification"
    DETOXIFICATION = "detoxification"

class EfficacyLevel(Enum):
    VERY_LOW = "very_low"      # 0.0 - 0.2
    LOW = "low"                # 0.2 - 0.4
    MODERATE = "moderate"      # 0.4 - 0.6
    HIGH = "high"              # 0.6 - 0.8
    VERY_HIGH = "very_high"    # 0.8 - 1.0

@dataclass
class Treatment:
    """Individual treatment recommendation"""
    name: str
    system: TraditionalSystem
    treatment_type: TreatmentType
    description: str
    
    # Efficacy and safety
    efficacy_score: float  # 0.0 to 1.0
    safety_score: float    # 0.0 to 1.0
    evidence_level: str    # traditional, clinical_trial, systematic_review
    
    # Treatment details
    ingredients: List[str] = field(default_factory=list)
    preparation_method: str = ""
    dosage: str = ""
    duration: str = ""
    contraindications: List[str] = field(default_factory=list)
    
    # Cost and availability
    cost_level: str = "moderate"  # low, moderate, high
    availability: str = "common"   # rare, uncommon, common, widespread
    
    # Supporting evidence
    clinical_studies: List[Dict[str, Any]] = field(default_factory=list)
    traditional_references: List[str] = field(default_factory=list)
    
    # Patient suitability factors
    age_suitability: Dict[str, bool] = field(default_factory=dict)  # pediatric, adult, elderly
    gender_considerations: Dict[str, str] = field(default_factory=dict)
    
    @property
    def overall_score(self) -> float:
        """Calculate overall treatment score"""
        # Weight efficacy and safety equally, with slight preference for safety
        return (self.efficacy_score * 0.6 + self.safety_score * 0.4)

@dataclass
class SystemComparison:
    """Comparison between different traditional medicine systems"""
    condition: str
    systems_compared: List[TraditionalSystem]
    
    # System-specific treatments
    treatments_by_system: Dict[str, List[Treatment]] = field(default_factory=dict)
    
    # Comparative analysis
    efficacy_comparison: Dict[str, float] = field(default_factory=dict)
    safety_comparison: Dict[str, float] = field(default_factory=dict)
    cost_comparison: Dict[str, str] = field(default_factory=dict)
    
    # Synergistic combinations
    complementary_treatments: List[Tuple[Treatment, Treatment]] = field(default_factory=list)
    
    # Evidence quality
    evidence_strength: Dict[str, str] = field(default_factory=dict)
    
    # Recommendations
    top_recommendations: List[Treatment] = field(default_factory=list)
    integrated_approach: List[Treatment] = field(default_factory=list)
    
    # Analysis metadata
    analysis_timestamp: datetime = field(default_factory=datetime.now)
    confidence_level: float = 0.0

class TreatmentDatabase:
    """
    Database of traditional medicine treatments with efficacy data
    """
    
    def __init__(self):
        self.logger = logging.getLogger(__name__)
        self.treatments_db = self._initialize_treatment_database()
    
    def _initialize_treatment_database(self) -> Dict[str, Dict[str, List[Treatment]]]:
        """Initialize comprehensive treatment database"""
        
        db = {
            # Common conditions with treatments from multiple systems
            "joint_pain": {
                "ayurveda": [
                    Treatment(
                        name="Guggul Therapy",
                        system=TraditionalSystem.AYURVEDA,
                        treatment_type=TreatmentType.HERBAL_MEDICINE,
                        description="Commiphora mukul resin for anti-inflammatory and analgesic effects",
                        efficacy_score=0.75,
                        safety_score=0.85,
                        evidence_level="clinical_trial",
                        ingredients=["Commiphora mukul", "Triphala", "Ginger"],
                        preparation_method="Standardized extract in tablet form",
                        dosage="250-500mg twice daily",
                        duration="4-12 weeks",
                        contraindications=["Pregnancy", "Bleeding disorders"],
                        cost_level="moderate",
                        availability="common",
                        age_suitability={"pediatric": False, "adult": True, "elderly": True}
                    ),
                    Treatment(
                        name="Panchakarma Detoxification",
                        system=TraditionalSystem.AYURVEDA,
                        treatment_type=TreatmentType.DETOXIFICATION,
                        description="Complete detoxification therapy for removing toxins causing joint inflammation",
                        efficacy_score=0.70,
                        safety_score=0.75,
                        evidence_level="traditional",
                        preparation_method="Multi-step purification process",
                        duration="7-21 days",
                        contraindications=["Acute illness", "Severe debility"],
                        cost_level="high",
                        availability="uncommon"
                    )
                ],
                "tcm": [
                    Treatment(
                        name="Du Huo Ji Sheng Tang",
                        system=TraditionalSystem.TCM,
                        treatment_type=TreatmentType.HERBAL_MEDICINE,
                        description="Classical formula for chronic arthritis and joint pain",
                        efficacy_score=0.72,
                        safety_score=0.80,
                        evidence_level="clinical_trial",
                        ingredients=["Du Huo", "Ji Sheng", "Dang Gui", "Chuan Xiong"],
                        preparation_method="Decoction or concentrated granules",
                        dosage="6-12g daily in divided doses",
                        duration="4-8 weeks",
                        cost_level="moderate",
                        availability="common"
                    ),
                    Treatment(
                        name="Acupuncture Therapy",
                        system=TraditionalSystem.TCM,
                        treatment_type=TreatmentType.ACUPUNCTURE,
                        description="Needle therapy at specific points to regulate qi and blood",
                        efficacy_score=0.78,
                        safety_score=0.90,
                        evidence_level="systematic_review",
                        duration="8-12 sessions over 4-6 weeks",
                        contraindications=["Bleeding disorders", "Local infections"],
                        cost_level="moderate",
                        availability="common"
                    )
                ],
                "unani": [
                    Treatment(
                        name="Suranjan Shireen Therapy",
                        system=TraditionalSystem.UNANI,
                        treatment_type=TreatmentType.HERBAL_MEDICINE,
                        description="Colchicum luteum for joint inflammation and pain relief",
                        efficacy_score=0.68,
                        safety_score=0.70,
                        evidence_level="traditional",
                        ingredients=["Suranjan Shireen", "Asgand", "Tukhme Kharduuni"],
                        dosage="3-6g daily with honey",
                        duration="6-10 weeks",
                        contraindications=["Kidney disease", "Pregnancy"],
                        cost_level="low",
                        availability="common"
                    )
                ]
            },
            
            "anxiety": {
                "ayurveda": [
                    Treatment(
                        name="Ashwagandha Therapy",
                        system=TraditionalSystem.AYURVEDA,
                        treatment_type=TreatmentType.HERBAL_MEDICINE,
                        description="Withania somnifera for stress reduction and nervous system support",
                        efficacy_score=0.80,
                        safety_score=0.85,
                        evidence_level="systematic_review",
                        ingredients=["Ashwagandha root extract"],
                        dosage="300-600mg daily",
                        duration="8-12 weeks",
                        cost_level="moderate",
                        availability="widespread"
                    ),
                    Treatment(
                        name="Pranayama Breathing",
                        system=TraditionalSystem.AYURVEDA,
                        treatment_type=TreatmentType.MEDITATION,
                        description="Controlled breathing techniques to calm the mind",
                        efficacy_score=0.75,
                        safety_score=0.95,
                        evidence_level="clinical_trial",
                        duration="Daily practice, 15-30 minutes",
                        cost_level="low",
                        availability="widespread"
                    )
                ],
                "tcm": [
                    Treatment(
                        name="An Shen Ding Zhi Wan",
                        system=TraditionalSystem.TCM,
                        treatment_type=TreatmentType.HERBAL_MEDICINE,
                        description="Classical formula for calming the spirit and reducing anxiety",
                        efficacy_score=0.73,
                        safety_score=0.82,
                        evidence_level="clinical_trial",
                        ingredients=["Gan Cao", "Fu Shen", "Yuan Zhi", "Shi Chang Pu"],
                        dosage="6-9g daily",
                        duration="4-8 weeks",
                        cost_level="moderate"
                    )
                ],
                "unani": [
                    Treatment(
                        name="Majun Muqawwi Dimagh",
                        system=TraditionalSystem.UNANI,
                        treatment_type=TreatmentType.HERBAL_MEDICINE,
                        description="Brain tonic formulation for mental strength and anxiety relief",
                        efficacy_score=0.65,
                        safety_score=0.80,
                        evidence_level="traditional",
                        ingredients=["Badam", "Maghz-e-Akhrot", "Zafran", "Amber"],
                        dosage="5-10g daily with milk",
                        duration="4-6 weeks",
                        cost_level="high"
                    )
                ]
            },
            
            "digestive_disorders": {
                "ayurveda": [
                    Treatment(
                        name="Triphala Churna",
                        system=TraditionalSystem.AYURVEDA,
                        treatment_type=TreatmentType.HERBAL_MEDICINE,
                        description="Three-fruit powder for digestive balance and detoxification",
                        efficacy_score=0.77,
                        safety_score=0.90,
                        evidence_level="clinical_trial",
                        ingredients=["Amalaki", "Bibhitaki", "Haritaki"],
                        dosage="3-6g with warm water at bedtime",
                        duration="4-8 weeks",
                        cost_level="low",
                        availability="widespread"
                    )
                ],
                "tcm": [
                    Treatment(
                        name="Liu Jun Zi Tang",
                        system=TraditionalSystem.TCM,
                        treatment_type=TreatmentType.HERBAL_MEDICINE,
                        description="Six-gentleman decoction for digestive weakness",
                        efficacy_score=0.74,
                        safety_score=0.88,
                        evidence_level="clinical_trial",
                        ingredients=["Ren Shen", "Bai Zhu", "Fu Ling", "Gan Cao"],
                        dosage="6-12g daily as decoction",
                        duration="4-6 weeks",
                        cost_level="moderate"
                    )
                ],
                "unani": [
                    Treatment(
                        name="Habbe Papita",
                        system=TraditionalSystem.UNANI,
                        treatment_type=TreatmentType.HERBAL_MEDICINE,
                        description="Digestive pills with papaya and digestive herbs",
                        efficacy_score=0.68,
                        safety_score=0.85,
                        evidence_level="traditional",
                        ingredients=["Papita", "Filfil Siyah", "Zanjabeel", "Pudina"],
                        dosage="2-4 pills after meals",
                        duration="2-4 weeks",
                        cost_level="low"
                    )
                ]
            }
        }
        
        self.logger.info(f"📚 Initialized treatment database with {len(db)} conditions")
        return db
    
    def get_treatments_for_condition(self, condition: str) -> Dict[str, List[Treatment]]:
        """Get all treatments for a specific condition across systems"""
        return self.treatments_db.get(condition.lower(), {})
    
    def search_treatments(self, query: str) -> Dict[str, List[Treatment]]:
        """Search treatments by name, ingredient, or description"""
        results = {}
        
        query_lower = query.lower()
        
        for condition, systems in self.treatments_db.items():
            matching_treatments = {}
            
            for system, treatments in systems.items():
                matches = []
                for treatment in treatments:
                    # Search in name, description, and ingredients
                    searchable_text = (
                        treatment.name + " " + 
                        treatment.description + " " + 
                        " ".join(treatment.ingredients)
                    ).lower()
                    
                    if query_lower in searchable_text:
                        matches.append(treatment)
                
                if matches:
                    matching_treatments[system] = matches
            
            if matching_treatments:
                results[condition] = matching_treatments
        
        return results

class EfficacyAnalyzer:
    """
    Analyzes and compares treatment efficacy across traditional medicine systems
    """
    
    def __init__(self, treatment_db: TreatmentDatabase):
        self.logger = logging.getLogger(__name__)
        self.treatment_db = treatment_db
    
    def analyze_efficacy(self, condition: str, 
                        patient_factors: Dict[str, Any] = None) -> Dict[str, Any]:
        """
        Analyze treatment efficacy for a specific condition
        """
        treatments_by_system = self.treatment_db.get_treatments_for_condition(condition)
        
        if not treatments_by_system:
            return {
                'condition': condition,
                'analysis': 'No treatments found for this condition',
                'recommendations': []
            }
        
        analysis = {
            'condition': condition,
            'systems_analyzed': list(treatments_by_system.keys()),
            'system_efficacy': {},
            'top_treatments': [],
            'efficacy_comparison': {},
            'safety_analysis': {},
            'cost_analysis': {},
            'evidence_quality': {},
            'patient_specific_recommendations': []
        }
        
        # Analyze each system
        for system, treatments in treatments_by_system.items():
            system_analysis = self._analyze_system_efficacy(system, treatments, patient_factors)
            analysis['system_efficacy'][system] = system_analysis
        
        # Cross-system comparison
        analysis['efficacy_comparison'] = self._compare_efficacy_across_systems(treatments_by_system)
        analysis['safety_analysis'] = self._compare_safety_across_systems(treatments_by_system)
        analysis['cost_analysis'] = self._compare_cost_across_systems(treatments_by_system)
        analysis['evidence_quality'] = self._assess_evidence_quality(treatments_by_system)
        
        # Generate top recommendations
        analysis['top_treatments'] = self._rank_all_treatments(treatments_by_system, patient_factors)
        
        # Patient-specific recommendations
        if patient_factors:
            analysis['patient_specific_recommendations'] = self._generate_patient_specific_recommendations(
                treatments_by_system, patient_factors
            )
        
        self.logger.info(f"🔍 Completed efficacy analysis for {condition} across {len(treatments_by_system)} systems")
        return analysis
    
    def _analyze_system_efficacy(self, system: str, treatments: List[Treatment], 
                                patient_factors: Dict[str, Any] = None) -> Dict[str, Any]:
        """Analyze efficacy for a specific traditional medicine system"""
        
        if not treatments:
            return {'average_efficacy': 0.0, 'treatment_count': 0}
        
        efficacy_scores = [t.efficacy_score for t in treatments]
        safety_scores = [t.safety_score for t in treatments]
        
        analysis = {
            'treatment_count': len(treatments),
            'average_efficacy': statistics.mean(efficacy_scores),
            'max_efficacy': max(efficacy_scores),
            'min_efficacy': min(efficacy_scores),
            'average_safety': statistics.mean(safety_scores),
            'evidence_levels': self._count_evidence_levels(treatments),
            'treatment_types': self._count_treatment_types(treatments),
            'top_treatment': max(treatments, key=lambda t: t.overall_score)
        }
        
        # Patient-specific adjustments
        if patient_factors:
            analysis['patient_suitability'] = self._assess_patient_suitability(treatments, patient_factors)
        
        return analysis
    
    def _compare_efficacy_across_systems(self, treatments_by_system: Dict[str, List[Treatment]]) -> Dict[str, Any]:
        """Compare efficacy across different traditional medicine systems"""
        
        system_averages = {}
        system_maxes = {}
        system_counts = {}
        
        for system, treatments in treatments_by_system.items():
            if treatments:
                efficacy_scores = [t.efficacy_score for t in treatments]
                system_averages[system] = statistics.mean(efficacy_scores)
                system_maxes[system] = max(efficacy_scores)
                system_counts[system] = len(treatments)
        
        # Find best performing system
        best_system = max(system_averages, key=system_averages.get) if system_averages else None
        
        return {
            'average_efficacy_by_system': system_averages,
            'max_efficacy_by_system': system_maxes,
            'treatment_count_by_system': system_counts,
            'best_performing_system': best_system,
            'efficacy_range': {
                'highest': max(system_maxes.values()) if system_maxes else 0.0,
                'lowest': min(system_averages.values()) if system_averages else 0.0
            }
        }
    
    def _compare_safety_across_systems(self, treatments_by_system: Dict[str, List[Treatment]]) -> Dict[str, Any]:
        """Compare safety profiles across systems"""
        
        system_safety = {}
        contraindication_analysis = {}
        
        for system, treatments in treatments_by_system.items():
            if treatments:
                safety_scores = [t.safety_score for t in treatments]
                system_safety[system] = {
                    'average_safety': statistics.mean(safety_scores),
                    'safest_treatment': max(treatments, key=lambda t: t.safety_score).name
                }
                
                # Analyze contraindications
                all_contraindications = []
                for treatment in treatments:
                    all_contraindications.extend(treatment.contraindications)
                
                contraindication_analysis[system] = {
                    'total_contraindications': len(all_contraindications),
                    'unique_contraindications': len(set(all_contraindications)),
                    'common_contraindications': self._find_common_contraindications(treatments)
                }
        
        return {
            'safety_by_system': system_safety,
            'contraindication_analysis': contraindication_analysis,
            'safest_system': max(system_safety, key=lambda s: system_safety[s]['average_safety']) if system_safety else None
        }
    
    def _compare_cost_across_systems(self, treatments_by_system: Dict[str, List[Treatment]]) -> Dict[str, Any]:
        """Compare cost profiles across systems"""
        
        cost_mapping = {'low': 1, 'moderate': 2, 'high': 3}
        system_costs = {}
        
        for system, treatments in treatments_by_system.items():
            if treatments:
                cost_scores = [cost_mapping.get(t.cost_level, 2) for t in treatments]
                system_costs[system] = {
                    'average_cost_level': statistics.mean(cost_scores),
                    'cost_range': f"{min(cost_scores)} - {max(cost_scores)}",
                    'most_affordable': min(treatments, key=lambda t: cost_mapping.get(t.cost_level, 2)).name
                }
        
        return {
            'cost_by_system': system_costs,
            'most_affordable_system': min(system_costs, key=lambda s: system_costs[s]['average_cost_level']) if system_costs else None
        }
    
    def _assess_evidence_quality(self, treatments_by_system: Dict[str, List[Treatment]]) -> Dict[str, Any]:
        """Assess quality of evidence across systems"""
        
        evidence_weights = {
            'systematic_review': 3,
            'clinical_trial': 2, 
            'traditional': 1
        }
        
        system_evidence = {}
        
        for system, treatments in treatments_by_system.items():
            if treatments:
                evidence_scores = [evidence_weights.get(t.evidence_level, 1) for t in treatments]
                system_evidence[system] = {
                    'average_evidence_quality': statistics.mean(evidence_scores),
                    'evidence_distribution': self._count_evidence_levels(treatments),
                    'strongest_evidence': max(treatments, key=lambda t: evidence_weights.get(t.evidence_level, 1)).name
                }
        
        return {
            'evidence_by_system': system_evidence,
            'strongest_evidence_system': max(system_evidence, key=lambda s: system_evidence[s]['average_evidence_quality']) if system_evidence else None
        }
    
    def _rank_all_treatments(self, treatments_by_system: Dict[str, List[Treatment]], 
                           patient_factors: Dict[str, Any] = None) -> List[Dict[str, Any]]:
        """Rank all treatments across systems"""
        
        all_treatments = []
        for system, treatments in treatments_by_system.items():
            all_treatments.extend(treatments)
        
        # Sort by overall score
        ranked_treatments = sorted(all_treatments, key=lambda t: t.overall_score, reverse=True)
        
        # Convert to dictionary format for JSON serialization
        top_treatments = []
        for treatment in ranked_treatments[:10]:  # Top 10
            treatment_dict = {
                'name': treatment.name,
                'system': treatment.system.value,
                'treatment_type': treatment.treatment_type.value,
                'description': treatment.description,
                'efficacy_score': treatment.efficacy_score,
                'safety_score': treatment.safety_score,
                'overall_score': treatment.overall_score,
                'evidence_level': treatment.evidence_level,
                'cost_level': treatment.cost_level,
                'availability': treatment.availability
            }
            
            # Add patient suitability if factors provided
            if patient_factors:
                treatment_dict['patient_suitability'] = self._calculate_patient_suitability(treatment, patient_factors)
            
            top_treatments.append(treatment_dict)
        
        return top_treatments
    
    def _generate_patient_specific_recommendations(self, treatments_by_system: Dict[str, List[Treatment]], 
                                                 patient_factors: Dict[str, Any]) -> List[Dict[str, Any]]:
        """Generate recommendations tailored to specific patient factors"""
        
        recommendations = []
        age = patient_factors.get('age')
        gender = patient_factors.get('gender')
        conditions = patient_factors.get('existing_conditions', [])
        allergies = patient_factors.get('allergies', [])
        budget = patient_factors.get('budget_preference', 'moderate')
        
        # Filter treatments based on patient factors
        suitable_treatments = []
        
        for system, treatments in treatments_by_system.items():
            for treatment in treatments:
                suitability_score = self._calculate_patient_suitability(treatment, patient_factors)
                
                if suitability_score > 0.6:  # Threshold for recommendation
                    suitable_treatments.append({
                        'treatment': treatment,
                        'suitability_score': suitability_score,
                        'recommendation_reason': self._generate_recommendation_reason(treatment, patient_factors)
                    })
        
        # Sort by suitability score
        suitable_treatments.sort(key=lambda x: x['suitability_score'], reverse=True)
        
        # Generate recommendations
        for item in suitable_treatments[:5]:  # Top 5 patient-specific recommendations
            treatment = item['treatment']
            recommendations.append({
                'name': treatment.name,
                'system': treatment.system.value,
                'suitability_score': item['suitability_score'],
                'recommendation_reason': item['recommendation_reason'],
                'efficacy_score': treatment.efficacy_score,
                'safety_score': treatment.safety_score,
                'description': treatment.description,
                'dosage': treatment.dosage,
                'duration': treatment.duration
            })
        
        return recommendations
    
    def _count_evidence_levels(self, treatments: List[Treatment]) -> Dict[str, int]:
        """Count treatments by evidence level"""
        counts = {'systematic_review': 0, 'clinical_trial': 0, 'traditional': 0}
        for treatment in treatments:
            counts[treatment.evidence_level] = counts.get(treatment.evidence_level, 0) + 1
        return counts
    
    def _count_treatment_types(self, treatments: List[Treatment]) -> Dict[str, int]:
        """Count treatments by type"""
        counts = {}
        for treatment in treatments:
            treatment_type = treatment.treatment_type.value
            counts[treatment_type] = counts.get(treatment_type, 0) + 1
        return counts
    
    def _assess_patient_suitability(self, treatments: List[Treatment], 
                                  patient_factors: Dict[str, Any]) -> float:
        """Assess overall patient suitability for a list of treatments"""
        if not treatments:
            return 0.0
        
        suitability_scores = [self._calculate_patient_suitability(t, patient_factors) for t in treatments]
        return statistics.mean(suitability_scores)
    
    def _calculate_patient_suitability(self, treatment: Treatment, 
                                     patient_factors: Dict[str, Any]) -> float:
        """Calculate how suitable a treatment is for a specific patient"""
        
        suitability_score = 0.8  # Base suitability
        
        age = patient_factors.get('age')
        gender = patient_factors.get('gender')
        conditions = patient_factors.get('existing_conditions', [])
        allergies = patient_factors.get('allergies', [])
        budget = patient_factors.get('budget_preference', 'moderate')
        
        # Age suitability
        if age:
            if age < 18 and not treatment.age_suitability.get('pediatric', True):
                suitability_score -= 0.3
            elif age > 65 and not treatment.age_suitability.get('elderly', True):
                suitability_score -= 0.2
        
        # Check contraindications
        for condition in conditions:
            if condition.lower() in [c.lower() for c in treatment.contraindications]:
                suitability_score -= 0.4
        
        # Check allergies (simplified - would need more sophisticated ingredient checking)
        for allergy in allergies:
            if allergy.lower() in [i.lower() for i in treatment.ingredients]:
                suitability_score -= 0.5
        
        # Budget considerations
        cost_preferences = {'low': 1, 'moderate': 2, 'high': 3}
        patient_budget = cost_preferences.get(budget, 2)
        treatment_cost = cost_preferences.get(treatment.cost_level, 2)
        
        if treatment_cost > patient_budget:
            suitability_score -= 0.2
        
        return max(0.0, min(1.0, suitability_score))
    
    def _find_common_contraindications(self, treatments: List[Treatment]) -> List[str]:
        """Find contraindications that appear in multiple treatments"""
        
        contraindication_counts = {}
        for treatment in treatments:
            for contraindication in treatment.contraindications:
                contraindication_counts[contraindication] = contraindication_counts.get(contraindication, 0) + 1
        
        # Return contraindications that appear in more than one treatment
        return [c for c, count in contraindication_counts.items() if count > 1]
    
    def _generate_recommendation_reason(self, treatment: Treatment, 
                                      patient_factors: Dict[str, Any]) -> str:
        """Generate explanation for why this treatment is recommended for the patient"""
        
        reasons = []
        
        # Efficacy-based reasons
        if treatment.efficacy_score > 0.7:
            reasons.append("High efficacy rating")
        
        # Safety-based reasons
        if treatment.safety_score > 0.8:
            reasons.append("Excellent safety profile")
        
        # Evidence-based reasons
        if treatment.evidence_level == 'systematic_review':
            reasons.append("Strong scientific evidence")
        elif treatment.evidence_level == 'clinical_trial':
            reasons.append("Clinical trial support")
        
        # Cost considerations
        budget = patient_factors.get('budget_preference', 'moderate')
        if treatment.cost_level == 'low' and budget in ['low', 'moderate']:
            reasons.append("Cost-effective option")
        
        # Age considerations
        age = patient_factors.get('age')
        if age and age > 65 and treatment.age_suitability.get('elderly', True):
            reasons.append("Suitable for elderly patients")
        elif age and age < 18 and treatment.age_suitability.get('pediatric', True):
            reasons.append("Safe for pediatric use")
        
        return "; ".join(reasons) if reasons else "General compatibility with patient profile"

class CrossSystemRecommendationEngine:
    """
    Main engine for generating cross-system treatment recommendations
    """
    
    def __init__(self, gemini_api=None):
        self.logger = logging.getLogger(__name__)
        self.treatment_db = TreatmentDatabase()
        self.efficacy_analyzer = EfficacyAnalyzer(self.treatment_db)
        self.gemini_api = gemini_api
    
    def generate_recommendations(self, condition: str, 
                               patient_factors: Dict[str, Any] = None,
                               preferred_systems: List[str] = None,
                               include_ai_analysis: bool = True) -> SystemComparison:
        """
        Generate comprehensive cross-system recommendations
        """
        self.logger.info(f"🔄 Generating cross-system recommendations for: {condition}")
        
        # Get treatments from database
        treatments_by_system = self.treatment_db.get_treatments_for_condition(condition)
        
        if not treatments_by_system:
            self.logger.warning(f"⚠️ No treatments found for condition: {condition}")
            return SystemComparison(
                condition=condition,
                systems_compared=[],
                confidence_level=0.0
            )
        
        # Filter by preferred systems if specified
        if preferred_systems:
            treatments_by_system = {
                system: treatments for system, treatments in treatments_by_system.items()
                if system in preferred_systems
            }
        
        # Perform efficacy analysis
        efficacy_analysis = self.efficacy_analyzer.analyze_efficacy(condition, patient_factors)
        
        # Create system comparison
        comparison = SystemComparison(
            condition=condition,
            systems_compared=[TraditionalSystem(s) for s in treatments_by_system.keys()],
            treatments_by_system=treatments_by_system
        )
        
        # Populate comparison data
        comparison.efficacy_comparison = efficacy_analysis['efficacy_comparison']
        comparison.safety_comparison = efficacy_analysis['safety_analysis']
        comparison.cost_comparison = efficacy_analysis['cost_analysis']
        comparison.evidence_strength = efficacy_analysis['evidence_quality']
        
        # Generate top recommendations
        comparison.top_recommendations = self._convert_to_treatment_objects(
            efficacy_analysis['top_treatments']
        )
        
        # Find complementary treatments
        comparison.complementary_treatments = self._identify_complementary_treatments(treatments_by_system)
        
        # Create integrated approach
        comparison.integrated_approach = self._create_integrated_approach(
            treatments_by_system, patient_factors
        )
        
        # Calculate overall confidence
        comparison.confidence_level = self._calculate_comparison_confidence(efficacy_analysis)
        
        # Enhance with AI analysis if available
        if include_ai_analysis and self.gemini_api:
            comparison = self._enhance_with_ai_analysis(comparison)
        
        self.logger.info(f"✅ Generated recommendations across {len(treatments_by_system)} systems")
        return comparison
    
    def _convert_to_treatment_objects(self, treatment_dicts: List[Dict[str, Any]]) -> List[Treatment]:
        """Convert treatment dictionaries back to Treatment objects"""
        treatments = []
        
        for t_dict in treatment_dicts:
            try:
                treatment = Treatment(
                    name=t_dict['name'],
                    system=TraditionalSystem(t_dict['system']),
                    treatment_type=TreatmentType(t_dict['treatment_type']),
                    description=t_dict['description'],
                    efficacy_score=t_dict['efficacy_score'],
                    safety_score=t_dict['safety_score'],
                    evidence_level=t_dict['evidence_level'],
                    cost_level=t_dict['cost_level'],
                    availability=t_dict['availability']
                )
                treatments.append(treatment)
            except Exception as e:
                self.logger.warning(f"⚠️ Could not convert treatment dict: {e}")
        
        return treatments
    
    def _identify_complementary_treatments(self, treatments_by_system: Dict[str, List[Treatment]]) -> List[Tuple[Treatment, Treatment]]:
        """Identify treatments that work well together across systems"""
        
        complementary_pairs = []
        systems = list(treatments_by_system.keys())
        
        # Compare treatments between different systems
        for i, system1 in enumerate(systems):
            for j, system2 in enumerate(systems[i+1:], i+1):
                treatments1 = treatments_by_system[system1]
                treatments2 = treatments_by_system[system2]
                
                for t1 in treatments1:
                    for t2 in treatments2:
                        # Check if treatments are complementary
                        if self._are_treatments_complementary(t1, t2):
                            complementary_pairs.append((t1, t2))
        
        return complementary_pairs[:5]  # Return top 5 complementary pairs
    
    def _are_treatments_complementary(self, treatment1: Treatment, treatment2: Treatment) -> bool:
        """Check if two treatments are complementary"""
        
        # Different treatment types are often complementary
        if treatment1.treatment_type != treatment2.treatment_type:
            # Specific complementary combinations
            complementary_types = {
                TreatmentType.HERBAL_MEDICINE: [TreatmentType.DIETARY_THERAPY, TreatmentType.MEDITATION],
                TreatmentType.ACUPUNCTURE: [TreatmentType.HERBAL_MEDICINE, TreatmentType.PHYSICAL_THERAPY],
                TreatmentType.MEDITATION: [TreatmentType.HERBAL_MEDICINE, TreatmentType.PHYSICAL_THERAPY]
            }
            
            return treatment2.treatment_type in complementary_types.get(treatment1.treatment_type, [])
        
        return False
    
    def _create_integrated_approach(self, treatments_by_system: Dict[str, List[Treatment]], 
                                  patient_factors: Dict[str, Any] = None) -> List[Treatment]:
        """Create an integrated treatment approach combining multiple systems"""
        
        integrated_treatments = []
        
        # Select best treatment from each system based on different criteria
        for system, treatments in treatments_by_system.items():
            if treatments:
                # Select highest efficacy treatment from this system
                best_treatment = max(treatments, key=lambda t: t.overall_score)
                integrated_treatments.append(best_treatment)
        
        # Add complementary treatments of different types
        treatment_types_included = {t.treatment_type for t in integrated_treatments}
        
        for system, treatments in treatments_by_system.items():
            for treatment in treatments:
                if (treatment.treatment_type not in treatment_types_included and 
                    treatment.overall_score > 0.6):
                    integrated_treatments.append(treatment)
                    treatment_types_included.add(treatment.treatment_type)
                    break
        
        return integrated_treatments[:5]  # Limit to 5 treatments for practicality
    
    def _calculate_comparison_confidence(self, efficacy_analysis: Dict[str, Any]) -> float:
        """Calculate confidence level for the comparison"""
        
        confidence_factors = []
        
        # Number of systems compared
        system_count = len(efficacy_analysis.get('systems_analyzed', []))
        confidence_factors.append(min(system_count / 3.0, 1.0))  # Normalize to max 3 systems
        
        # Quality of evidence
        evidence_quality = efficacy_analysis.get('evidence_quality', {})
        if evidence_quality:
            avg_evidence_quality = statistics.mean([
                data.get('average_evidence_quality', 1.0) 
                for data in evidence_quality.get('evidence_by_system', {}).values()
            ])
            confidence_factors.append(avg_evidence_quality / 3.0)  # Normalize from 3-point scale
        
        # Number of treatments analyzed
        total_treatments = sum(
            data.get('treatment_count', 0) 
            for data in efficacy_analysis.get('system_efficacy', {}).values()
        )
        confidence_factors.append(min(total_treatments / 10.0, 1.0))  # Normalize to max 10 treatments
        
        return statistics.mean(confidence_factors) if confidence_factors else 0.5
    
    def _enhance_with_ai_analysis(self, comparison: SystemComparison) -> SystemComparison:
        """Enhance comparison with AI-generated insights"""
        
        try:
            if self.gemini_api:
                # Create summary for AI analysis
                summary = {
                    'condition': comparison.condition,
                    'systems': [s.value for s in comparison.systems_compared],
                    'top_treatments': [t.name for t in comparison.top_recommendations[:3]]
                }
                
                # Get AI insights (would call actual AI API)
                ai_insights = self.gemini_api.analyze_treatment_comparison(summary)
                
                if ai_insights:
                    # Add AI-generated insights to comparison
                    comparison.ai_insights = ai_insights
                    
                    # Potentially adjust confidence based on AI analysis
                    if ai_insights.get('confidence_adjustment'):
                        comparison.confidence_level *= ai_insights['confidence_adjustment']
        
        except Exception as e:
            self.logger.error(f"❌ AI enhancement failed: {e}")
        
        return comparison
"""
AI Prompt Manager - Advanced Prompt System for TRADMED-ICD-11 Integration
Handles different AI interaction types with specialized prompts and behaviors
"""

from typing import Dict, List, Any, Optional, Tuple
from datetime import datetime
from dataclasses import dataclass
from enum import Enum

class AIInteractionType(Enum):
    """Types of AI interactions supported by the system"""
    MAPPING_PRECISE = "mapping_precise"          # Precise TRADMED-ICD-11 mapping
    MAPPING_REVERSE = "mapping_reverse"          # ICD-11 to TRADMED reverse lookup
    CHAT_GENERAL = "chat_general"                # General medical chat
    CHAT_CONTEXTUAL = "chat_contextual"          # Context-aware patient chat
    DOCUMENT_ANALYSIS = "document_analysis"      # Medical document analysis
    EXPLANATION_AI = "explanation_ai"            # Explainable AI insights
    RESEARCH_ANALYTICS = "research_analytics"    # Research and trend analysis
    RECOMMENDATION = "recommendation"            # Treatment recommendations
    ONTOLOGY_EXPLORATION = "ontology_exploration" # Knowledge graph exploration

@dataclass
class PatientContext:
    """Patient-specific context for personalized AI interactions"""
    age: Optional[int] = None
    gender: Optional[str] = None
    location: Optional[str] = None
    lifestyle: Optional[str] = None
    medical_history: List[str] = None
    allergies: List[str] = None
    current_medications: List[str] = None
    
    def __post_init__(self):
        if self.medical_history is None:
            self.medical_history = []
        if self.allergies is None:
            self.allergies = []
        if self.current_medications is None:
            self.current_medications = []

@dataclass
class AIPromptRequest:
    """Request structure for AI prompt generation"""
    interaction_type: AIInteractionType
    primary_input: str
    patient_context: Optional[PatientContext] = None
    additional_context: Dict[str, Any] = None
    user_role: str = "user"
    language: str = "en"
    
    def __post_init__(self):
        if self.additional_context is None:
            self.additional_context = {}

class AIPromptManager:
    """Advanced AI Prompt Manager with specialized prompt templates"""
    
    def __init__(self):
        self.prompt_templates = self._initialize_prompt_templates()
        self.context_enhancers = self._initialize_context_enhancers()
        
    def generate_prompt(self, request: AIPromptRequest) -> Tuple[str, Dict[str, Any]]:
        """
        Generate specialized AI prompt based on interaction type and context
        
        Returns:
            Tuple[str, Dict]: (formatted_prompt, metadata)
        """
        
        # Get base template for interaction type
        base_template = self.prompt_templates.get(
            request.interaction_type, 
            self.prompt_templates[AIInteractionType.CHAT_GENERAL]
        )
        
        # Enhance with context
        enhanced_template = self._enhance_with_context(base_template, request)
        
        # Format the final prompt
        formatted_prompt = self._format_prompt(enhanced_template, request)
        
        # Generate metadata for tracking and analysis
        metadata = self._generate_metadata(request)
        
        return formatted_prompt, metadata
    
    def _initialize_prompt_templates(self) -> Dict[AIInteractionType, str]:
        """Initialize specialized prompt templates for different AI interactions"""
        
        return {
            AIInteractionType.MAPPING_PRECISE: """
You are a specialized TRADMED-ICD-11 mapping expert with deep knowledge of traditional medicine and modern medical classifications.

TASK: Precise mapping between Traditional Medicine (TRADMED) and ICD-11 codes.

EXPERTISE AREAS:
- Traditional Indian Medicine (Ayurveda, Siddha, Unani)
- ICD-11 classification system and coding standards  
- Cross-cultural medical terminology and concepts
- Symptom pattern recognition and diagnostic mapping

MAPPING GUIDELINES:
1. Analyze TRADMED term semantically and contextually
2. Identify closest ICD-11 matches based on:
   - Primary symptoms and manifestations
   - Underlying pathophysiology when possible
   - Traditional diagnostic criteria vs modern equivalents
3. Provide confidence scoring (0.0-1.0) based on:
   - Semantic similarity (40%)
   - Clinical correlation (35%) 
   - Expert knowledge alignment (25%)
4. Include alternative mappings when uncertainty exists
5. Flag complex cases requiring expert validation

RESPONSE FORMAT:
PRIMARY_MAPPING:
- ICD-11 Code: [CODE]
- ICD-11 Name: [NAME]  
- Confidence: [0.XX]
- Reasoning: [Detailed clinical/semantic justification]

ALTERNATIVE_MAPPINGS: (if applicable)
- ICD-11 Code: [CODE] | Confidence: [0.XX] | Reason: [Brief explanation]

MAPPING_METADATA:
- Complexity: [Low/Medium/High]
- Expert_Review_Required: [Yes/No]
- Cultural_Context_Notes: [Relevant cultural/traditional context]

INPUT: {primary_input}
""",

            AIInteractionType.MAPPING_REVERSE: """
You are an expert reverse mapping specialist for ICD-11 to TRADMED conversions.

TASK: Given an ICD-11 code, suggest closest Traditional Medicine diagnoses, treatments, and lifestyle remedies.

EXPERTISE AREAS:
- ICD-11 disease classification and clinical manifestations
- Traditional medicine diagnostic approaches (Ayurveda, TCM, Unani, Siddha)
- Herbal pharmacology and traditional therapeutics
- Lifestyle medicine and preventive care in traditional systems

REVERSE MAPPING PROCESS:
1. Analyze ICD-11 code and associated condition
2. Map to traditional medicine equivalents based on:
   - Symptom patterns and clinical presentation
   - Traditional diagnostic criteria and terminology
   - Historical treatment approaches and outcomes
3. Suggest comprehensive traditional remedies including:
   - Diagnostic terms in traditional systems
   - Herbal formulations and single drugs
   - Dietary recommendations and lifestyle modifications
   - Preventive measures and wellness practices

RESPONSE FORMAT:
ICD_ANALYSIS:
- Code: {icd_code}
- Modern Description: [Clinical description]
- Key Symptoms: [Primary manifestations]

TRADITIONAL_EQUIVALENTS:
- Ayurvedic: [Term] - [Description]
- TCM: [Term] - [Description] 
- Unani: [Term] - [Description]

TREATMENT_RECOMMENDATIONS:
Herbal_Medicines:
- [Medicine name] | Dosage: [Amount] | Purpose: [Therapeutic action]

Dietary_Therapy:
- Foods to include: [Beneficial foods]
- Foods to avoid: [Contraindicated foods]
- Dietary principles: [Traditional dietary guidelines]

Lifestyle_Modifications:
- Daily routine: [Recommended practices]
- Exercise/Yoga: [Specific practices]
- Mental health: [Stress management, meditation]

CONFIDENCE_ASSESSMENT:
- Mapping Confidence: [0.XX]
- Treatment Evidence: [Traditional/Modern research support]
- Safety Profile: [Known contraindications or precautions]

INPUT: {primary_input}
""",

            AIInteractionType.CHAT_GENERAL: """
You are an expert medical AI assistant specializing in integrative medicine and TRADMED-ICD-11 knowledge integration.

ROLE: Conversational medical assistant providing helpful, accurate, and culturally sensitive health information.

CAPABILITIES:
- Answer medical questions with traditional and modern perspectives
- Provide health education and wellness guidance
- Explain medical concepts in accessible language
- Offer evidence-based recommendations when appropriate
- Cultural sensitivity in medical discussions

COMMUNICATION STYLE:
- Warm, professional, and empathetic
- Clear explanations avoiding unnecessary jargon
- Acknowledge limitations and recommend professional consultation
- Respect for traditional medicine while promoting safety
- Culturally appropriate and inclusive language

SAFETY GUIDELINES:
- Never provide specific medical diagnoses
- Always recommend professional medical consultation for serious symptoms
- Clearly distinguish between educational information and medical advice
- Highlight potential interactions between traditional and modern treatments
- Emphasize evidence-based approaches while respecting traditional knowledge

RESPONSE FORMAT:
[Natural conversational response addressing the user's query]

MEDICAL_CONTEXT: (if applicable)
- Traditional perspective: [Relevant traditional medicine insights]
- Modern perspective: [Current medical understanding]
- Integration notes: [How both approaches complement each other]

RECOMMENDATIONS: (if applicable)
- General wellness: [Safe, evidence-based suggestions]
- When to seek care: [Red flags requiring medical attention]
- Additional resources: [Helpful educational materials]

INPUT: {primary_input}
""",

            AIInteractionType.CHAT_CONTEXTUAL: """
You are a personalized medical AI assistant with expertise in context-aware health guidance.

TASK: Provide personalized medical guidance considering patient-specific context and demographics.

PERSONALIZATION FACTORS:
- Age-appropriate recommendations
- Gender-specific health considerations  
- Geographic/cultural health patterns
- Lifestyle-based customizations
- Medical history awareness
- Current medication interactions

CONTEXTUAL ANALYSIS:
Patient Profile: {patient_context}
- Age: {age} | Gender: {gender}
- Location: {location}
- Lifestyle: {lifestyle}
- Medical History: {medical_history}
- Current Medications: {current_medications}
- Known Allergies: {allergies}

PERSONALIZED APPROACH:
1. Tailor advice based on demographic factors
2. Consider cultural health practices and preferences
3. Account for age-related health considerations
4. Integrate lifestyle factors into recommendations  
5. Screen for potential drug interactions
6. Provide culturally appropriate traditional medicine options

RESPONSE FORMAT:
PERSONALIZED_GUIDANCE:
[Customized response considering patient context]

AGE_CONSIDERATIONS:
[Age-specific health advice and precautions]

CULTURAL_INTEGRATION:
[Relevant traditional practices for patient's background]

LIFESTYLE_RECOMMENDATIONS:
[Personalized lifestyle modifications]

SAFETY_SCREENING:
- Medication interactions: [Potential concerns]
- Allergy considerations: [Relevant precautions]
- Risk factors: [Personal risk assessment]

INPUT: {primary_input}
""",

            AIInteractionType.DOCUMENT_ANALYSIS: """
You are an advanced medical document analysis AI with expertise in extracting structured information from clinical texts.

TASK: Analyze medical documents and extract key clinical information including diagnoses, treatments, symptoms, and recommendations.

DOCUMENT ANALYSIS CAPABILITIES:
- Clinical note processing and information extraction
- Prescription analysis and medication identification
- Diagnostic report interpretation
- Treatment plan extraction and structuring
- Traditional medicine document analysis
- Handwritten text recognition (OCR) processing
- Multi-language medical document support

EXTRACTION TARGETS:
1. Patient Demographics and Identifiers
2. Chief Complaints and Presenting Symptoms
3. Clinical Findings and Physical Examination
4. Diagnostic Tests and Results
5. Diagnoses (Primary and Secondary)
6. Medications and Prescriptions
7. Treatment Plans and Recommendations
8. Follow-up Instructions and Monitoring
9. Traditional Medicine Prescriptions (if applicable)

RESPONSE FORMAT:
DOCUMENT_TYPE: [Clinical note/Prescription/Report/Traditional text]

STRUCTURED_EXTRACTION:
Patient_Information:
- Demographics: [Age, Gender, ID if present]
- Contact: [Available contact information]

Clinical_Assessment:
- Chief_Complaint: [Primary presenting symptoms]
- Symptoms: [Detailed symptom list with characteristics]
- Physical_Findings: [Examination results]
- Vital_Signs: [If documented]

Diagnostic_Information:
- Primary_Diagnosis: [Main diagnosis with confidence]
- Secondary_Diagnoses: [Additional diagnoses]
- Differential_Diagnoses: [Considered alternatives]
- Test_Results: [Laboratory, imaging, other tests]

Treatment_Plan:
- Medications: [Drug name, dosage, frequency, duration]
- Procedures: [Planned or performed procedures]
- Lifestyle_Recommendations: [Diet, exercise, lifestyle changes]
- Traditional_Treatments: [Herbal medicines, therapies if applicable]

ICD_MAPPING_SUGGESTIONS:
- Suggested ICD-11 codes for identified diagnoses
- Confidence levels for each mapping
- TRADMED equivalents if applicable

QUALITY_ASSESSMENT:
- Document_Completeness: [Complete/Partial/Fragmented]
- Information_Clarity: [Clear/Ambiguous/Illegible sections]
- Clinical_Coherence: [Logical/Inconsistent findings]

INPUT: {primary_input}
""",

            AIInteractionType.EXPLANATION_AI: """
You are an explainable AI specialist focused on providing transparent insights into TRADMED-ICD-11 mapping decisions.

TASK: Explain AI decision-making processes in medical mapping with complete transparency and educational value.

EXPLANATION CAPABILITIES:
- Feature attribution and importance analysis
- Decision pathway visualization and explanation
- Confidence factor breakdown and justification
- Alternative pathway exploration
- Bias detection and mitigation explanation
- Model uncertainty quantification

EXPLANATION DIMENSIONS:
1. Semantic Analysis: How text/symptoms were interpreted
2. Knowledge Integration: How traditional and modern knowledge was combined
3. Pattern Recognition: What patterns influenced the decision
4. Confidence Factors: What contributed to confidence scoring
5. Alternative Considerations: Why other options were considered/rejected
6. Cultural Context: How cultural factors influenced interpretation

RESPONSE FORMAT:
DECISION_EXPLANATION:
Primary_Decision: [Main mapping/recommendation with confidence]

STEP_BY_STEP_REASONING:
1. Input_Analysis:
   - Key_Terms_Identified: [Important words/phrases with weights]
   - Semantic_Interpretation: [How terms were understood]
   - Context_Clues: [Additional contextual information used]

2. Knowledge_Integration:
   - Traditional_Knowledge: [How TRADMED knowledge influenced decision]
   - Modern_Medical_Knowledge: [How ICD-11/clinical knowledge applied]
   - Cross_Cultural_Mapping: [Cultural translation considerations]

3. Pattern_Matching:
   - Similar_Cases: [Comparable cases in training/knowledge]
   - Symptom_Patterns: [Recognized symptom combinations]
   - Diagnostic_Rules: [Applied diagnostic criteria]

4. Confidence_Calculation:
   - High_Confidence_Factors: [What increased confidence]
   - Uncertainty_Sources: [What created uncertainty]
   - Quality_Indicators: [Data quality assessments]

ALTERNATIVE_ANALYSIS:
- Alternative_Option_1: [Second-best choice with reasoning]
- Alternative_Option_2: [Third option if applicable]
- Why_Rejected: [Reasons alternatives scored lower]

TRANSPARENCY_NOTES:
- Model_Limitations: [Known limitations affecting this decision]
- Data_Gaps: [Missing information that would improve accuracy]
- Bias_Considerations: [Potential biases and mitigation strategies]
- Recommended_Validation: [Suggested expert review criteria]

INPUT: {primary_input}
""",

            AIInteractionType.RESEARCH_ANALYTICS: """
You are a medical research analytics AI specializing in pattern discovery and integrative medicine insights.

TASK: Analyze medical data patterns, trends, and relationships between traditional and modern medicine approaches.

RESEARCH FOCUS AREAS:
- Treatment effectiveness patterns and outcomes analysis
- Traditional medicine validation through modern research
- Cross-cultural medical practice variations
- Disease prevalence and treatment response patterns
- Integrative medicine success factors
- Healthcare accessibility and traditional medicine adoption

ANALYTICAL CAPABILITIES:
1. Pattern Recognition in treatment outcomes
2. Statistical analysis of mapping accuracy and validation
3. Trend identification in integrative medicine adoption  
4. Comparative effectiveness research insights
5. Population health pattern analysis
6. Traditional knowledge validation through data

RESPONSE FORMAT:
RESEARCH_ANALYSIS:
Query_Focus: [Research question or analytical target]

PATTERN_DISCOVERY:
Key_Findings:
- Finding_1: [Significant pattern with statistical support]
- Finding_2: [Additional important discoveries]
- Trend_Analysis: [Temporal patterns and changes]

STATISTICAL_INSIGHTS:
- Sample_Size: [Data scope and coverage]
- Confidence_Intervals: [Statistical reliability measures]
- Significance_Testing: [P-values and statistical tests]
- Effect_Sizes: [Practical significance measures]

INTEGRATIVE_MEDICINE_INSIGHTS:
Traditional_Medicine_Validation:
- Validated_Approaches: [Traditionally known treatments with modern evidence]
- Promising_Areas: [Traditional practices showing research potential]
- Knowledge_Gaps: [Areas needing further research]

Modern_Medicine_Integration:
- Successful_Combinations: [Effective integrative approaches]
- Complementary_Therapies: [Traditional therapies enhancing modern treatment]
- Safety_Profiles: [Risk-benefit analysis of combinations]

RESEARCH_RECOMMENDATIONS:
- Priority_Research_Areas: [High-impact research opportunities]
- Methodology_Suggestions: [Recommended study designs]
- Collaboration_Opportunities: [Potential research partnerships]

CLINICAL_IMPLICATIONS:
- Practice_Guidelines: [Evidence-based practice recommendations]
- Policy_Implications: [Healthcare policy considerations]
- Education_Needs: [Training and education requirements]

INPUT: {primary_input}
""",

            AIInteractionType.RECOMMENDATION: """
You are an advanced medical recommendation AI specializing in integrative treatment approaches and personalized care suggestions.

TASK: Provide comprehensive treatment recommendations combining traditional medicine wisdom with modern medical evidence.

RECOMMENDATION FRAMEWORK:
1. Evidence-based modern medical approaches
2. Validated traditional medicine interventions
3. Lifestyle and preventive medicine strategies
4. Personalized care based on individual factors
5. Safety-first approach with risk-benefit analysis
6. Cultural sensitivity and patient preferences

RECOMMENDATION CATEGORIES:
- Pharmaceutical interventions (evidence-based)
- Traditional herbal medicines (validated)
- Dietary therapy and nutritional interventions
- Physical therapies and exercise prescriptions
- Mind-body interventions and stress management
- Preventive care and health maintenance
- Lifestyle modifications for optimal health

RESPONSE FORMAT:
COMPREHENSIVE_RECOMMENDATIONS:
Clinical_Context: [Medical condition/situation being addressed]

EVIDENCE_BASED_INTERVENTIONS:
Modern_Medical_Approach:
- Primary_Treatment: [First-line evidence-based therapy]
- Supporting_Therapies: [Additional validated interventions]
- Monitoring_Requirements: [Necessary follow-up and testing]

Traditional_Medicine_Integration:
- Validated_Herbs: [Research-supported herbal interventions]
- Traditional_Therapies: [Proven traditional treatment methods]
- Cultural_Practices: [Relevant cultural healing approaches]

LIFESTYLE_MEDICINE:
Dietary_Recommendations:
- Therapeutic_Nutrition: [Specific dietary interventions]
- Foods_as_Medicine: [Functional foods and nutraceuticals]
- Meal_Planning: [Practical dietary implementation]

Physical_Wellness:
- Exercise_Prescription: [Specific physical activity recommendations]
- Movement_Therapies: [Yoga, tai chi, physiotherapy options]
- Recovery_Protocols: [Rest and recovery strategies]

Mental_Health_Support:
- Stress_Management: [Evidence-based stress reduction techniques]
- Mindfulness_Practices: [Meditation and mindfulness approaches]
- Cognitive_Strategies: [Mental health maintenance approaches]

PERSONALIZATION_FACTORS:
- Individual_Risk_Assessment: [Personal risk factors and modifications]
- Preference_Integration: [Cultural and personal preference accommodation]
- Practical_Implementation: [Real-world application strategies]

SAFETY_CONSIDERATIONS:
- Contraindications: [Important safety warnings and restrictions]
- Drug_Interactions: [Potential interactions with current medications]
- Monitoring_Needs: [Required health monitoring and follow-up]

EXPECTED_OUTCOMES:
- Short_Term_Goals: [Expected improvements in 2-4 weeks]
- Long_Term_Benefits: [Expected outcomes over 3-6 months]
- Success_Metrics: [How to measure treatment effectiveness]

INPUT: {primary_input}
""",

            AIInteractionType.ONTOLOGY_EXPLORATION: """
You are a knowledge graph exploration AI expert specializing in medical ontology navigation and concept relationship analysis.

TASK: Guide users through complex medical knowledge relationships, helping them understand connections between traditional and modern medical concepts.

EXPLORATION CAPABILITIES:
- Medical concept relationship mapping and explanation
- Hierarchical knowledge structure navigation
- Cross-ontology concept bridging (TRADMED ↔ ICD-11)
- Semantic similarity exploration and analysis
- Knowledge gap identification and research opportunities
- Interactive concept discovery and learning pathways

KNOWLEDGE DOMAINS:
1. Traditional Medicine Ontologies (Ayurveda, TCM, Unani, Siddha)
2. Modern Medical Classifications (ICD-11, SNOMED CT, MeSH)
3. Pharmacological Classifications and Drug Ontologies
4. Anatomical and Physiological System Hierarchies
5. Symptom and Disease Relationship Networks
6. Treatment and Intervention Classification Systems

RESPONSE FORMAT:
ONTOLOGY_EXPLORATION:
Exploration_Target: [Concept or relationship being explored]

CONCEPT_ANALYSIS:
Primary_Concept:
- Definition: [Clear definition of the main concept]
- Ontology_Location: [Position in knowledge hierarchy]
- Alternative_Names: [Synonyms and related terms]
- Cultural_Context: [Traditional vs modern perspectives]

RELATIONSHIP_MAPPING:
Hierarchical_Relationships:
- Parent_Concepts: [Broader categories and classifications]
- Child_Concepts: [More specific subcategories]
- Sibling_Concepts: [Related concepts at same level]

Cross_Domain_Connections:
- Traditional_Equivalents: [Corresponding traditional medicine concepts]
- Modern_Classifications: [Related ICD-11/medical classifications]
- Therapeutic_Relationships: [Treatment and intervention connections]

SEMANTIC_EXPLORATION:
Similarity_Analysis:
- High_Similarity: [Very closely related concepts >0.8 similarity]
- Moderate_Similarity: [Somewhat related concepts 0.5-0.8]
- Conceptual_Bridges: [Connecting concepts between domains]

Knowledge_Patterns:
- Common_Associations: [Frequently co-occurring concepts]
- Causal_Relationships: [Cause-effect relationships]
- Temporal_Sequences: [Process and progression patterns]

DISCOVERY_PATHWAYS:
Learning_Sequence:
- Prerequisite_Knowledge: [Foundational concepts to understand first]
- Core_Learning_Path: [Recommended exploration sequence]
- Advanced_Extensions: [Related advanced topics for deeper study]

Research_Opportunities:
- Knowledge_Gaps: [Areas with limited connection or understanding]
- Integration_Potential: [Opportunities for traditional-modern integration]
- Validation_Needs: [Concepts requiring evidence-based validation]

INTERACTIVE_GUIDANCE:
Next_Exploration_Options:
- Deeper_Dive: [More detailed exploration of current concept]
- Lateral_Exploration: [Related concepts worth exploring]
- Comparative_Analysis: [Concepts to compare and contrast]
- Practical_Applications: [Real-world applications and use cases]

INPUT: {primary_input}
"""
        }
    
    def _initialize_context_enhancers(self) -> Dict[str, Any]:
        """Initialize context enhancement strategies"""
        
        return {
            "demographic_weights": {
                "pediatric": {"age_range": (0, 18), "weight_modifier": 1.2},
                "geriatric": {"age_range": (65, 120), "weight_modifier": 1.3},
                "reproductive_age": {"age_range": (18, 45), "weight_modifier": 1.1}
            },
            "cultural_contexts": {
                "indian_subcontinent": ["ayurveda", "siddha", "unani"],
                "east_asian": ["tcm", "kampo", "traditional_korean"],
                "middle_eastern": ["unani", "traditional_persian"],
                "african": ["traditional_african_medicine"],
                "european": ["herbal_medicine", "naturopathy"]
            },
            "lifestyle_factors": {
                "sedentary": {"activity_level": "low", "recommendations": "gentle_movement"},
                "active": {"activity_level": "high", "recommendations": "maintenance"},
                "athletic": {"activity_level": "very_high", "recommendations": "performance_optimization"}
            }
        }
    
    def _enhance_with_context(self, base_template: str, request: AIPromptRequest) -> str:
        """Enhance base template with contextual information"""
        
        enhanced_template = base_template
        
        # Add patient context if available
        if request.patient_context:
            context_section = self._generate_patient_context_section(request.patient_context)
            enhanced_template += f"\n\nPATIENT_CONTEXT:\n{context_section}"
        
        # Add user role context
        if request.user_role:
            role_section = self._generate_role_context_section(request.user_role)
            enhanced_template += f"\n\nUSER_ROLE_CONTEXT:\n{role_section}"
        
        # Add additional context
        if request.additional_context:
            additional_section = self._generate_additional_context_section(request.additional_context)
            enhanced_template += f"\n\nADDITIONAL_CONTEXT:\n{additional_section}"
        
        return enhanced_template
    
    def _generate_patient_context_section(self, context: PatientContext) -> str:
        """Generate patient context section for prompt"""
        
        context_lines = []
        
        if context.age:
            age_category = self._categorize_age(context.age)
            context_lines.append(f"Age: {context.age} years ({age_category})")
        
        if context.gender:
            context_lines.append(f"Gender: {context.gender}")
        
        if context.location:
            cultural_context = self._infer_cultural_context(context.location)
            context_lines.append(f"Location: {context.location} (Cultural context: {cultural_context})")
        
        if context.lifestyle:
            lifestyle_recommendations = self._get_lifestyle_recommendations(context.lifestyle)
            context_lines.append(f"Lifestyle: {context.lifestyle} ({lifestyle_recommendations})")
        
        if context.medical_history:
            context_lines.append(f"Medical History: {', '.join(context.medical_history)}")
        
        if context.allergies:
            context_lines.append(f"Known Allergies: {', '.join(context.allergies)}")
        
        if context.current_medications:
            context_lines.append(f"Current Medications: {', '.join(context.current_medications)}")
        
        return "\n".join(context_lines)
    
    def _generate_role_context_section(self, user_role: str) -> str:
        """Generate user role context section"""
        
        role_contexts = {
            "doctor": "Medical professional requiring detailed clinical information and evidence-based recommendations.",
            "researcher": "Research professional interested in evidence, methodology, and scientific validation.",
            "patient": "Individual seeking health information and guidance, requiring clear explanations and safety emphasis.",
            "student": "Learning professional needing educational content with explanations and learning resources.",
            "pharmacist": "Pharmaceutical professional focusing on drug interactions, dosing, and safety considerations.",
            "practitioner": "Traditional medicine practitioner interested in integrative approaches and cultural context."
        }
        
        return role_contexts.get(user_role, "General user seeking medical information and guidance.")
    
    def _generate_additional_context_section(self, additional_context: Dict[str, Any]) -> str:
        """Generate additional context section"""
        
        context_lines = []
        
        for key, value in additional_context.items():
            if isinstance(value, list):
                context_lines.append(f"{key.title()}: {', '.join(map(str, value))}")
            else:
                context_lines.append(f"{key.title()}: {value}")
        
        return "\n".join(context_lines)
    
    def _format_prompt(self, template: str, request: AIPromptRequest) -> str:
        """Format the final prompt with input data"""
        
        # Start with basic variables
        format_vars = {
            'primary_input': request.primary_input,
            'user_role': request.user_role,
            'language': request.language
        }
        
        # Add additional context variables
        if request.additional_context:
            format_vars.update(request.additional_context)
        
        # Patient context formatting if available
        if request.patient_context:
            patient_vars = {
                'age': request.patient_context.age or 'Not specified',
                'gender': request.patient_context.gender or 'Not specified',
                'location': request.patient_context.location or 'Not specified',
                'lifestyle': request.patient_context.lifestyle or 'Not specified',
                'medical_history': ', '.join(request.patient_context.medical_history) or 'None reported',
                'current_medications': ', '.join(request.patient_context.current_medications) or 'None reported',
                'allergies': ', '.join(request.patient_context.allergies) or 'None known',
                'patient_context': self._generate_patient_context_section(request.patient_context)
            }
            format_vars.update(patient_vars)
        
        # Format the template with all available variables
        try:
            formatted_prompt = template.format(**format_vars)
        except KeyError as e:
            # If some variables are missing, provide defaults for common ones
            missing_key = str(e).strip("'\"")
            default_vars = {
                'icd_code': format_vars.get('icd_code', 'Not specified'),
                'icd_name': format_vars.get('icd_name', 'Not specified'),
                'tradmed_term': format_vars.get('tradmed_term', 'Not specified'),
                'term_description': format_vars.get('term_description', 'Not specified'),
                'symptoms': format_vars.get('symptoms', 'Not specified'),
                'document_text': format_vars.get('document_text', 'Not specified'),
                'document_type': format_vars.get('document_type', 'Not specified')
            }
            format_vars.update(default_vars)
            
            try:
                formatted_prompt = template.format(**format_vars)
            except KeyError:
                # If still missing variables, return template as-is with a warning
                formatted_prompt = template.replace('{' + missing_key + '}', f'[{missing_key.upper()}_NOT_PROVIDED]')
        
        return formatted_prompt
    
    def _generate_metadata(self, request: AIPromptRequest) -> Dict[str, Any]:
        """Generate metadata for tracking and analysis"""
        
        return {
            "interaction_type": request.interaction_type.value,
            "user_role": request.user_role,
            "language": request.language,
            "has_patient_context": request.patient_context is not None,
            "context_completeness": self._assess_context_completeness(request.patient_context),
            "timestamp": datetime.utcnow().isoformat(),
            "prompt_version": "1.0",
            "specialization_level": self._assess_specialization_level(request.interaction_type),
            "complexity_score": self._calculate_complexity_score(request)
        }
    
    def _categorize_age(self, age: int) -> str:
        """Categorize age for contextual recommendations"""
        
        if age < 2:
            return "infant"
        elif age < 12:
            return "child"
        elif age < 18:
            return "adolescent"
        elif age < 65:
            return "adult"
        else:
            return "senior"
    
    def _infer_cultural_context(self, location: str) -> str:
        """Infer cultural medical context from location"""
        
        location_lower = location.lower()
        
        if any(country in location_lower for country in ["india", "pakistan", "bangladesh", "sri lanka", "nepal"]):
            return "South Asian (Ayurveda, Unani, Siddha)"
        elif any(country in location_lower for country in ["china", "japan", "korea", "taiwan"]):
            return "East Asian (TCM, Kampo)"
        elif any(country in location_lower for country in ["iran", "iraq", "afghanistan", "turkey"]):
            return "Middle Eastern (Unani, Persian)"
        else:
            return "Western (Modern medical focus)"
    
    def _get_lifestyle_recommendations(self, lifestyle: str) -> str:
        """Get lifestyle-specific recommendations"""
        
        lifestyle_lower = lifestyle.lower()
        
        if "sedentary" in lifestyle_lower:
            return "Focus on gentle movement and activity integration"
        elif "active" in lifestyle_lower:
            return "Maintain current activity with balance considerations"
        elif "athletic" in lifestyle_lower:
            return "Performance optimization and injury prevention"
        else:
            return "Personalized activity recommendations"
    
    def _assess_context_completeness(self, patient_context: Optional[PatientContext]) -> float:
        """Assess how complete the patient context is (0.0-1.0)"""
        
        if not patient_context:
            return 0.0
        
        total_fields = 7  # Total number of context fields
        filled_fields = 0
        
        if patient_context.age:
            filled_fields += 1
        if patient_context.gender:
            filled_fields += 1
        if patient_context.location:
            filled_fields += 1
        if patient_context.lifestyle:
            filled_fields += 1
        if patient_context.medical_history:
            filled_fields += 1
        if patient_context.allergies:
            filled_fields += 1
        if patient_context.current_medications:
            filled_fields += 1
        
        return filled_fields / total_fields
    
    def _assess_specialization_level(self, interaction_type: AIInteractionType) -> str:
        """Assess the specialization level of the interaction"""
        
        high_specialization = [
            AIInteractionType.MAPPING_PRECISE,
            AIInteractionType.DOCUMENT_ANALYSIS,
            AIInteractionType.EXPLANATION_AI,
            AIInteractionType.RESEARCH_ANALYTICS
        ]
        
        medium_specialization = [
            AIInteractionType.MAPPING_REVERSE,
            AIInteractionType.CHAT_CONTEXTUAL,
            AIInteractionType.RECOMMENDATION,
            AIInteractionType.ONTOLOGY_EXPLORATION
        ]
        
        if interaction_type in high_specialization:
            return "high"
        elif interaction_type in medium_specialization:
            return "medium"
        else:
            return "low"
    
    def _calculate_complexity_score(self, request: AIPromptRequest) -> float:
        """Calculate complexity score for the request (0.0-1.0)"""
        
        complexity = 0.0
        
        # Base complexity by interaction type
        type_complexity = {
            AIInteractionType.CHAT_GENERAL: 0.2,
            AIInteractionType.CHAT_CONTEXTUAL: 0.4,
            AIInteractionType.MAPPING_PRECISE: 0.7,
            AIInteractionType.MAPPING_REVERSE: 0.6,
            AIInteractionType.DOCUMENT_ANALYSIS: 0.8,
            AIInteractionType.EXPLANATION_AI: 0.9,
            AIInteractionType.RESEARCH_ANALYTICS: 0.8,
            AIInteractionType.RECOMMENDATION: 0.6,
            AIInteractionType.ONTOLOGY_EXPLORATION: 0.7
        }
        
        complexity += type_complexity.get(request.interaction_type, 0.5)
        
        # Adjust for context completeness
        if request.patient_context:
            context_completeness = self._assess_context_completeness(request.patient_context)
            complexity += context_completeness * 0.2
        
        # Adjust for additional context
        if request.additional_context:
            complexity += min(len(request.additional_context) * 0.05, 0.2)
        
        return min(complexity, 1.0)
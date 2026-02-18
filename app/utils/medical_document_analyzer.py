"""
Medical Document Analysis AI - HACKATHON REQUIREMENT #4
Analyzes medical reports, extracts symptoms, and suggests TRADMED diagnoses
Integrates OCR for image processing and structured text analysis
"""

import base64
import logging
import re
import json
from typing import Dict, List, Any, Optional, Tuple, Union
from dataclasses import dataclass, field
from datetime import datetime
from enum import Enum
import io
import os

try:
    from PIL import Image, ImageEnhance
    PIL_AVAILABLE = True
except ImportError:
    PIL_AVAILABLE = False
    
try:
    import pytesseract
    TESSERACT_AVAILABLE = True
except ImportError:
    TESSERACT_AVAILABLE = False

logger = logging.getLogger(__name__)

class DocumentType(Enum):
    LAB_REPORT = "lab_report"
    PRESCRIPTION = "prescription"
    DISCHARGE_SUMMARY = "discharge_summary"
    CONSULTATION_NOTE = "consultation_note"
    RADIOLOGY_REPORT = "radiology_report"
    PATHOLOGY_REPORT = "pathology_report"
    HANDWRITTEN_NOTE = "handwritten_note"
    UNKNOWN = "unknown"

class ConfidenceLevel(Enum):
    LOW = "low"
    MEDIUM = "medium"
    HIGH = "high"

@dataclass
class ExtractedSymptom:
    """Symptom extracted from medical document"""
    symptom_name: str
    severity: Optional[str] = None
    duration: Optional[str] = None
    frequency: Optional[str] = None
    location: Optional[str] = None
    confidence: float = 0.0
    source_text: str = ""
    position_in_text: Tuple[int, int] = (0, 0)

@dataclass
class ExtractedMedication:
    """Medication information extracted from document"""
    medication_name: str
    dosage: Optional[str] = None
    frequency: Optional[str] = None
    duration: Optional[str] = None
    route: Optional[str] = None
    confidence: float = 0.0
    source_text: str = ""

@dataclass
class ExtractedVital:
    """Vital signs extracted from document"""
    vital_type: str  # blood_pressure, temperature, heart_rate, etc.
    value: str
    unit: Optional[str] = None
    timestamp: Optional[str] = None
    confidence: float = 0.0
    source_text: str = ""

@dataclass
class ExtractedDiagnosis:
    """Diagnosis extracted from document"""
    diagnosis_name: str
    icd_code: Optional[str] = None
    confidence_level: Optional[str] = None
    differential: bool = False  # True if differential diagnosis
    confidence: float = 0.0
    source_text: str = ""

@dataclass
class DocumentAnalysisResult:
    """Complete analysis result for medical document"""
    document_type: DocumentType
    extracted_text: str
    
    # Clinical Information
    symptoms: List[ExtractedSymptom] = field(default_factory=list)
    medications: List[ExtractedMedication] = field(default_factory=list)
    vitals: List[ExtractedVital] = field(default_factory=list)
    diagnoses: List[ExtractedDiagnosis] = field(default_factory=list)
    
    # Patient Information
    patient_info: Dict[str, Any] = field(default_factory=dict)
    
    # TRADMED Suggestions
    tradmed_suggestions: List[Dict[str, Any]] = field(default_factory=list)
    
    # Metadata
    analysis_confidence: float = 0.0
    processing_timestamp: datetime = field(default_factory=datetime.now)
    ocr_used: bool = False
    language_detected: str = "english"
    
    # Quality Metrics
    text_quality_score: float = 0.0
    extraction_completeness: float = 0.0
    
class MedicalTermExtractor:
    """
    Extracts medical terms, symptoms, and clinical information from text
    """
    
    def __init__(self):
        self.logger = logging.getLogger(__name__)
        
        # Medical term patterns
        self.symptom_patterns = [
            r'(?:complaint|symptoms?|presents? with|suffers? from|experiencing)\s+(?:of\s+)?([^.,:;]+)',
            r'(?:pain|ache|aching|hurts?|burning|itching|swelling|inflammation)\s+(?:in\s+)?([^.,:;]+)',
            r'(?:fever|headache|nausea|vomiting|diarrhea|constipation|fatigue|weakness)',
            r'(?:difficulty|trouble|problems?)\s+(?:with\s+)?([^.,:;]+)',
            r'(?:unable\s+to|cannot)\s+([^.,:;]+)',
            r'([A-Za-z\s]+)\s+(?:for|since)\s+\d+\s+(?:days?|weeks?|months?|years?)'
        ]
        
        self.medication_patterns = [
            r'(?:prescribed|taking|given|administered)\s+([A-Za-z]+(?:\s+[A-Za-z]+)*)\s*(?:(\d+(?:\.\d+)?\s*mg|g|ml))?',
            r'([A-Z][a-z]+(?:\s+[A-Z][a-z]+)*)\s+(\d+(?:\.\d+)?\s*(?:mg|g|ml))\s+(?:once|twice|thrice|\d+\s*times)\s+(?:daily|per\s+day)',
            r'Tab\.?\s+([A-Za-z\s]+?)\s+(\d+(?:\.\d+)?\s*(?:mg|g))',
            r'Inj\.?\s+([A-Za-z\s]+?)\s+(\d+(?:\.\d+)?\s*(?:mg|ml|units?))'
        ]
        
        self.vital_patterns = [
            r'(?:BP|Blood\s+Pressure)\s*:?\s*(\d+/\d+)\s*(?:mmHg)?',
            r'(?:Temperature|Temp)\s*:?\s*(\d+(?:\.\d+)?)\s*(?:°?[CF])?',
            r'(?:Pulse|Heart\s+Rate|HR)\s*:?\s*(\d+)\s*(?:bpm|/min)?',
            r'(?:Respiratory\s+Rate|RR)\s*:?\s*(\d+)\s*(?:/min)?',
            r'(?:Weight|Wt)\s*:?\s*(\d+(?:\.\d+)?)\s*(?:kg|lbs?)?',
            r'(?:Height|Ht)\s*:?\s*(\d+(?:\.\d+)?)\s*(?:cm|ft|inches?)?'
        ]
        
        self.diagnosis_patterns = [
            r'(?:Diagnosis|Impression|Assessment)\s*:?\s*([^.;]+)',
            r'(?:Provisional|Working|Final)\s+(?:Diagnosis|Impression)\s*:?\s*([^.;]+)',
            r'(?:ICD[- ]?(?:9|10|11))\s*:?\s*([A-Z]\d+(?:\.\d+)?)\s*[-–]?\s*([^.;]+)',
            r'(?:Differential\s+)?(?:Diagnosis|Dx)\s*:?\s*([^.;]+)'
        ]
    
    def extract_symptoms(self, text: str) -> List[ExtractedSymptom]:
        """Extract symptoms from medical text"""
        symptoms = []
        text_lower = text.lower()
        
        # Common symptoms dictionary for better matching
        common_symptoms = {
            'fever': ['fever', 'pyrexia', 'high temperature', 'febrile'],
            'headache': ['headache', 'cephalgia', 'head pain'],
            'nausea': ['nausea', 'feeling sick', 'queasy'],
            'vomiting': ['vomiting', 'emesis', 'throwing up'],
            'diarrhea': ['diarrhea', 'loose stools', 'watery stools'],
            'constipation': ['constipation', 'difficulty passing stool'],
            'fatigue': ['fatigue', 'tiredness', 'weakness', 'exhaustion'],
            'cough': ['cough', 'coughing', 'persistent cough'],
            'shortness_of_breath': ['shortness of breath', 'dyspnea', 'breathlessness'],
            'chest_pain': ['chest pain', 'chest discomfort', 'thoracic pain'],
            'abdominal_pain': ['abdominal pain', 'stomach ache', 'belly pain'],
            'joint_pain': ['joint pain', 'arthralgia', 'joint ache'],
            'back_pain': ['back pain', 'backache', 'lumbar pain'],
            'insomnia': ['insomnia', 'sleeplessness', 'difficulty sleeping'],
            'anxiety': ['anxiety', 'nervousness', 'worry'],
            'depression': ['depression', 'sadness', 'low mood']
        }
        
        # Extract using patterns
        for pattern in self.symptom_patterns:
            matches = re.finditer(pattern, text, re.IGNORECASE)
            for match in matches:
                symptom_text = match.group(1).strip() if match.groups() else match.group(0)
                symptoms.append(ExtractedSymptom(
                    symptom_name=symptom_text,
                    confidence=0.7,
                    source_text=match.group(0),
                    position_in_text=(match.start(), match.end())
                ))
        
        # Extract common symptoms
        for symptom_key, variations in common_symptoms.items():
            for variation in variations:
                if variation in text_lower:
                    # Extract surrounding context for severity/duration
                    context = self._extract_context(text, variation, 20)
                    severity = self._extract_severity(context)
                    duration = self._extract_duration(context)
                    
                    symptoms.append(ExtractedSymptom(
                        symptom_name=symptom_key.replace('_', ' '),
                        severity=severity,
                        duration=duration,
                        confidence=0.8,
                        source_text=variation,
                        position_in_text=self._find_position(text_lower, variation)
                    ))
        
        # Remove duplicates and low confidence symptoms
        unique_symptoms = []
        seen_symptoms = set()
        
        for symptom in symptoms:
            normalized_name = symptom.symptom_name.lower().strip()
            if normalized_name not in seen_symptoms and symptom.confidence > 0.5:
                seen_symptoms.add(normalized_name)
                unique_symptoms.append(symptom)
        
        self.logger.info(f"📋 Extracted {len(unique_symptoms)} symptoms from text")
        return unique_symptoms
    
    def extract_medications(self, text: str) -> List[ExtractedMedication]:
        """Extract medications from medical text"""
        medications = []
        
        for pattern in self.medication_patterns:
            matches = re.finditer(pattern, text, re.IGNORECASE)
            for match in matches:
                med_name = match.group(1).strip()
                dosage = match.group(2) if len(match.groups()) > 1 else None
                
                # Extract frequency and duration from surrounding context
                context = self._extract_context(text, med_name, 30)
                frequency = self._extract_frequency(context)
                duration = self._extract_duration(context)
                
                medications.append(ExtractedMedication(
                    medication_name=med_name,
                    dosage=dosage,
                    frequency=frequency,
                    duration=duration,
                    confidence=0.8,
                    source_text=match.group(0)
                ))
        
        self.logger.info(f"💊 Extracted {len(medications)} medications from text")
        return medications
    
    def extract_vitals(self, text: str) -> List[ExtractedVital]:
        """Extract vital signs from medical text"""
        vitals = []
        
        vital_types = {
            r'(?:BP|Blood\s+Pressure)\s*:?\s*(\d+/\d+)': 'blood_pressure',
            r'(?:Temperature|Temp)\s*:?\s*(\d+(?:\.\d+)?)': 'temperature',
            r'(?:Pulse|Heart\s+Rate|HR)\s*:?\s*(\d+)': 'heart_rate',
            r'(?:Respiratory\s+Rate|RR)\s*:?\s*(\d+)': 'respiratory_rate',
            r'(?:Weight|Wt)\s*:?\s*(\d+(?:\.\d+)?)': 'weight',
            r'(?:Height|Ht)\s*:?\s*(\d+(?:\.\d+)?)': 'height'
        }
        
        for pattern, vital_type in vital_types.items():
            matches = re.finditer(pattern, text, re.IGNORECASE)
            for match in matches:
                value = match.group(1)
                unit = self._extract_unit(match.group(0), vital_type)
                
                vitals.append(ExtractedVital(
                    vital_type=vital_type,
                    value=value,
                    unit=unit,
                    confidence=0.9,
                    source_text=match.group(0)
                ))
        
        self.logger.info(f"🩺 Extracted {len(vitals)} vital signs from text")
        return vitals
    
    def extract_diagnoses(self, text: str) -> List[ExtractedDiagnosis]:
        """Extract diagnoses from medical text"""
        diagnoses = []
        
        for pattern in self.diagnosis_patterns:
            matches = re.finditer(pattern, text, re.IGNORECASE)
            for match in matches:
                # Check if this is an ICD code match
                if 'ICD' in match.group(0).upper():
                    icd_code = match.group(1) if len(match.groups()) > 1 else None
                    diagnosis_text = match.group(2) if len(match.groups()) > 2 else match.group(1)
                else:
                    icd_code = None
                    diagnosis_text = match.group(1)
                
                is_differential = 'differential' in match.group(0).lower()
                
                diagnoses.append(ExtractedDiagnosis(
                    diagnosis_name=diagnosis_text.strip(),
                    icd_code=icd_code,
                    differential=is_differential,
                    confidence=0.8,
                    source_text=match.group(0)
                ))
        
        self.logger.info(f"🔬 Extracted {len(diagnoses)} diagnoses from text")
        return diagnoses
    
    def _extract_context(self, text: str, term: str, window: int) -> str:
        """Extract context around a term"""
        pos = text.lower().find(term.lower())
        if pos == -1:
            return ""
        
        start = max(0, pos - window)
        end = min(len(text), pos + len(term) + window)
        return text[start:end]
    
    def _extract_severity(self, context: str) -> Optional[str]:
        """Extract severity indicators from context"""
        severity_patterns = {
            'mild': ['mild', 'slight', 'minor', 'low grade'],
            'moderate': ['moderate', 'medium'],
            'severe': ['severe', 'intense', 'extreme', 'acute', 'serious'],
            'critical': ['critical', 'life threatening', 'emergency']
        }
        
        context_lower = context.lower()
        for severity, indicators in severity_patterns.items():
            if any(indicator in context_lower for indicator in indicators):
                return severity
        return None
    
    def _extract_duration(self, context: str) -> Optional[str]:
        """Extract duration information from context"""
        duration_pattern = r'(?:for|since|lasting|duration)\s+(\d+\s+(?:days?|weeks?|months?|years?))'
        match = re.search(duration_pattern, context, re.IGNORECASE)
        return match.group(1) if match else None
    
    def _extract_frequency(self, context: str) -> Optional[str]:
        """Extract frequency information from context"""
        frequency_patterns = [
            r'(once|twice|thrice|\d+\s*times)\s+(?:daily|per\s+day|a\s+day)',
            r'every\s+(\d+\s+hours?)',
            r'(\d+)\s*times?\s*(?:daily|per\s+day)'
        ]
        
        for pattern in frequency_patterns:
            match = re.search(pattern, context, re.IGNORECASE)
            if match:
                return match.group(0)
        return None
    
    def _extract_unit(self, text: str, vital_type: str) -> Optional[str]:
        """Extract unit for vital signs"""
        unit_patterns = {
            'blood_pressure': r'mmHg',
            'temperature': r'°?[CF]',
            'heart_rate': r'bpm|/min',
            'respiratory_rate': r'/min',
            'weight': r'kg|lbs?',
            'height': r'cm|ft|inches?'
        }
        
        pattern = unit_patterns.get(vital_type, '')
        if pattern:
            match = re.search(pattern, text, re.IGNORECASE)
            return match.group(0) if match else None
        return None
    
    def _find_position(self, text: str, term: str) -> Tuple[int, int]:
        """Find position of term in text"""
        pos = text.find(term)
        if pos != -1:
            return (pos, pos + len(term))
        return (0, 0)

class OCRProcessor:
    """
    Handles OCR processing for handwritten and printed medical documents
    """
    
    def __init__(self):
        self.logger = logging.getLogger(__name__)
        self.tesseract_available = TESSERACT_AVAILABLE
        self.pil_available = PIL_AVAILABLE
        
        if not self.tesseract_available:
            self.logger.warning("⚠️ Tesseract OCR not available. Install pytesseract for image processing.")
        
        if not self.pil_available:
            self.logger.warning("⚠️ PIL not available. Install Pillow for image processing.")
    
    def process_image(self, image_data: Union[str, bytes], file_format: str = None) -> Tuple[str, float]:
        """
        Process image and extract text using OCR
        Returns: (extracted_text, confidence_score)
        """
        if not self.tesseract_available or not self.pil_available:
            return "OCR not available", 0.0
        
        try:
            # Handle base64 encoded images
            if isinstance(image_data, str):
                # Remove data URL prefix if present
                if image_data.startswith('data:image'):
                    image_data = image_data.split(',')[1]
                image_data = base64.b64decode(image_data)
            
            # Open and preprocess image
            image = Image.open(io.BytesIO(image_data))
            processed_image = self._preprocess_image(image)
            
            # Extract text using Tesseract
            custom_config = r'--oem 3 --psm 6 -c tessedit_char_whitelist=0123456789ABCDEFGHIJKLMNOPQRSTUVWXYZabcdefghijklmnopqrstuvwxyz.,;:!?()[]{}/@#$%^&*-_+=|<>/"'
            extracted_text = pytesseract.image_to_string(processed_image, config=custom_config)
            
            # Calculate confidence score
            confidence = self._calculate_ocr_confidence(processed_image, extracted_text)
            
            self.logger.info(f"📸 OCR extracted {len(extracted_text)} characters with {confidence:.1%} confidence")
            return extracted_text, confidence
            
        except Exception as e:
            self.logger.error(f"❌ OCR processing failed: {e}")
            return "", 0.0
    
    def _preprocess_image(self, image: 'Image') -> 'Image':
        """Preprocess image for better OCR accuracy"""
        # Convert to grayscale
        if image.mode != 'L':
            image = image.convert('L')
        
        # Enhance contrast
        enhancer = ImageEnhance.Contrast(image)
        image = enhancer.enhance(2.0)
        
        # Enhance sharpness
        enhancer = ImageEnhance.Sharpness(image)
        image = enhancer.enhance(2.0)
        
        # Resize if too small
        width, height = image.size
        if width < 300 or height < 300:
            scale_factor = max(300 / width, 300 / height)
            new_size = (int(width * scale_factor), int(height * scale_factor))
            image = image.resize(new_size, Image.Resampling.LANCZOS)
        
        return image
    
    def _calculate_ocr_confidence(self, image: 'Image', text: str) -> float:
        """Calculate confidence score for OCR results"""
        if not self.tesseract_available:
            return 0.0
        
        try:
            # Get word-level confidence data
            data = pytesseract.image_to_data(image, output_type=pytesseract.Output.DICT)
            confidences = [int(conf) for conf in data['conf'] if int(conf) > 0]
            
            if confidences:
                avg_confidence = sum(confidences) / len(confidences)
                return avg_confidence / 100.0  # Convert to 0-1 scale
            
            # Fallback: basic text quality assessment
            if text and len(text.strip()) > 10:
                # Check for reasonable character distribution
                alpha_ratio = sum(c.isalpha() for c in text) / len(text)
                return min(alpha_ratio * 1.2, 1.0)
            
            return 0.1  # Very low confidence for empty/short text
            
        except Exception:
            return 0.3  # Default moderate confidence

class MedicalDocumentAnalyzer:
    """
    Main class for analyzing medical documents and extracting clinical information
    """
    
    def __init__(self, gemini_api=None):
        self.logger = logging.getLogger(__name__)
        self.term_extractor = MedicalTermExtractor()
        self.ocr_processor = OCRProcessor()
        self.gemini_api = gemini_api
    
    def analyze_document(self, document_data: Union[str, bytes], 
                        document_type: DocumentType = DocumentType.UNKNOWN,
                        use_ai_enhancement: bool = True) -> DocumentAnalysisResult:
        """
        Analyze medical document and extract clinical information
        """
        self.logger.info(f"📄 Starting analysis of {document_type.value} document")
        
        # Initialize result
        result = DocumentAnalysisResult(document_type=document_type)
        
        # Extract text from document
        if isinstance(document_data, bytes) or (isinstance(document_data, str) and document_data.startswith('data:image')):
            # Image document - use OCR
            extracted_text, ocr_confidence = self.ocr_processor.process_image(document_data)
            result.extracted_text = extracted_text
            result.text_quality_score = ocr_confidence
            result.ocr_used = True
        else:
            # Text document
            result.extracted_text = document_data
            result.text_quality_score = 0.9  # High quality for text input
            result.ocr_used = False
        
        # Analyze extracted text
        if result.extracted_text:
            # Extract clinical information
            result.symptoms = self.term_extractor.extract_symptoms(result.extracted_text)
            result.medications = self.term_extractor.extract_medications(result.extracted_text)
            result.vitals = self.term_extractor.extract_vitals(result.extracted_text)
            result.diagnoses = self.term_extractor.extract_diagnoses(result.extracted_text)
            
            # Extract patient information
            result.patient_info = self._extract_patient_info(result.extracted_text)
            
            # Calculate analysis confidence
            result.analysis_confidence = self._calculate_analysis_confidence(result)
            
            # Calculate extraction completeness
            result.extraction_completeness = self._calculate_completeness(result)
            
            # Enhance with AI if available and requested
            if use_ai_enhancement and self.gemini_api:
                result = self._enhance_with_ai(result)
        
        self.logger.info(f"✅ Analysis complete. Extracted: {len(result.symptoms)} symptoms, "
                        f"{len(result.medications)} medications, {len(result.vitals)} vitals, "
                        f"{len(result.diagnoses)} diagnoses")
        
        return result
    
    def suggest_tradmed_mappings(self, analysis_result: DocumentAnalysisResult, 
                               patient_context=None) -> List[Dict[str, Any]]:
        """
        Generate TRADMED diagnosis suggestions based on document analysis
        """
        suggestions = []
        
        # Combine all clinical information for AI analysis
        clinical_summary = self._create_clinical_summary(analysis_result)
        
        if self.gemini_api and clinical_summary:
            # Use AI to generate TRADMED suggestions
            ai_suggestions = self.gemini_api.suggest_tradmed_from_symptoms(
                symptoms=clinical_summary['symptoms'],
                vitals=clinical_summary['vitals'],
                patient_context=patient_context
            )
            
            if ai_suggestions:
                suggestions.extend(ai_suggestions)
        
        # Add rule-based suggestions based on extracted symptoms
        rule_based_suggestions = self._generate_rule_based_suggestions(analysis_result)
        suggestions.extend(rule_based_suggestions)
        
        # Remove duplicates and rank
        unique_suggestions = self._deduplicate_suggestions(suggestions)
        ranked_suggestions = self._rank_tradmed_suggestions(unique_suggestions, analysis_result)
        
        self.logger.info(f"🌿 Generated {len(ranked_suggestions)} TRADMED suggestions")
        return ranked_suggestions[:10]  # Return top 10
    
    def _extract_patient_info(self, text: str) -> Dict[str, Any]:
        """Extract patient demographic information from text"""
        info = {}
        
        # Age patterns
        age_patterns = [
            r'(?:age|aged)\s*:?\s*(\d+)\s*(?:years?|yrs?)?',
            r'(\d+)\s*(?:years?|yrs?)\s*old',
            r'patient.*?(\d+)\s*(?:years?|yrs?)'
        ]
        
        for pattern in age_patterns:
            match = re.search(pattern, text, re.IGNORECASE)
            if match:
                info['age'] = int(match.group(1))
                break
        
        # Gender patterns
        gender_patterns = [
            r'(?:gender|sex)\s*:?\s*(male|female|m|f)',
            r'\b(male|female|man|woman|boy|girl)\b'
        ]
        
        for pattern in gender_patterns:
            match = re.search(pattern, text, re.IGNORECASE)
            if match:
                gender = match.group(1).lower()
                if gender in ['male', 'm', 'man', 'boy']:
                    info['gender'] = 'male'
                elif gender in ['female', 'f', 'woman', 'girl']:
                    info['gender'] = 'female'
                break
        
        # Name pattern
        name_pattern = r'(?:patient|name)\s*:?\s*([A-Z][a-z]+(?:\s+[A-Z][a-z]+)*)'
        match = re.search(name_pattern, text)
        if match:
            info['name'] = match.group(1)
        
        return info
    
    def _calculate_analysis_confidence(self, result: DocumentAnalysisResult) -> float:
        """Calculate overall analysis confidence"""
        confidence_factors = []
        
        # Text quality
        confidence_factors.append(result.text_quality_score * 0.3)
        
        # Extraction success
        extraction_score = 0.0
        if result.symptoms:
            extraction_score += 0.3
        if result.medications:
            extraction_score += 0.2
        if result.vitals:
            extraction_score += 0.2
        if result.diagnoses:
            extraction_score += 0.3
        
        confidence_factors.append(extraction_score * 0.4)
        
        # Individual item confidences
        item_confidences = []
        for symptom in result.symptoms:
            item_confidences.append(symptom.confidence)
        for medication in result.medications:
            item_confidences.append(medication.confidence)
        for vital in result.vitals:
            item_confidences.append(vital.confidence)
        for diagnosis in result.diagnoses:
            item_confidences.append(diagnosis.confidence)
        
        if item_confidences:
            avg_item_confidence = sum(item_confidences) / len(item_confidences)
            confidence_factors.append(avg_item_confidence * 0.3)
        
        return sum(confidence_factors) if confidence_factors else 0.0
    
    def _calculate_completeness(self, result: DocumentAnalysisResult) -> float:
        """Calculate extraction completeness score"""
        completeness = 0.0
        
        # Check for presence of different types of information
        if result.symptoms:
            completeness += 0.4  # Symptoms are most important
        if result.diagnoses:
            completeness += 0.3  # Diagnoses are very important
        if result.medications:
            completeness += 0.2  # Medications provide context
        if result.vitals:
            completeness += 0.1  # Vitals add supporting information
        
        return min(completeness, 1.0)
    
    def _enhance_with_ai(self, result: DocumentAnalysisResult) -> DocumentAnalysisResult:
        """Enhance extraction results using AI"""
        try:
            if self.gemini_api:
                # Get AI interpretation of the document
                ai_interpretation = self.gemini_api.analyze_medical_document(result.extracted_text)
                
                if ai_interpretation:
                    # Merge AI findings with extracted information
                    result.tradmed_suggestions = ai_interpretation.get('tradmed_suggestions', [])
                    
                    # Enhance symptom analysis
                    ai_symptoms = ai_interpretation.get('symptoms', [])
                    for ai_symptom in ai_symptoms:
                        # Check if already extracted
                        existing = next((s for s in result.symptoms if s.symptom_name.lower() == ai_symptom.get('name', '').lower()), None)
                        if not existing:
                            result.symptoms.append(ExtractedSymptom(
                                symptom_name=ai_symptom.get('name', ''),
                                severity=ai_symptom.get('severity'),
                                confidence=0.8,
                                source_text="AI interpretation"
                            ))
                
        except Exception as e:
            self.logger.error(f"❌ AI enhancement failed: {e}")
        
        return result
    
    def _create_clinical_summary(self, result: DocumentAnalysisResult) -> Dict[str, Any]:
        """Create summary of clinical information for AI processing"""
        return {
            'symptoms': [s.symptom_name for s in result.symptoms],
            'vitals': {v.vital_type: v.value for v in result.vitals},
            'medications': [m.medication_name for m in result.medications],
            'diagnoses': [d.diagnosis_name for d in result.diagnoses],
            'patient_info': result.patient_info
        }
    
    def _generate_rule_based_suggestions(self, result: DocumentAnalysisResult) -> List[Dict[str, Any]]:
        """Generate TRADMED suggestions using rule-based mapping"""
        suggestions = []
        
        # Simple symptom-to-TRADMED mappings
        tradmed_mappings = {
            'fever': [
                {'system': 'ayurveda', 'diagnosis': 'Jwara', 'confidence': 0.8},
                {'system': 'unani', 'diagnosis': 'Hummah', 'confidence': 0.7}
            ],
            'headache': [
                {'system': 'ayurveda', 'diagnosis': 'Shirashoola', 'confidence': 0.8},
                {'system': 'tcm', 'diagnosis': 'Tou Tong', 'confidence': 0.7}
            ],
            'joint pain': [
                {'system': 'ayurveda', 'diagnosis': 'Sandhigata Vata', 'confidence': 0.8},
                {'system': 'tcm', 'diagnosis': 'Bi Syndrome', 'confidence': 0.7}
            ],
            'anxiety': [
                {'system': 'ayurveda', 'diagnosis': 'Chittodvega', 'confidence': 0.7},
                {'system': 'tcm', 'diagnosis': 'Shen Disturbance', 'confidence': 0.6}
            ]
        }
        
        for symptom in result.symptoms:
            symptom_name = symptom.symptom_name.lower()
            for mapping_key, mappings in tradmed_mappings.items():
                if mapping_key in symptom_name:
                    for mapping in mappings:
                        suggestions.append({
                            'tradmed_system': mapping['system'],
                            'diagnosis': mapping['diagnosis'],
                            'confidence': mapping['confidence'] * symptom.confidence,
                            'reasoning': f"Rule-based mapping for symptom: {symptom.symptom_name}",
                            'source': 'rule_based'
                        })
        
        return suggestions
    
    def _deduplicate_suggestions(self, suggestions: List[Dict[str, Any]]) -> List[Dict[str, Any]]:
        """Remove duplicate suggestions"""
        seen = set()
        unique_suggestions = []
        
        for suggestion in suggestions:
            key = (suggestion.get('tradmed_system', ''), suggestion.get('diagnosis', ''))
            if key not in seen:
                seen.add(key)
                unique_suggestions.append(suggestion)
        
        return unique_suggestions
    
    def _rank_tradmed_suggestions(self, suggestions: List[Dict[str, Any]], 
                                 analysis_result: DocumentAnalysisResult) -> List[Dict[str, Any]]:
        """Rank TRADMED suggestions by relevance and confidence"""
        # Add ranking score to each suggestion
        for suggestion in suggestions:
            base_confidence = suggestion.get('confidence', 0.0)
            
            # Boost for AI-generated suggestions
            if suggestion.get('source') == 'ai':
                base_confidence *= 1.2
            
            # Boost based on number of matching symptoms
            symptom_boost = len(analysis_result.symptoms) * 0.05
            base_confidence += symptom_boost
            
            # Boost for high-quality document analysis
            quality_boost = analysis_result.analysis_confidence * 0.1
            base_confidence += quality_boost
            
            suggestion['ranking_score'] = min(base_confidence, 1.0)
        
        # Sort by ranking score
        return sorted(suggestions, key=lambda x: x.get('ranking_score', 0.0), reverse=True)
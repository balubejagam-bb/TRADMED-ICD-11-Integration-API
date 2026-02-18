"""
Voice and OCR Integration System - HACKATHON REQUIREMENT #6
Provides speech-to-text for symptom input and image-to-text for handwritten prescriptions
"""

import logging
import json
import base64
import io
import wave
import tempfile
import os
from typing import Dict, List, Any, Optional, Union, Tuple
from dataclasses import dataclass, field
from datetime import datetime
from enum import Enum

# Audio processing imports (with fallbacks)
try:
    import speech_recognition as sr
    SPEECH_RECOGNITION_AVAILABLE = True
except ImportError:
    SPEECH_RECOGNITION_AVAILABLE = False

try:
    import pyaudio
    PYAUDIO_AVAILABLE = True
except ImportError:
    PYAUDIO_AVAILABLE = False

try:
    from pydub import AudioSegment
    PYDUB_AVAILABLE = True
except ImportError:
    PYDUB_AVAILABLE = False

# Web API imports
try:
    import requests
    REQUESTS_AVAILABLE = True
except ImportError:
    REQUESTS_AVAILABLE = False

logger = logging.getLogger(__name__)

class AudioFormat(Enum):
    WAV = "wav"
    MP3 = "mp3"
    FLAC = "flac"
    OGG = "ogg"
    WEBM = "webm"

class SpeechRecognitionEngine(Enum):
    GOOGLE = "google"
    WHISPER_ONLINE = "whisper_online"
    SPHINX = "sphinx"
    BING = "bing"
    HOUNDIFY = "houndify"

class Language(Enum):
    ENGLISH = "en-US"
    HINDI = "hi-IN"
    TAMIL = "ta-IN"
    TELUGU = "te-IN"
    BENGALI = "bn-IN"
    MARATHI = "mr-IN"
    GUJARATI = "gu-IN"
    KANNADA = "kn-IN"
    MALAYALAM = "ml-IN"
    PUNJABI = "pa-IN"
    URDU = "ur-IN"
    CHINESE = "zh-CN"
    SPANISH = "es-ES"
    FRENCH = "fr-FR"
    GERMAN = "de-DE"
    ARABIC = "ar-SA"

@dataclass
class SpeechRecognitionResult:
    """Result from speech recognition processing"""
    transcribed_text: str
    confidence: float
    language_detected: str
    processing_time: float
    engine_used: str
    
    # Medical entity extraction
    medical_terms_detected: List[str] = field(default_factory=list)
    symptoms_mentioned: List[str] = field(default_factory=list)
    medications_mentioned: List[str] = field(default_factory=list)
    
    # Audio quality metrics
    audio_quality_score: float = 0.0
    noise_level: float = 0.0
    clarity_score: float = 0.0
    
    # Metadata
    timestamp: datetime = field(default_factory=datetime.now)
    audio_duration: float = 0.0

@dataclass
class VoiceCommand:
    """Structured voice command for medical input"""
    command_type: str  # symptom_report, medication_query, general_question
    intent: str
    entities: Dict[str, Any] = field(default_factory=dict)
    confidence: float = 0.0
    raw_text: str = ""

class MedicalSpeechProcessor:
    """
    Processes medical speech input and extracts clinical information
    """
    
    def __init__(self):
        self.logger = logging.getLogger(__name__)
        self.recognizer = sr.Recognizer() if SPEECH_RECOGNITION_AVAILABLE else None
        self.microphone = sr.Microphone() if SPEECH_RECOGNITION_AVAILABLE and PYAUDIO_AVAILABLE else None
        
        # Medical vocabulary for better recognition
        self.medical_keywords = {
            'symptoms': [
                'pain', 'ache', 'fever', 'headache', 'nausea', 'vomiting', 'diarrhea',
                'constipation', 'fatigue', 'weakness', 'dizziness', 'cough', 'cold',
                'flu', 'sore throat', 'runny nose', 'congestion', 'shortness of breath',
                'chest pain', 'abdominal pain', 'back pain', 'joint pain', 'muscle pain',
                'burning sensation', 'itching', 'rash', 'swelling', 'inflammation',
                'insomnia', 'anxiety', 'depression', 'stress', 'palpitations'
            ],
            'medications': [
                'tablet', 'capsule', 'syrup', 'injection', 'cream', 'ointment',
                'paracetamol', 'ibuprofen', 'aspirin', 'antibiotic', 'antacid',
                'insulin', 'prescription', 'medicine', 'drug', 'dosage', 'mg', 'ml'
            ],
            'body_parts': [
                'head', 'neck', 'chest', 'back', 'abdomen', 'stomach', 'arm', 'leg',
                'hand', 'foot', 'eye', 'ear', 'nose', 'throat', 'heart', 'lung',
                'liver', 'kidney', 'brain', 'skin', 'joint', 'muscle', 'bone'
            ],
            'temporal': [
                'today', 'yesterday', 'morning', 'evening', 'night', 'week', 'month',
                'days', 'hours', 'minutes', 'since', 'for', 'ago', 'recently',
                'suddenly', 'gradually', 'chronic', 'acute'
            ]
        }
        
        if not SPEECH_RECOGNITION_AVAILABLE:
            self.logger.warning("⚠️ SpeechRecognition not available. Install speech_recognition package.")
        
        if not PYAUDIO_AVAILABLE:
            self.logger.warning("⚠️ PyAudio not available. Install pyaudio for microphone access.")
    
    def transcribe_audio(self, audio_data: Union[str, bytes], 
                        audio_format: AudioFormat = AudioFormat.WAV,
                        language: Language = Language.ENGLISH,
                        engine: SpeechRecognitionEngine = SpeechRecognitionEngine.GOOGLE) -> SpeechRecognitionResult:
        """
        Transcribe audio data to text using specified recognition engine
        """
        if not SPEECH_RECOGNITION_AVAILABLE:
            return SpeechRecognitionResult(
                transcribed_text="Speech recognition not available",
                confidence=0.0,
                language_detected=language.value,
                processing_time=0.0,
                engine_used="none"
            )
        
        start_time = datetime.now()
        
        try:
            # Handle different audio input types
            audio_file = self._prepare_audio_file(audio_data, audio_format)
            
            # Load audio file
            with sr.AudioFile(audio_file) as source:
                # Adjust for ambient noise
                self.recognizer.adjust_for_ambient_noise(source, duration=0.5)
                audio = self.recognizer.record(source)
            
            # Perform speech recognition
            transcribed_text = self._recognize_speech(audio, engine, language)
            
            # Calculate processing time
            processing_time = (datetime.now() - start_time).total_seconds()
            
            # Analyze audio quality
            quality_metrics = self._analyze_audio_quality(audio_file)
            
            # Extract medical entities
            medical_entities = self._extract_medical_entities(transcribed_text)
            
            # Create result
            result = SpeechRecognitionResult(
                transcribed_text=transcribed_text,
                confidence=0.8,  # Default confidence, would be engine-specific
                language_detected=language.value,
                processing_time=processing_time,
                engine_used=engine.value,
                medical_terms_detected=medical_entities['medical_terms'],
                symptoms_mentioned=medical_entities['symptoms'],
                medications_mentioned=medical_entities['medications'],
                audio_quality_score=quality_metrics['quality'],
                noise_level=quality_metrics['noise'],
                clarity_score=quality_metrics['clarity']
            )
            
            # Clean up temporary file
            if hasattr(audio_file, 'name') and os.path.exists(audio_file.name):
                os.unlink(audio_file.name)
            
            self.logger.info(f"🎙️ Transcribed {len(transcribed_text)} characters in {processing_time:.2f}s")
            return result
            
        except Exception as e:
            self.logger.error(f"❌ Speech recognition failed: {e}")
            return SpeechRecognitionResult(
                transcribed_text="",
                confidence=0.0,
                language_detected=language.value,
                processing_time=0.0,
                engine_used=engine.value
            )
    
    def record_from_microphone(self, duration: int = 5, 
                              language: Language = Language.ENGLISH) -> SpeechRecognitionResult:
        """
        Record audio from microphone and transcribe
        """
        if not self.microphone or not PYAUDIO_AVAILABLE:
            return SpeechRecognitionResult(
                transcribed_text="Microphone not available",
                confidence=0.0,
                language_detected=language.value,
                processing_time=0.0,
                engine_used="none"
            )
        
        try:
            self.logger.info(f"🎤 Starting {duration}s recording...")
            
            with self.microphone as source:
                # Adjust for ambient noise
                self.recognizer.adjust_for_ambient_noise(source)
                self.logger.info("🔴 Recording... Speak now!")
                
                # Record audio
                audio = self.recognizer.listen(source, timeout=1, phrase_time_limit=duration)
            
            self.logger.info("⏹️ Recording complete, processing...")
            
            # Process the recorded audio
            result = self._process_recorded_audio(audio, language)
            result.audio_duration = duration
            
            return result
            
        except sr.WaitTimeoutError:
            return SpeechRecognitionResult(
                transcribed_text="No speech detected",
                confidence=0.0,
                language_detected=language.value,
                processing_time=0.0,
                engine_used="timeout"
            )
        except Exception as e:
            self.logger.error(f"❌ Microphone recording failed: {e}")
            return SpeechRecognitionResult(
                transcribed_text="Recording failed",
                confidence=0.0,
                language_detected=language.value,
                processing_time=0.0,
                engine_used="error"
            )
    
    def parse_voice_command(self, transcribed_text: str) -> VoiceCommand:
        """
        Parse transcribed text into structured medical voice command
        """
        text_lower = transcribed_text.lower()
        
        # Detect command type
        command_type = self._detect_command_type(text_lower)
        
        # Extract intent and entities based on command type
        if command_type == "symptom_report":
            intent, entities = self._parse_symptom_command(text_lower)
        elif command_type == "medication_query":
            intent, entities = self._parse_medication_command(text_lower)
        elif command_type == "general_question":
            intent, entities = self._parse_general_question(text_lower)
        else:
            intent = "unknown"
            entities = {}
        
        # Calculate confidence based on clarity and medical term detection
        confidence = self._calculate_command_confidence(text_lower, entities)
        
        return VoiceCommand(
            command_type=command_type,
            intent=intent,
            entities=entities,
            confidence=confidence,
            raw_text=transcribed_text
        )
    
    def _prepare_audio_file(self, audio_data: Union[str, bytes], 
                           audio_format: AudioFormat) -> Union[str, io.BytesIO]:
        """Prepare audio file for processing"""
        if isinstance(audio_data, str):
            # Handle base64 encoded audio
            if audio_data.startswith('data:audio'):
                audio_data = audio_data.split(',')[1]
            audio_bytes = base64.b64decode(audio_data)
        else:
            audio_bytes = audio_data
        
        # Create temporary file
        suffix = f".{audio_format.value}"
        temp_file = tempfile.NamedTemporaryFile(delete=False, suffix=suffix)
        temp_file.write(audio_bytes)
        temp_file.close()
        
        return temp_file.name
    
    def _recognize_speech(self, audio, engine: SpeechRecognitionEngine, 
                         language: Language) -> str:
        """Perform speech recognition using specified engine"""
        try:
            if engine == SpeechRecognitionEngine.GOOGLE:
                return self.recognizer.recognize_google(audio, language=language.value)
            elif engine == SpeechRecognitionEngine.SPHINX:
                return self.recognizer.recognize_sphinx(audio)
            elif engine == SpeechRecognitionEngine.BING:
                # Would need API key
                return self.recognizer.recognize_bing(audio, language=language.value)
            else:
                # Fallback to Google
                return self.recognizer.recognize_google(audio, language=language.value)
        except sr.UnknownValueError:
            return "Could not understand audio"
        except sr.RequestError as e:
            return f"Recognition service error: {e}"
    
    def _process_recorded_audio(self, audio, language: Language) -> SpeechRecognitionResult:
        """Process recorded audio and create result"""
        start_time = datetime.now()
        
        try:
            # Transcribe using Google Speech Recognition
            transcribed_text = self.recognizer.recognize_google(audio, language=language.value)
            confidence = 0.8  # Default confidence for Google
            
        except sr.UnknownValueError:
            transcribed_text = "Could not understand the audio"
            confidence = 0.0
        except sr.RequestError:
            transcribed_text = "Speech recognition service unavailable"
            confidence = 0.0
        
        processing_time = (datetime.now() - start_time).total_seconds()
        
        # Extract medical entities
        medical_entities = self._extract_medical_entities(transcribed_text)
        
        return SpeechRecognitionResult(
            transcribed_text=transcribed_text,
            confidence=confidence,
            language_detected=language.value,
            processing_time=processing_time,
            engine_used="google",
            medical_terms_detected=medical_entities['medical_terms'],
            symptoms_mentioned=medical_entities['symptoms'],
            medications_mentioned=medical_entities['medications'],
            audio_quality_score=0.8,  # Estimated for live recording
            noise_level=0.2,
            clarity_score=0.8
        )
    
    def _analyze_audio_quality(self, audio_file_path: str) -> Dict[str, float]:
        """Analyze audio quality metrics"""
        # Basic quality metrics (would be enhanced with audio analysis libraries)
        return {
            'quality': 0.8,
            'noise': 0.2,
            'clarity': 0.8
        }
    
    def _extract_medical_entities(self, text: str) -> Dict[str, List[str]]:
        """Extract medical entities from transcribed text"""
        text_lower = text.lower()
        
        detected_entities = {
            'medical_terms': [],
            'symptoms': [],
            'medications': []
        }
        
        # Check for symptoms
        for symptom in self.medical_keywords['symptoms']:
            if symptom in text_lower:
                detected_entities['symptoms'].append(symptom)
                detected_entities['medical_terms'].append(symptom)
        
        # Check for medications
        for medication in self.medical_keywords['medications']:
            if medication in text_lower:
                detected_entities['medications'].append(medication)
                detected_entities['medical_terms'].append(medication)
        
        # Check for body parts (as context for symptoms)
        for body_part in self.medical_keywords['body_parts']:
            if body_part in text_lower:
                detected_entities['medical_terms'].append(body_part)
        
        return detected_entities
    
    def _detect_command_type(self, text: str) -> str:
        """Detect the type of voice command"""
        symptom_indicators = [
            'i have', 'i am experiencing', 'i feel', 'my', 'pain in', 'suffering from',
            'symptom', 'problem with', 'hurt', 'ache', 'discomfort'
        ]
        
        medication_indicators = [
            'medication', 'medicine', 'tablet', 'pill', 'prescription', 'drug',
            'taking', 'prescribed', 'dosage'
        ]
        
        question_indicators = [
            'what is', 'how to', 'can you', 'tell me', 'explain', 'help me',
            'what are the', 'how does'
        ]
        
        if any(indicator in text for indicator in symptom_indicators):
            return "symptom_report"
        elif any(indicator in text for indicator in medication_indicators):
            return "medication_query"
        elif any(indicator in text for indicator in question_indicators):
            return "general_question"
        else:
            return "unknown"
    
    def _parse_symptom_command(self, text: str) -> Tuple[str, Dict[str, Any]]:
        """Parse symptom reporting command"""
        entities = {
            'symptoms': [],
            'body_parts': [],
            'severity': None,
            'duration': None
        }
        
        # Extract symptoms
        for symptom in self.medical_keywords['symptoms']:
            if symptom in text:
                entities['symptoms'].append(symptom)
        
        # Extract body parts
        for body_part in self.medical_keywords['body_parts']:
            if body_part in text:
                entities['body_parts'].append(body_part)
        
        # Extract severity
        severity_patterns = ['mild', 'moderate', 'severe', 'intense', 'slight']
        for severity in severity_patterns:
            if severity in text:
                entities['severity'] = severity
                break
        
        # Extract duration
        import re
        duration_pattern = r'(\d+)\s+(days?|weeks?|months?|hours?)'
        match = re.search(duration_pattern, text)
        if match:
            entities['duration'] = f"{match.group(1)} {match.group(2)}"
        
        intent = "report_symptoms"
        return intent, entities
    
    def _parse_medication_command(self, text: str) -> Tuple[str, Dict[str, Any]]:
        """Parse medication query command"""
        entities = {
            'medications': [],
            'dosage': None,
            'frequency': None,
            'query_type': 'general'
        }
        
        # Extract medications
        for medication in self.medical_keywords['medications']:
            if medication in text:
                entities['medications'].append(medication)
        
        # Determine query type
        if 'side effect' in text or 'adverse' in text:
            entities['query_type'] = 'side_effects'
        elif 'dosage' in text or 'how much' in text:
            entities['query_type'] = 'dosage'
        elif 'interaction' in text:
            entities['query_type'] = 'interactions'
        
        intent = "medication_query"
        return intent, entities
    
    def _parse_general_question(self, text: str) -> Tuple[str, Dict[str, Any]]:
        """Parse general medical question"""
        entities = {
            'topic': None,
            'question_type': 'general'
        }
        
        # Detect question topic
        if any(symptom in text for symptom in self.medical_keywords['symptoms']):
            entities['topic'] = 'symptoms'
        elif any(med in text for med in self.medical_keywords['medications']):
            entities['topic'] = 'medications'
        elif 'treatment' in text or 'cure' in text:
            entities['topic'] = 'treatment'
        elif 'prevention' in text or 'prevent' in text:
            entities['topic'] = 'prevention'
        
        intent = "ask_question"
        return intent, entities
    
    def _calculate_command_confidence(self, text: str, entities: Dict[str, Any]) -> float:
        """Calculate confidence score for parsed command"""
        base_confidence = 0.5
        
        # Boost for detected medical terms
        medical_term_count = sum(len(v) if isinstance(v, list) else (1 if v else 0) 
                               for v in entities.values())
        medical_boost = min(medical_term_count * 0.1, 0.3)
        
        # Boost for clear sentence structure
        structure_boost = 0.1 if len(text.split()) > 3 else 0.0
        
        # Boost for specific entities
        entity_boost = 0.1 if any(entities.get(key) for key in ['symptoms', 'medications']) else 0.0
        
        final_confidence = base_confidence + medical_boost + structure_boost + entity_boost
        return min(final_confidence, 1.0)

class VoiceInterfaceManager:
    """
    Manages voice interface for medical applications
    """
    
    def __init__(self, gemini_api=None):
        self.logger = logging.getLogger(__name__)
        self.speech_processor = MedicalSpeechProcessor()
        self.gemini_api = gemini_api
        self.conversation_context = []
    
    def process_voice_input(self, audio_data: Union[str, bytes], 
                           language: Language = Language.ENGLISH) -> Dict[str, Any]:
        """
        Process voice input and return structured medical information
        """
        # Transcribe audio
        transcription_result = self.speech_processor.transcribe_audio(
            audio_data, language=language
        )
        
        if not transcription_result.transcribed_text or transcription_result.confidence < 0.3:
            return {
                'success': False,
                'message': 'Could not understand the audio clearly',
                'transcription': transcription_result.transcribed_text,
                'confidence': transcription_result.confidence
            }
        
        # Parse voice command
        voice_command = self.speech_processor.parse_voice_command(
            transcription_result.transcribed_text
        )
        
        # Generate response based on command
        response = self._generate_response(voice_command, transcription_result)
        
        # Update conversation context
        self.conversation_context.append({
            'input': transcription_result.transcribed_text,
            'command': voice_command,
            'response': response,
            'timestamp': datetime.now()
        })
        
        # Keep only last 10 interactions
        self.conversation_context = self.conversation_context[-10:]
        
        return {
            'success': True,
            'transcription': transcription_result.transcribed_text,
            'confidence': transcription_result.confidence,
            'command_type': voice_command.command_type,
            'intent': voice_command.intent,
            'entities': voice_command.entities,
            'response': response,
            'medical_terms_detected': transcription_result.medical_terms_detected
        }
    
    def _generate_response(self, command: VoiceCommand, 
                          transcription: SpeechRecognitionResult) -> Dict[str, Any]:
        """Generate appropriate response based on voice command"""
        
        if command.command_type == "symptom_report":
            return self._handle_symptom_report(command)
        elif command.command_type == "medication_query":
            return self._handle_medication_query(command)
        elif command.command_type == "general_question":
            return self._handle_general_question(command)
        else:
            return {
                'type': 'clarification',
                'message': 'I didn\'t understand that. Could you please repeat your medical question or describe your symptoms?'
            }
    
    def _handle_symptom_report(self, command: VoiceCommand) -> Dict[str, Any]:
        """Handle symptom reporting"""
        symptoms = command.entities.get('symptoms', [])
        body_parts = command.entities.get('body_parts', [])
        severity = command.entities.get('severity')
        duration = command.entities.get('duration')
        
        if not symptoms:
            return {
                'type': 'clarification',
                'message': 'I detected you want to report symptoms. Could you be more specific about what you\'re experiencing?'
            }
        
        # Create symptom summary
        symptom_summary = f"I understand you're experiencing: {', '.join(symptoms)}"
        if body_parts:
            symptom_summary += f" in your {', '.join(body_parts)}"
        if severity:
            symptom_summary += f" (severity: {severity})"
        if duration:
            symptom_summary += f" for {duration}"
        
        return {
            'type': 'symptom_acknowledged',
            'message': symptom_summary,
            'symptoms': symptoms,
            'body_parts': body_parts,
            'severity': severity,
            'duration': duration,
            'next_action': 'Would you like me to suggest possible traditional medicine approaches for these symptoms?'
        }
    
    def _handle_medication_query(self, command: VoiceCommand) -> Dict[str, Any]:
        """Handle medication queries"""
        medications = command.entities.get('medications', [])
        query_type = command.entities.get('query_type', 'general')
        
        if not medications:
            return {
                'type': 'clarification',
                'message': 'What specific medication would you like to know about?'
            }
        
        response_message = f"You asked about {', '.join(medications)}. "
        
        if query_type == 'side_effects':
            response_message += "For side effect information, please consult with a healthcare provider or check the medication label."
        elif query_type == 'dosage':
            response_message += "Dosage information should always come from your healthcare provider or the prescription label."
        elif query_type == 'interactions':
            response_message += "For drug interaction information, please consult your pharmacist or healthcare provider."
        else:
            response_message += "For medication information, please consult your healthcare provider."
        
        return {
            'type': 'medication_response',
            'message': response_message,
            'medications': medications,
            'query_type': query_type,
            'safety_notice': 'Always consult healthcare professionals for medication advice.'
        }
    
    def _handle_general_question(self, command: VoiceCommand) -> Dict[str, Any]:
        """Handle general medical questions"""
        topic = command.entities.get('topic', 'general')
        
        response_templates = {
            'symptoms': 'I can help you understand symptoms and suggest traditional medicine approaches. What specific symptoms are you concerned about?',
            'medications': 'For medication information, I recommend consulting with a healthcare provider or pharmacist for accurate and safe guidance.',
            'treatment': 'I can provide information about traditional medicine treatments. What condition are you interested in learning about?',
            'prevention': 'I can share general wellness and prevention tips from traditional medicine. What area of health are you focused on?'
        }
        
        message = response_templates.get(topic, 
            'I can help with medical questions related to symptoms, traditional medicine, and general health. What would you like to know?')
        
        return {
            'type': 'general_response',
            'message': message,
            'topic': topic,
            'follow_up': 'Feel free to ask about specific symptoms or traditional medicine approaches.'
        }
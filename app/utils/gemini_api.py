import urllib.request
import urllib.parse
import os
import json
import time
import logging
import re
from typing import Dict, List, Any, Optional, Tuple
from datetime import datetime
from dotenv import load_dotenv
from app.models import TradmedTerm, ICD11Term, User, Mapping, ChatSession, ChatMessage
from app.utils.tradmed_knowledge import get_knowledge_context
from app.utils.ai_prompt_manager import (
    AIPromptManager, AIInteractionType, AIPromptRequest, PatientContext
)

# Configure logging
logging.basicConfig(level=logging.INFO)
logger = logging.getLogger(__name__)

class GeminiAPI:
    def __init__(self):
        self.api_key, key_source = self._resolve_api_key()
        self.offline_mode = False
        if not self.api_key or len(self.api_key) < 20:  # Basic validation
            # Don't raise; run in offline fallback mode with deterministic stub responses
            logger.warning(f"⚠️ GEMINI_API_KEY not found or invalid (length: {len(self.api_key) if self.api_key else 0}). Running GeminiAPI in offline fallback mode.")
            self.offline_mode = True
            self.api_key = None
        else:
            logger.info(f"✅ GEMINI_API_KEY loaded from {key_source} (length: {len(self.api_key)})")
        
        # Prefer a stable model via SDK; allow override with GEMINI_MODEL env
        self.model_name = os.environ.get('GEMINI_MODEL', 'gemini-2.5-flash')
        logger.info(f"🤖 Using Gemini model: {self.model_name}")
        
        # REST endpoint fallback
        self.base_url = (
            f"https://generativelanguage.googleapis.com/v1beta/models/{self.model_name}:generateContent?key={self.api_key}"
            if self.api_key else ""
        )
        self.knowledge_context = get_knowledge_context()
        
        # Initialize the advanced prompt manager
        self.prompt_manager = AIPromptManager()
    
    def _resolve_api_key(self) -> Tuple[Optional[str], str]:
        """Resolve Gemini API key, preferring config.env when environment is unset."""

        existing_key = os.environ.get('GEMINI_API_KEY')
        if existing_key:
            return existing_key.strip(), 'environment'

        project_root = os.path.abspath(os.path.join(os.path.dirname(__file__), '..', '..'))
        config_env_path = os.path.join(project_root, 'config.env')
        if os.path.exists(config_env_path):
            load_dotenv(config_env_path, override=False)
            config_key = os.environ.get('GEMINI_API_KEY')
            if config_key:
                return config_key.strip(), 'config.env'

        load_dotenv(override=False)
        env_key = os.environ.get('GEMINI_API_KEY')
        if env_key:
            return env_key.strip(), '.env'

        return None, 'unset'

    def _make_api_request_with_timeout(self, prompt: str, timeout_seconds: int = 15, request_type: str = 'general') -> str:
        """API request with strict timeout handling for UI responsiveness"""
        
        # For reverse mapping and auto-mapping, use shorter timeouts
        if request_type in ['reverse_mapping', 'mapping', 'mapping_precise', 'auto_mapping']:
            timeout_seconds = 12  # Even shorter for UI operations
        
        try:
            # Use threading to enforce timeout
            import threading
            from queue import Queue
            
            result_queue = Queue()
            error_queue = Queue()
            
            def api_worker():
                try:
                    result = self._make_api_request(prompt, request_type=request_type)
                    result_queue.put(result)
                except Exception as e:
                    error_queue.put(e)
            
            # Start the API call in a separate thread
            worker_thread = threading.Thread(target=api_worker)
            worker_thread.daemon = True
            worker_thread.start()
            
            # Wait for result with timeout
            worker_thread.join(timeout=timeout_seconds)
            
            if worker_thread.is_alive():
                # Thread is still running - timeout occurred
                logger.warning(f"⏱️ API call timed out after {timeout_seconds}s for {request_type}")
                raise Exception(f"API call timed out after {timeout_seconds} seconds")
            
            # Check for errors
            if not error_queue.empty():
                raise error_queue.get()
            
            # Get the result
            if not result_queue.empty():
                return result_queue.get()
            else:
                raise Exception("No response received from API")
                
        except Exception as e:
            logger.warning(f"⚠️ API timeout for {request_type}, using offline fallback: {str(e)}")
            # Return offline data immediately
            return self._generate_offline_response(prompt, request_type)

    def chat_with_context(self, message: str, user: User, patient_context: Optional[PatientContext] = None) -> Dict[str, Any]:
        """Enhanced AI chat for medical queries using advanced prompt management"""
        
        try:
            # Create AI prompt request for general chat
            prompt_request = AIPromptRequest(
                interaction_type=AIInteractionType.CHAT_GENERAL,
                primary_input=message,
                patient_context=patient_context,
                user_role=user.role or 'user',
                additional_context={
                    'user_name': user.first_name,
                    'user_expertise': self._build_user_context(user),
                    'knowledge_base': 'TRADMED-ICD-11 Integration System'
                }
            )
            
            # Generate specialized prompt
            system_prompt, prompt_metadata = self.prompt_manager.generate_prompt(prompt_request)
            
            # Make API request with the generated prompt
            response = self._make_api_request(system_prompt)
            
            # Extract any suggested mappings and medicines from the response
            response_metadata = self._extract_comprehensive_metadata(response, message)
            
            # Combine prompt and response metadata
            combined_metadata = {**prompt_metadata, **response_metadata}
            
            return {
                'response': response,
                'metadata': combined_metadata,
                'intent': prompt_metadata.get('interaction_type', 'chat_general')
            }
            
        except Exception as e:
            logger.error(f"Error in chat_with_context: {str(e)}")
            return {
                'response': f"I apologize, but I encountered an error processing your request: {str(e)}. Please try rephrasing your question or contact support if the issue persists.",
                'metadata': {'error': str(e)},
                'intent': 'error'
            }
    
    def suggest_icd11_mapping_precise(self, tradmed_term: TradmedTerm, symptoms: str = "", patient_context: Optional[PatientContext] = None) -> List[Dict[str, Any]]:
        """Precise TRADMED to ICD-11 mapping using advanced AI prompts"""
        
        try:
            # Build input for mapping
            mapping_input = f"TRADMED Term: {tradmed_term.term_name}"
            if tradmed_term.system:
                mapping_input += f"\nSystem: {tradmed_term.system}"
            if tradmed_term.term_type:
                mapping_input += f"\nType: {tradmed_term.term_type}"
            if tradmed_term.description:
                mapping_input += f"\nDescription: {tradmed_term.description[:300]}"
            if symptoms:
                mapping_input += f"\nSymptoms: {symptoms[:200]}"
            
            # Create specialized mapping prompt request
            prompt_request = AIPromptRequest(
                interaction_type=AIInteractionType.MAPPING_PRECISE,
                primary_input=mapping_input,
                patient_context=patient_context,
                additional_context={
                    'tradmed_id': tradmed_term.id,
                    'tradmed_system': tradmed_term.system,
                    'tradmed_type': tradmed_term.term_type
                }
            )
            
            # Generate and execute specialized prompt
            system_prompt, metadata = self.prompt_manager.generate_prompt(prompt_request)
            # Use the larger token/candidate budget for precise mappings
            response = self._make_api_request(system_prompt, request_type='mapping_precise')
            
            # Parse the structured response for mapping suggestions
            suggestions = self._parse_mapping_response(response, tradmed_term)
            
            logger.info(f"Generated {len(suggestions)} precise mapping suggestions for {tradmed_term.term_name}")
            return suggestions
            
        except Exception as e:
            logger.error(f"Error in precise mapping for {tradmed_term.term_name}: {str(e)}")
            # Fallback to original method
            return self.suggest_icd11_mapping(tradmed_term, symptoms)
    
    def suggest_reverse_mapping(self, icd_code: str, icd_name: str = "", patient_context: Optional[PatientContext] = None) -> Dict[str, Any]:
        """FAST reverse lookup: ICD-11 to TRADMED mapping with timeout protection"""
        
        # IMMEDIATE offline fallback for common codes
        common_codes_offline = ['R50', 'E11', 'I10', 'J06', 'K29', 'M54', 'N39', 'R05', 'R07', 'R10']
        if any(icd_code.startswith(code) for code in common_codes_offline):
            logger.info(f"🚀 Using instant offline mapping for common code: {icd_code}")
            return self._generate_offline_reverse_mapping(icd_code, icd_name)
        
        try:
            # If in offline mode, return mock structured data immediately
            if self.offline_mode:
                logger.info(f"🧪 Offline mode: generating mock reverse mapping for {icd_code}")
                return self._generate_offline_reverse_mapping(icd_code, icd_name)
            
            # ULTRA-COMPACT prompt for speed
            compact_prompt = f"""ICD-11: {icd_code} - {icd_name or 'Condition'}

Provide TRADMED equivalents in this exact format:

AYURVEDIC: [Term] - [1-line description]
TCM: [Term] - [1-line description]
UNANI: [Term] - [1-line description]

TOP_HERBS:
- [Herb1] | [Dosage] | [Purpose]
- [Herb2] | [Dosage] | [Purpose]

DIET: Include:[foods] Avoid:[foods]

CONFIDENCE: [0.XX]
Keep response under 300 words."""

            # Use timeout-protected API call
            response = self._make_api_request_with_timeout(compact_prompt, timeout_seconds=10, request_type='reverse_mapping')
            
            # Fast parsing
            recommendations = self._parse_reverse_mapping_fast(response, icd_code)
            
            logger.info(f"✅ FAST reverse mapping completed for: {icd_code}")
            return recommendations
            
        except Exception as e:
            logger.warning(f"⚠️ Reverse mapping failed, using offline: {str(e)}")
            return self._generate_offline_reverse_mapping(icd_code, icd_name)
    
    def analyze_medical_document(self, document_text: str, document_type: str = "clinical_note", patient_context: Optional[PatientContext] = None) -> Dict[str, Any]:
        """Advanced medical document analysis with structured information extraction"""
        
        try:
            # Create document analysis prompt request
            prompt_request = AIPromptRequest(
                interaction_type=AIInteractionType.DOCUMENT_ANALYSIS,
                primary_input=document_text,
                patient_context=patient_context,
                additional_context={
                    'document_type': document_type,
                    'analysis_depth': 'comprehensive',
                    'extract_mappings': True
                }
            )
            
            # Generate and execute specialized prompt
            system_prompt, metadata = self.prompt_manager.generate_prompt(prompt_request)
            response = self._make_api_request(system_prompt)
            
            # Parse structured document analysis
            analysis = self._parse_document_analysis_response(response, document_type)
            
            logger.info(f"Completed document analysis for {document_type}")
            return analysis
            
        except Exception as e:
            logger.error(f"Error in document analysis: {str(e)}")
            return {
                'success': False,
                'error': str(e),
                'structured_extraction': {}
            }

    def suggest_icd11_mapping(self, tradmed_term: TradmedTerm, symptoms: str = "") -> List[Dict[str, Any]]:
        """Optimized mapping method with enhanced API handling"""
        
        try:
            # Build optimized prompt to avoid token limits
            symptoms_context = f", Symptoms: {symptoms[:150]}" if symptoms else ""
            desc_short = tradmed_term.description[:200] if tradmed_term.description else "No description"
            
            # Concise prompt optimized for token efficiency
            prompt = f"""Map TRADMED term to ICD-11:

Term: {tradmed_term.term_name}
System: {tradmed_term.system}
Type: {tradmed_term.term_type}
Description: {desc_short}{symptoms_context}

Provide structured response:
1. [ICD-11 Code] - [Name] - Confidence: [0.XX] - [Brief reasoning]
2. [ICD-11 Code] - [Name] - Confidence: [0.XX] - [Brief reasoning]
3. [ICD-11 Code] - [Name] - Confidence: [0.XX] - [Brief reasoning]

Focus on most relevant matches. Keep descriptions concise."""
            
            # Use optimized API request
            response = self._make_api_request(prompt, request_type='mapping')
            logger.info(f"🔍 Mapping response length: {len(response)} chars")
            
            # Enhanced parsing with multiple strategies
            suggestions = self._parse_mapping_response_enhanced(response, tradmed_term)
            
            if suggestions and len(suggestions) > 0:
                logger.info(f"✅ Generated {len(suggestions)} mapping suggestions")
                # Return up to 5 suggestions to provide broader candidate coverage
                return suggestions[:5]
            else:
                logger.warning("⚠️ No valid mappings found, using fallback")
                return self._get_fallback_mapping(tradmed_term, "No valid mappings in response")
                
        except Exception as e:
            logger.error(f"❌ Error in suggest_icd11_mapping: {str(e)}")
            return self._get_fallback_mapping(tradmed_term, str(e))

    def suggest_tradmed_terms(self, term_name: str, max_results: int = 5) -> List[Dict[str, Any]]:
        """Ask Gemini to suggest existing TRADMED terms or close equivalents for a free-text term name.

        Returns a list of candidate dictionaries: { 'term_name': str, 'system': str, 'confidence': float, 'notes': str }
        """
        try:
            prompt = f"""
You are an expert in Traditional Medicine taxonomies (Ayurveda, Siddha, Unani, TCM).
A user provided the following free-text term: "{term_name}".

Please return up to {max_results} candidate TRADMED term normalizations or close equivalents.
Format each line as:
1. [TERM NAME] | System: [AYURVEDA/TCM/UNANI/SIDDHA] | Confidence: [0.XX] | Notes: [short reason]

Only return the list; do not include extended commentary.
"""

            response = self._make_api_request(prompt, request_type='mapping')

            # Parse simple pipe-delimited lines
            candidates = []
            for line in response.split('\n'):
                line = line.strip()
                if not line:
                    continue
                m = re.match(r'\d+\.\s*(.+?)\s*\|\s*System:\s*([^|]+)\s*\|\s*Confidence:\s*([0-9]\.?[0-9]*)\s*\|\s*Notes:\s*(.+)', line)
                if m:
                    candidates.append({
                        'term_name': m.group(1).strip(),
                        'system': m.group(2).strip(),
                        'confidence': float(m.group(3)),
                        'notes': m.group(4).strip()
                    })
                else:
                    # Try looser parsing: TERM | System: X | Confidence: Y
                    m2 = re.match(r'(.+?)\s*\|\s*System:\s*([^|]+)\s*\|\s*Confidence:\s*([0-9]\.?[0-9]*)', line)
                    if m2:
                        candidates.append({
                            'term_name': m2.group(1).strip(),
                            'system': m2.group(2).strip(),
                            'confidence': float(m2.group(3)),
                            'notes': ''
                        })

            return candidates[:max_results]

        except Exception as e:
            logger.error(f"Error suggesting TRADMED terms for '{term_name}': {str(e)}")
            return []
    
    def analyze_symptoms(self, symptoms: str, user: User) -> Dict[str, Any]:
        """Analyze symptoms and suggest both traditional and modern approaches"""
        
        context = self._build_user_context(user)
        
        prompt = f"""
        Analyze the following symptoms from both Traditional Medicine and Modern Medicine perspectives:
        
        Symptoms: {symptoms}
        
        User Context: {context}

    Knowledge Framework:
    {self.knowledge_context}
        
    Reference Knowledge Base:
    {self.knowledge_context}

    Please provide:
        1. Traditional Medicine Analysis (Ayurveda/Siddha/Unani perspective)
        2. Modern Medicine Analysis (ICD-11 classification)
        3. Suggested ICD-11 codes with confidence levels
        4. Traditional treatment approaches
        5. Modern treatment approaches
        6. Integration recommendations
        7. When to seek professional medical help
        
        Format as structured analysis with clear sections.
        """
        
        try:
            # Use the precise mapping request type so the API uses a larger
            # token/candidate budget and returns a more comprehensive analysis.
            response = self._make_api_request(prompt, request_type='mapping_precise')
            return {
                'analysis': response,
                'metadata': {
                    'symptoms_analyzed': symptoms,
                    'user_role': user.role,
                    'timestamp': str(datetime.now())
                }
            }
        except Exception as e:
            return {
                'analysis': f"Error analyzing symptoms: {str(e)}",
                'metadata': {}
            }
    
    def _make_api_request(self, prompt: str, max_retries: int = 4, request_type: str = 'general') -> str:
        """Enhanced REST API request to Gemini with dynamic token management and truncation handling"""
        # Offline fallback: generate a deterministic stub that our parsers can consume
        if self.offline_mode:
            logger.info(f"🧪 Offline mode active. Returning stub response for type: {request_type}")
            if request_type == 'reverse_mapping':
                return (
                    "ICD_ANALYSIS:\n"
                    "- Code: [OFFLINE]\n"
                    "- Modern Description: Generic condition description\n\n"
                    "TRADITIONAL_SYSTEMS:\n"
                    "- AYURVEDIC: Jwara - Fever concept in Ayurveda\n"
                    "- TCM: Re Bing - Heat illness concept\n"
                    "- UNANI: Humma - Classical fever term\n\n"
                    "HERBAL_MEDICINES:\n"
                    "- Giloy (Tinospora cordifolia) | Dosage: 500mg twice daily | Purpose: Immune support and antipyretic\n"
                    "- Tulsi (Ocimum sanctum) | Dosage: 1-2 cups decoction daily | Purpose: Respiratory support\n\n"
                    "DIETARY_THERAPY:\n"
                    "Include: warm fluids, rice gruel, light soups\n"
                    "Avoid: cold drinks, heavy oily foods\n"
                    "Principles: Light, warm, easily digestible diet\n\n"
                    "CONFIDENCE_ASSESSMENT:\n"
                    "Mapping_Confidence: 0.72\n"
                    "Evidence_Level: low\n"
                )
            elif request_type == 'mapping':
                return (
                    "1. R50 - Fever of unknown origin - Confidence: 0.78 - Common symptomatic mapping\n"
                    "2. 1A40 - Viral infection, unspecified - Confidence: 0.65 - Possible etiological mapping\n"
                    "3. CA40 - Cough - Confidence: 0.60 - Related respiratory symptom\n"
                )
            else:
                return (
                    "GENERAL RESPONSE:\n"
                    "This is an offline fallback response. The AI service is not available.\n"
                )
        
        # Dynamic token configuration based on request type
        token_configs = {
            'reverse_mapping': {'input': 4000, 'output': 555555, 'temperature': 0.1},
            # Use a larger budget for precise mapping requests so the model can return
            # fuller, more direct mapping suggestions instead of truncating or choosing
            # indirect paths.
            'mapping_precise': {'input': 4000, 'output': 55555, 'temperature': 0.08},
            'mapping': {'input': 3500, 'output': 55555, 'temperature': 0.2},
            'chat': {'input': 4000, 'output': 55555, 'temperature': 0.3},
            'general': {'input': 3500, 'output': 55555, 'temperature': 0.2}
        }
        
        config = token_configs.get(request_type, token_configs['general'])
        
        for attempt in range(max_retries + 1):
            try:
                logger.info(f"🌐 Making Gemini API call (attempt {attempt + 1}/{max_retries + 1}) - Type: {request_type}")
                
                headers = {
                    'Content-Type': 'application/json',
                    'User-Agent': 'TRADMED-ICD11-Integration/1.0',
                    'X-Request-ID': f"tradmed-{int(time.time())}-{attempt}"
                }
                
                # Optimize prompt length based on config
                optimized_prompt = self._optimize_prompt_length(prompt, config['input'])
                
                # Enhanced token configuration
                # Choose multiple candidate generations for mapping-related requests so
                # we can parse and pick the most direct/accurate mapping from several
                # outputs returned by the model.
                # Request more candidate generations for mapping-related requests
                # so we can extract a wider set of possible ICD matches.
                candidate_count = 5 if request_type in ('mapping', 'mapping_precise', 'reverse_mapping') else 1

                data = {
                    "contents": [
                        {
                            "parts": [
                                {
                                    "text": optimized_prompt
                                }
                            ]
                        }
                    ],
                    "generationConfig": {
                        "temperature": config['temperature'],
                        "maxOutputTokens": config['output'],
                        "topP": 0.8,
                        "topK": 40,
                        "candidateCount": candidate_count,
                        "stopSequences": ["---END---", "STOP_GENERATION"]  # Add stop sequences
                    },
                    "safetySettings": [
                        {
                            "category": "HARM_CATEGORY_HATE_SPEECH",
                            "threshold": "BLOCK_MEDIUM_AND_ABOVE"
                        },
                        {
                            "category": "HARM_CATEGORY_DANGEROUS_CONTENT",
                            "threshold": "BLOCK_MEDIUM_AND_ABOVE"
                        },
                        {
                            "category": "HARM_CATEGORY_HARASSMENT",
                            "threshold": "BLOCK_MEDIUM_AND_ABOVE"
                        },
                        {
                            "category": "HARM_CATEGORY_SEXUALLY_EXPLICIT",
                            "threshold": "BLOCK_MEDIUM_AND_ABOVE"
                        }
                    ]
                }
        
                # Create request with enhanced configuration
                req = urllib.request.Request(
                    self.base_url,
                    data=json.dumps(data).encode('utf-8'),
                    headers=headers,
                    method='POST'
                )
                
                # Send request with timeout
                start_time = time.time()
                with urllib.request.urlopen(req, timeout=45) as response:
                    duration = time.time() - start_time
                    logger.info(f"⏱️ API call completed in {duration:.2f}s")
                    if response.status == 200:
                        result = json.loads(response.read().decode('utf-8'))
                        logger.info(f"🔍 API Response keys: {list(result.keys())}")
                        
                        if 'candidates' in result and result['candidates']:
                            candidate = result['candidates'][0]
                            
                            # Enhanced finish reason handling
                            finish_reason = candidate.get('finishReason', '')
                            usage_metadata = result.get('usageMetadata', {})
                            
                            logger.info(f"📊 Usage: {usage_metadata}")
                            
                            if finish_reason == 'MAX_TOKENS':
                                logger.warning("⚠️ Response truncated due to MAX_TOKENS limit")
                                
                                # Try to extract partial content if available
                                content = candidate.get('content', {})
                                if 'parts' in content and content['parts']:
                                    partial_text = self._extract_text_from_parts(content['parts'])
                                    if partial_text and len(partial_text) > 100:  # If we have substantial content
                                        logger.info(f"📝 Using partial response ({len(partial_text)} chars)")
                                        return partial_text
                                
                                # If this is not the last retry, try with reduced token limit
                                if attempt < max_retries:
                                    logger.info("🔄 Retrying with reduced token limit...")
                                    config['output'] = max(1024, config['output'] // 2)  # Reduce by half
                                    time.sleep(1 * (attempt + 1))  # Progressive backoff
                                    continue
                                else:
                                    raise Exception("Response consistently truncated - unable to get complete response")
                            
                            content = candidate.get('content', {})
                            
                            # Enhanced response text extraction
                            if 'parts' in content and content['parts']:
                                response_text = self._extract_text_from_parts(content['parts'])
                                if response_text:
                                    logger.info(f"✅ Extracted {len(response_text)} chars from {len(content['parts'])} parts")
                                    return response_text
                            
                            # Direct text in content
                            if 'text' in content:
                                logger.info("✅ Extracted text directly from content")
                                return content['text']
                            
                            # Handle other finish reasons
                            if finish_reason in ['SAFETY', 'RECITATION']:
                                raise Exception(f"Content blocked due to {finish_reason}")
                            elif finish_reason == 'OTHER':
                                raise Exception("Generation stopped for unknown reason")
                            
                            raise Exception(f"Unexpected content structure: {list(content.keys())}")
                        
                        elif 'error' in result:
                            error_msg = result['error'].get('message', str(result['error']))
                            raise Exception(f"API Error: {error_msg}")
                        
                        else:
                            raise Exception(f"Unexpected response format: {list(result.keys())}")
                    else:
                        error_text = response.read().decode('utf-8')
                        raise Exception(f"HTTP {response.status}: {error_text}")
                
            except urllib.error.HTTPError as e:
                error_body = e.read().decode('utf-8') if hasattr(e, 'read') else str(e)
                error_msg = f"HTTP error {e.code}: {error_body}"
                logger.error(f"Attempt {attempt + 1} failed: {error_msg}")
                
                if attempt == max_retries:
                    raise Exception(error_msg)
                    
            except urllib.error.URLError as e:
                error_msg = f"Network error: {str(e)}"
                logger.error(f"Attempt {attempt + 1} failed: {error_msg}")
                
                if attempt == max_retries:
                    raise Exception(error_msg)
                    
            except json.JSONDecodeError as e:
                error_msg = f"JSON decode error: {str(e)}"
                logger.error(f"Attempt {attempt + 1} failed: {error_msg}")
                
                if attempt == max_retries:
                    raise Exception(error_msg)
                    
            except Exception as e:
                error_msg = f"API error: {str(e)}"
                logger.error(f"Attempt {attempt + 1} failed: {error_msg}")
                
                if attempt == max_retries:
                    raise Exception(error_msg)
            
            # Exponential backoff before retry
            if attempt < max_retries:
                backoff_time = 2 ** attempt
                logger.info(f"⏳ Retrying in {backoff_time}s...")
                time.sleep(backoff_time)
        
        # Should never reach here, but just in case
        raise Exception("Max retries exceeded")
    
    def _optimize_prompt_length(self, prompt: str, max_length: int) -> str:
        """Optimize prompt length while preserving essential information"""
        
        if len(prompt) <= max_length:
            return prompt
        
        logger.warning(f"🔧 Optimizing prompt from {len(prompt)} to {max_length} chars")
        
        # Strategy: Keep the beginning and end, compress the middle
        keep_start = max_length // 3
        keep_end = max_length // 3
        middle_budget = max_length - keep_start - keep_end - 50  # Buffer for compression message
        
        start_part = prompt[:keep_start]
        end_part = prompt[-keep_end:]
        middle_part = prompt[keep_start:-keep_end]
        
        # Compress middle part - keep key medical terms
        medical_keywords = ['ICD-11', 'TRADMED', 'Ayurveda', 'TCM', 'Unani', 'patient', 'symptoms', 'treatment']
        important_sentences = []
        
        for sentence in middle_part.split('.'):
            if any(keyword.lower() in sentence.lower() for keyword in medical_keywords):
                important_sentences.append(sentence.strip())
        
        compressed_middle = '. '.join(important_sentences)[:middle_budget]
        
        optimized_prompt = f"{start_part}\n[COMPRESSED CONTENT: {compressed_middle}]\n{end_part}"
        
        logger.info(f"📝 Optimized prompt: {len(optimized_prompt)} chars")
        return optimized_prompt
    
    def _extract_text_from_parts(self, parts: list) -> str:
        """Extract text content from response parts"""
        
        text_parts = []
        
        for part in parts:
            if isinstance(part, dict) and 'text' in part:
                text_parts.append(part['text'])
            elif hasattr(part, 'text'):
                text_parts.append(part.text)
            elif isinstance(part, str):
                text_parts.append(part)
        
        return ' '.join(text_parts) if text_parts else ""
    
    def _extract_herbal_medicines_enhanced(self, herbal_text: str) -> List[Dict[str, Any]]:
        """Enhanced herbal medicine extraction with multiple patterns"""
        
        herbs = []
        
        try:
            # Multiple extraction patterns
            patterns = [
                r'-\s*\*\*([^:]+)\*\*:\s*([^-\n]+)',  # **Name**: Description
                r'-\s*([^:]+):\s*([^-\n]+)',           # Name: Description  
                r'•\s*([^:]+):\s*([^•\n]+)',           # • Name: Description
                r'\d+\.\s*([^:]+):\s*([^\d\n]+)'       # 1. Name: Description
            ]
            
            for pattern in patterns:
                matches = re.findall(pattern, herbal_text, re.IGNORECASE)
                for match in matches:
                    name, description = match
                    
                    # Parse dosage and purpose from description
                    herb_info = {
                        'name': name.strip().strip('*'),
                        'dosage': '',
                        'purpose': description.strip(),
                        'raw_description': description.strip()
                    }
                    
                    # Try to extract dosage
                    dosage_patterns = [
                        r'(\d+[-–]\d+\s*(?:mg|g|ml|drops|tablets?))',
                        r'(\d+\s*(?:mg|g|ml|drops|tablets?)[^,\n]*)'
                    ]
                    
                    for dosage_pattern in dosage_patterns:
                        dosage_match = re.search(dosage_pattern, description, re.IGNORECASE)
                        if dosage_match:
                            herb_info['dosage'] = dosage_match.group(1)
                            break
                    
                    herbs.append(herb_info)
                
                if herbs:  # If we found herbs with this pattern, stop trying other patterns
                    break
            
            # Remove duplicates based on name
            unique_herbs = []
            seen_names = set()
            
            for herb in herbs:
                herb_name_lower = herb['name'].lower()
                if herb_name_lower not in seen_names:
                    seen_names.add(herb_name_lower)
                    unique_herbs.append(herb)
            
            return unique_herbs[:5]  # Limit to 5 herbs
            
        except Exception as e:
            logger.error(f"❌ Error extracting herbal medicines: {str(e)}")
            return []
    
    def _extract_dietary_therapy_enhanced(self, dietary_text: str) -> Dict[str, Any]:
        """Enhanced dietary therapy extraction"""
        
        try:
            dietary = {'include': [], 'avoid': [], 'principles': []}
            
            # Extract include/avoid lists
            include_match = re.search(r'Include:\s*([^\n]+)', dietary_text, re.IGNORECASE)
            if include_match:
                foods = [food.strip() for food in include_match.group(1).split(',')]
                dietary['include'] = [food for food in foods if food]
            
            avoid_match = re.search(r'Avoid:\s*([^\n]+)', dietary_text, re.IGNORECASE)
            if avoid_match:
                foods = [food.strip() for food in avoid_match.group(1).split(',')]
                dietary['avoid'] = [food for food in foods if food]
            
            # Extract dietary principles
            principle_patterns = [
                r'Principle[s]*:\s*([^\n]+)',
                r'Guidelines?:\s*([^\n]+)',
                r'Approach:\s*([^\n]+)'
            ]
            
            for pattern in principle_patterns:
                principle_match = re.search(pattern, dietary_text, re.IGNORECASE)
                if principle_match:
                    dietary['principles'].append(principle_match.group(1).strip())
            
            return dietary if any(dietary.values()) else {}
            
        except Exception as e:
            logger.error(f"❌ Error extracting dietary therapy: {str(e)}")
            return {}
    
    def _extract_confidence_assessment_enhanced(self, conf_text: str) -> Dict[str, Any]:
        """Enhanced confidence assessment extraction"""
        
        try:
            assessment = {}
            
            # Extract confidence score
            conf_patterns = [
                r'Mapping_Confidence:\s*([0-9]\.\d+)',
                r'Confidence:\s*([0-9]\.\d+)',
                r'(\d+\.?\d*)\s*(?:%|percent|confidence)'
            ]
            
            for pattern in conf_patterns:
                conf_match = re.search(pattern, conf_text, re.IGNORECASE)
                if conf_match:
                    score = float(conf_match.group(1))
                    # Convert percentage to decimal if needed
                    if score > 1:
                        score = score / 100
                    assessment['mapping_confidence'] = score
                    break
            
            # Extract evidence level
            evidence_patterns = [
                r'Evidence_Level:\s*([^\n]+)',
                r'Evidence:\s*([^\n]+)',
                r'Quality:\s*([^\n]+)'
            ]
            
            for pattern in evidence_patterns:
                evidence_match = re.search(pattern, conf_text, re.IGNORECASE)
                if evidence_match:
                    assessment['evidence_level'] = evidence_match.group(1).strip().lower()
                    break
            
            # Extract safety information
            safety_match = re.search(r'Safety[:\s]*([^\n]+)', conf_text, re.IGNORECASE)
            if safety_match:
                assessment['safety_profile'] = safety_match.group(1).strip()
            
            return assessment
            
        except Exception as e:
            logger.error(f"❌ Error extracting confidence assessment: {str(e)}")
            return {}
    
    def _parse_mapping_response_enhanced(self, response: str, tradmed_term: TradmedTerm) -> List[Dict[str, Any]]:
        """Enhanced mapping response parser with multiple strategies"""
        
        mappings = []
        
        try:
            # Strategy 1: Try JSON parsing first
            try:
                # Look for JSON structure
                json_match = re.search(r'(\[.*\])', response, re.DOTALL)
                if json_match:
                    json_str = json_match.group(1).replace('```json', '').replace('```', '')
                    parsed_json = json.loads(json_str)
                    # If parsed JSON is a list of mappings, return top 5
                    if isinstance(parsed_json, list):
                        logger.info("✅ Successfully parsed JSON mapping response")
                        return parsed_json[:5]
                    # If it's a dict, try common keys that hold lists of suggestions
                    if isinstance(parsed_json, dict):
                        for key in ('mappings', 'suggestions', 'results', 'candidates'):
                            if key in parsed_json and isinstance(parsed_json[key], list):
                                logger.info(f"✅ Extracted mappings from JSON key: {key}")
                                return parsed_json[key][:5]
                        # If the dict itself looks like a single mapping entry, return it as a list
                        return [parsed_json]
            except (json.JSONDecodeError, AttributeError):
                pass
            
            # Strategy 2: Parse structured numbered list
            numbered_pattern = r'(\d+)\.\s*([A-Z]\d{2}\.?\d*)\s*-\s*([^-\n]+?)\s*-\s*Confidence:\s*([0-9]\.\d+)\s*-\s*([^\n]+)'
            numbered_matches = re.findall(numbered_pattern, response)
            
            if numbered_matches:
                for match in numbered_matches:
                    _, code, name, confidence, reasoning = match
                    mappings.append({
                        'icd_code': code.strip(),
                        'term_name': name.strip(),
                        'confidence': float(confidence),
                        'reasoning': reasoning.strip(),
                        'mapping_type': 'suggested'
                    })
                logger.info(f"✅ Parsed {len(mappings)} mappings from numbered list")
                return mappings[:5]
            
            # Strategy 3: Parse any ICD codes with context
            icd_pattern = r'([A-Z]\d{2}\.?\d*)[:\s-]*([^,\n-]+?)(?:[,\n-].*?Confidence[:\s]*([0-9]\.\d+))?'
            icd_matches = re.findall(icd_pattern, response)
            
            if icd_matches:
                for match in icd_matches:
                    code, name, confidence = match
                    conf_value = float(confidence) if confidence else 0.70
                    
                    mappings.append({
                        'icd_code': code.strip(),
                        'term_name': name.strip(),
                        'confidence': conf_value,
                        'reasoning': f'AI-suggested mapping for {tradmed_term.term_name}',
                        'mapping_type': 'inferred'
                    })
                
                logger.info(f"✅ Parsed {len(mappings)} mappings from ICD pattern matching")
                return mappings[:5]
            
            # Strategy 4: Fallback to original text parsing
            return self._parse_mapping_from_text(response, tradmed_term)
            
        except Exception as e:
            logger.error(f"❌ Error in enhanced mapping parsing: {str(e)}")
            return self._parse_mapping_from_text(response, tradmed_term)
    
    def _build_user_context(self, user: User) -> str:
        """Build user context string"""
        context_parts = [f"Role: {user.role}"]
        
        if user.specialization:
            context_parts.append(f"Specialization: {user.specialization}")
        
        if user.institution:
            context_parts.append(f"Institution: {user.institution}")
        
        return ", ".join(context_parts)
    
    def _parse_reverse_mapping_fast(self, response: str, icd_code: str) -> Dict[str, Any]:
        """Ultra-fast parsing for reverse mapping responses"""
        
        try:
            result = {
                'success': True,
                'icd_code': icd_code,
                'traditional_systems_found': 0,
                'traditional_equivalents': {},
                'herbal_medicines': [],
                'dietary_therapy': {},
                'confidence_assessment': {'mapping_confidence': 0.7},
                'response_time': 'fast'
            }
            
            # Quick line-by-line parsing
            lines = [line.strip() for line in response.split('\n') if line.strip()]
            
            for line in lines:
                # Ayurvedic
                if line.startswith('AYURVEDIC:'):
                    parts = line.replace('AYURVEDIC:', '').split('-', 1)
                    if len(parts) == 2:
                        result['traditional_equivalents']['ayurvedic'] = {
                            'term': parts[0].strip(),
                            'description': parts[1].strip()
                        }
                        result['traditional_systems_found'] += 1
                
                # TCM
                elif line.startswith('TCM:'):
                    parts = line.replace('TCM:', '').split('-', 1)
                    if len(parts) == 2:
                        result['traditional_equivalents']['tcm'] = {
                            'term': parts[0].strip(),
                            'description': parts[1].strip()
                        }
                        result['traditional_systems_found'] += 1
                
                # Unani
                elif line.startswith('UNANI:'):
                    parts = line.replace('UNANI:', '').split('-', 1)
                    if len(parts) == 2:
                        result['traditional_equivalents']['unani'] = {
                            'term': parts[0].strip(),
                            'description': parts[1].strip()
                        }
                        result['traditional_systems_found'] += 1
                
                # Herbs
                elif line.startswith('-') and '|' in line:
                    herb_parts = [p.strip() for p in line.lstrip('-').split('|')]
                    if len(herb_parts) >= 3:
                        result['herbal_medicines'].append({
                            'name': herb_parts[0],
                            'dosage': herb_parts[1],
                            'purpose': herb_parts[2]
                        })
                
                # Diet
                elif 'Include:' in line and 'Avoid:' in line:
                    include_match = re.search(r'Include:([^A]*)', line)
                    avoid_match = re.search(r'Avoid:([^,]*)', line)
                    
                    if include_match and avoid_match:
                        result['dietary_therapy'] = {
                            'include': [f.strip() for f in include_match.group(1).split(',') if f.strip()],
                            'avoid': [f.strip() for f in avoid_match.group(1).split(',') if f.strip()]
                        }
                
                # Confidence
                elif line.startswith('CONFIDENCE:'):
                    conf_match = re.search(r'(\d+\.\d+)', line)
                    if conf_match:
                        result['confidence_assessment']['mapping_confidence'] = float(conf_match.group(1))
            
            return result
            
        except Exception as e:
            logger.error(f"❌ Fast parsing failed: {str(e)}")
            return self._generate_offline_reverse_mapping(icd_code, "")
    
    def _generate_offline_response(self, prompt: str, request_type: str) -> str:
        """Generate offline responses when API times out"""
        
        if request_type == 'reverse_mapping':
            return """AYURVEDIC: Jwara - Fever concept with dosha imbalance
TCM: Re Bing - Heat illness from pathogens
UNANI: Humma - Febrile condition

TOP_HERBS:
- Giloy | 500mg twice daily | Antipyretic and immune
- Tulsi | 1-2 cups tea | Respiratory and fever
- Ginger | 1g powder | Warming and circulation

DIET: Include:warm fluids,light soups Avoid:cold drinks,heavy foods

CONFIDENCE: 0.75"""
        
        elif request_type in ['mapping', 'mapping_precise']:
            return "1. MG26 - Fever, unspecified - Confidence: 0.85 - Direct symptomatic mapping\n2. 1A40 - Viral fever - Confidence: 0.75 - Possible etiology"
        
        else:
            return "Offline response: Please check your API configuration for real-time AI responses."
    
    def create_comprehensive_mapping(self, tradmed_term: TradmedTerm, user: User) -> Dict[str, Any]:
        """Create comprehensive bidirectional mapping with treatment paths and knowledge base"""
        
        prompt = f"""
        Create a comprehensive mapping analysis for the following Traditional Medicine term:
        
        TRADMED Term Details:
        - Name: {tradmed_term.term_name}
        - Type: {tradmed_term.term_type}
        - System: {tradmed_term.system}
        - Description: {tradmed_term.description}
        - Symptoms: {tradmed_term.symptoms}
        - Treatments: {tradmed_term.treatments}
        - Precautions: {tradmed_term.precautions}
        
        User Context:
        - Role: {user.role}
        - Specialization: {user.specialization or 'General'}
        - Institution: {user.institution or 'Not specified'}
        
    Knowledge Base Reference:
    {self.knowledge_context}

    Please provide a comprehensive analysis with:
        
        1. PRIMARY ICD-11 MAPPINGS (top 5 matches):
           - ICD-11 code and name
           - Confidence score (0.0-1.0)
           - Mapping type (direct/indirect/symptomatic/treatment-based)
           - Detailed reasoning
        
        2. BIDIRECTIONAL TREATMENT PATHWAYS:
           - Traditional treatment approach
           - Modern medicine equivalent treatments
           - Integration possibilities
           - Contraindications and precautions
        
        3. FHIR-COMPATIBLE DATA STRUCTURE:
           - FHIR CodeSystem entries
           - ConceptMap structures
           - ValueSet definitions
        
        4. KNOWLEDGE BASE INTEGRATION:
           - Related conditions in both systems
           - Educational content for healthcare providers
           - Patient education materials
        
        5. CLINICAL DECISION SUPPORT:
           - When to use traditional approach
           - When to refer to modern medicine
           - Safety considerations
           - Monitoring recommendations
        
        Format your response as a structured JSON object with clear sections for each category.
        """
        
        try:
            response = self._make_api_request(prompt)
            
            # Try to parse as JSON first
            try:
                structured_response = json.loads(response)
                return {
                    'success': True,
                    'comprehensive_mapping': structured_response,
                    'raw_response': response
                }
            except json.JSONDecodeError:
                # If not JSON, structure the text response
                return {
                    'success': True,
                    'comprehensive_mapping': self._structure_text_response(response),
                    'raw_response': response
                }
        except Exception as e:
            return {
                'success': False,
                'error': str(e),
                'comprehensive_mapping': {}
            }
    
    def intelligent_chat_mapping(self, message: str, user: User, session_id: int = None) -> Dict[str, Any]:
        """FAST intelligent chat with timeout protection and instant auto-mapping"""
        
        # Quick intent detection for auto-mapping
        message_lower = message.lower()
        
        # AUTO-MAPPING DETECTION - respond immediately with common terms
        auto_map_terms = {
            'jwara': ['MG26', 'Fever, unspecified', 0.92],
            'fever': ['MG26', 'Fever, unspecified', 0.89],
            'prameha': ['5A10', 'Type 2 diabetes mellitus', 0.85],
            'diabetes': ['5A10', 'Type 2 diabetes mellitus', 0.88],
            'atisara': ['DA92', 'Diarrhoea', 0.87],
            'diarrhea': ['DA92', 'Diarrhoea', 0.85],
            'diarrhoea': ['DA92', 'Diarrhoea', 0.85],
            'kasa': ['CA40', 'Cough', 0.83],
            'cough': ['CA40', 'Cough', 0.86],
            'shwasa': ['CA23', 'Asthma', 0.84],
            'asthma': ['CA23', 'Asthma', 0.90],
            'kamala': ['DB90', 'Jaundice', 0.86],
            'jaundice': ['DB90', 'Jaundice', 0.88],
            'shotha': ['MG29', 'Oedema', 0.82],
            'edema': ['MG29', 'Oedema', 0.85],
            'vatsonit': ['FA20', 'Gout', 0.80],
            'gout': ['FA20', 'Gout', 0.92]
        }
        
        # Check for immediate auto-mapping terms
        for term, mapping in auto_map_terms.items():
            if term in message_lower:
                logger.info(f"🚀 INSTANT auto-mapping for: {term}")
                return self._generate_instant_auto_mapping(term, mapping, message, session_id)
        
        # Get chat history for context (last 5 messages)
        chat_context = self._get_chat_context(session_id, limit=5) if session_id else ""
        
        # Build user context
        user_context = self._build_user_context(user)
        
        # Detect what the user wants to do
        intent = self._detect_intent(message)
        
        prompt = f"""You are an advanced AI Medical Mapping Assistant for Traditional Medicine (TRADMED) to ICD-11 integration.

CHAT HISTORY:
{chat_context[:400] if chat_context else "No previous context"}

USER: {user.first_name} ({user.role})
CONTEXT: {user_context}

CURRENT MESSAGE: {message[:1000]}

DETECTED INTENT: {intent}

YOUR CAPABILITIES:
1. CREATE MAPPINGS: Generate bidirectional TRADMED to ICD-11 mappings with confidence scores
2. AUTO-MAP TERMS: Automatically suggest ICD-11 codes for traditional medicine terms
3. MEDICAL CONSULTATION: Answer questions about diseases, symptoms, treatments
4. MEDICINE RECOMMENDATIONS: Suggest both traditional and modern medicines with dosages
5. TREATMENT PATHWAYS: Provide integrated treatment approaches
6. CLINICAL GUIDANCE: Offer evidence-based medical advice

RESPONSE FORMAT (NO * OR # SYMBOLS):

For Creating Mappings:
CREATE MAPPING SUGGESTION:
TRADMED Term: [term name]
ICD-11 Mappings:
1. [ICD-11 Code] - [Full name] - Confidence: [0.XX]
   Type: [direct/symptomatic/related]
   Reasoning: [Brief explanation]
2. [ICD-11 Code] - [Full name] - Confidence: [0.XX]
   Type: [direct/symptomatic/related]
   Reasoning: [Brief explanation]

ACTIONABLE: Create mapping button will appear below

For Medical Queries:
MEDICAL CONSULTATION:

CONDITION: [Name]
ICD-11: [Code if applicable]

TRADITIONAL APPROACH:
- System: [Ayurveda/Siddha/Unani]
- Diagnosis: [Traditional classification]
- Herbs: [List with dosages]
- Therapies: [Recommended treatments]

MODERN APPROACH:
- Classification: [ICD-11 details]
- Medicines: [Generic names with dosages]
- Investigations: [If needed]

MEDICINES:
Traditional:
- [Name] ([Botanical/Sanskrit]) - [Dosage] - [Timing]
  Purpose: [What it treats]
  Precautions: [Safety notes]

Modern:
- [Generic name] ([Brand if relevant]) - [Dosage] - [Timing]
  Purpose: [What it treats]
  Precautions: [Contraindications]

PRECAUTIONS:
- [Important safety information]
- [Drug interactions if any]
- [When to seek immediate medical help]

FOLLOW-UP:
- [Duration of treatment]
- [Signs of improvement]
- [When to consult doctor]

For Auto-Mapping Requests:
AUTO-MAPPING SUGGESTIONS:
Based on "[term]" analysis:

Suggested ICD-11 Codes:
1. [Code] - [Name] (Confidence: [0.XX])
2. [Code] - [Name] (Confidence: [0.XX])
3. [Code] - [Name] (Confidence: [0.XX])

RATIONALE: [Why these codes match]
ACTIONABLE: Click to create mapping

CRITICAL RULES:
- NO asterisks or hashes anywhere
- Use UPPERCASE for headings with colons
- Use hyphens for lists
- Include confidence scores (0.00 to 1.00)
- Always mention precautions for medicines
- Suggest when professional consultation is needed
- Be precise with dosages (e.g., "500mg twice daily after meals")

Respond now based on user's message and intent:"""
        
        try:
            response = self._make_api_request(prompt)
            
            # Extract actionable items (mappings, medicines, follow-ups)
            actionables = self._extract_actionable_items(response, message)
            
            # Store chat message if session provided
            if session_id:
                self._store_chat_message(session_id, 'user', message)
                self._store_chat_message(session_id, 'assistant', response, actionables)
            
            return {
                'success': True,
                'response': response,
                'actionables': actionables,
                'intent': intent,
                'session_id': session_id
            }
        except Exception as e:
            print(f"❌ Error in intelligent_chat_mapping: {str(e)}")
            return {
                'success': False,
                'response': f"I apologize, but I encountered an error: {str(e)}. Please try again or contact support.",
                'actionables': {},
                'intent': 'unknown',
                'session_id': session_id
            }
    
    def _generate_instant_auto_mapping(self, term: str, mapping_data: list, original_message: str, session_id: int = None) -> Dict[str, Any]:
        """Generate instant auto-mapping response without API call"""
        
        icd_code, icd_name, confidence = mapping_data
        
        instant_response = f"""AUTO-MAPPING SUGGESTION:

TRADMED Term: {term.title()}
ICD-11 Mapping: {icd_code} - {icd_name}
Confidence: {confidence}

INSTANT ANALYSIS:
This is a well-established mapping between {term.title()} in traditional medicine and {icd_name} in ICD-11.

TRADITIONAL UNDERSTANDING:
- Ayurveda: {term.title()} represents a classical condition with specific diagnostic criteria
- Treatment approaches include herbal medicine and lifestyle modifications

MODERN CORRELATION:
- ICD-11: {icd_code} provides the modern classification
- Clinical presentation aligns with traditional descriptions

ACTION: Click "Create Mapping" to save this established relationship.

NOTE: This is an instant mapping based on known medical correlations."""

        actionables = {
            'suggested_mappings': [{
                'icd_code': icd_code,
                'term_name': icd_name,
                'confidence': confidence,
                'tradmed_term': term.title(),
                'can_create': True
            }],
            'has_mapping_suggestions': True,
            'instant_mapping': True
        }
        
        # Store chat message if session provided
        if session_id:
            self._store_chat_message(session_id, 'user', original_message)
            self._store_chat_message(session_id, 'assistant', instant_response, actionables)
        
        return {
            'success': True,
            'response': instant_response,
            'actionables': actionables,
            'intent': 'auto_mapping',
            'session_id': session_id,
            'instant_response': True
        }
    
    def generate_fhir_mapping(self, mapping_data: Dict[str, Any]) -> Dict[str, Any]:
        """Generate FHIR-compatible ConceptMap and related resources"""
        
        prompt = f"""
    Generate FHIR R4-compatible resources for the following mapping data:
        
        Mapping Data: {json.dumps(mapping_data, indent=2)}
        
    Knowledge Context:
    {self.knowledge_context}

        Please create:
        
        1. ConceptMap resource for TRADMED to ICD-11 mapping
        2. CodeSystem resource for the TRADMED terminology
        3. ValueSet resources for both source and target terminologies
        4. StructureDefinition for extended mapping properties
        
        Include all required FHIR elements:
        - Resource metadata (id, url, version, status, date, publisher)
        - Proper source and target system URIs
        - Concept mappings with equivalence relationships
        - Extensions for confidence scores and reasoning
        
        Format as valid FHIR JSON with proper structure and required fields.
        """
        
        try:
            response = self._make_api_request(prompt)
            
            try:
                fhir_resources = json.loads(response)
                return {
                    'success': True,
                    'fhir_resources': fhir_resources
                }
            except json.JSONDecodeError:
                return {
                    'success': False,
                    'error': 'Failed to parse FHIR JSON response',
                    'raw_response': response
                }
        except Exception as e:
            return {
                'success': False,
                'error': str(e)
            }
    
    def analyze_bidirectional_mapping(self, icd11_term: ICD11Term, user: User) -> Dict[str, Any]:
        """Analyze ICD-11 term and suggest TRADMED mappings (reverse mapping)"""
        
        prompt = f"""
        Perform reverse mapping analysis from ICD-11 to Traditional Medicine systems:
        
        ICD-11 Term Details:
        - Code: {icd11_term.icd_code}
        - Name: {icd11_term.term_name}
        - Category: {icd11_term.category}
        - Description: {icd11_term.description}
        - Symptoms: {icd11_term.symptoms}
        - Treatments: {icd11_term.treatments}
        
        User Context:
        - Role: {user.role}
        - Specialization: {user.specialization or 'General'}
        
    Knowledge Support:
    {self.knowledge_context}

    Provide comprehensive reverse mapping analysis:
        
        1. TRADMED EQUIVALENTS by system:
           - Ayurveda: Related conditions, terms, and treatments
           - Siddha: Corresponding concepts and therapies
           - Unani: Equivalent conditions and remedies
           - Yoga: Relevant practices and therapeutic approaches
        
        2. INTEGRATION OPPORTUNITIES:
           - How traditional approaches can complement modern treatment
           - Preventive measures from traditional systems
           - Holistic care integration possibilities
        
        3. CULTURAL CONSIDERATIONS:
           - Regional variations in traditional medicine
           - Cultural sensitivity in treatment approaches
           - Patient preference considerations
        
        4. EVIDENCE-BASED CONNECTIONS:
           - Research supporting traditional-modern integration
           - Safety profiles of traditional approaches
           - Contraindications and interactions
        
        Format as structured analysis with confidence scores for each suggestion.
        """
        
        try:
            response = self._make_api_request(prompt)
            return {
                'success': True,
                'reverse_mapping': response,
                'metadata': {
                    'icd_code': icd11_term.icd_code,
                    'analysis_type': 'reverse_mapping',
                    'timestamp': str(datetime.now())
                }
            }
        except Exception as e:
            return {
                'success': False,
                'error': str(e),
                'reverse_mapping': ''
            }
    
    def _get_chat_context(self, session_id: int, limit: int = 10) -> str:
        """Get recent chat history for context"""
        try:
            from app import db
            messages = ChatMessage.query.filter_by(session_id=session_id)\
                .order_by(ChatMessage.timestamp.desc())\
                .limit(limit).all()
            
            context_lines = []
            for msg in reversed(messages):
                context_lines.append(f"{msg.message_type.title()}: {msg.content[:200]}...")
            
            return "\n".join(context_lines)
        except Exception:
            return ""
    
    def _detect_intent(self, message: str) -> str:
        """Detect user intent from message"""
        message_lower = message.lower()
        
        # Mapping creation intent
        if any(word in message_lower for word in ['create mapping', 'map', 'mapping for', 'add mapping', 'new mapping']):
            return 'create_mapping'
        
        # Auto-mapping intent
        if any(word in message_lower for word in ['auto map', 'automap', 'automatically map', 'suggest icd']):
            return 'auto_mapping'
        
        # Medical query intent
        if any(word in message_lower for word in ['what is', 'tell me about', 'explain', 'symptoms of', 'treatment for']):
            return 'medical_query'
        
        # Medicine recommendation intent
        if any(word in message_lower for word in ['medicine for', 'medication for', 'drug for', 'prescription', 'recommend medicine']):
            return 'medicine_recommendation'
        
        # Treatment guidance intent
        if any(word in message_lower for word in ['how to treat', 'treatment', 'cure', 'therapy', 'remedy']):
            return 'treatment_guidance'
        
        # General conversation
        return 'general'
    
    def _extract_comprehensive_metadata(self, response_text: str, original_message: str) -> Dict[str, Any]:
        """Extract comprehensive metadata including mappings, medicines, and actionables"""
        import re
        metadata = {}
        
        # Extract ICD-11 codes with confidence
        icd_pattern = r'([A-Z]\d{2}\.?\d*)\s*-\s*([^-\n]+?)(?:\s*-\s*Confidence:\s*(\d+\.?\d*))?'
        icd_matches = re.findall(icd_pattern, response_text)
        
        if icd_matches:
            mappings = []
            for match in icd_matches:
                code, name, confidence = match
                mappings.append({
                    'icd_code': code.strip(),
                    'term_name': name.strip(),
                    'confidence': float(confidence) if confidence else 0.7
                })
            metadata['suggested_mappings'] = mappings[:3]  # Top 3
        
        # Extract medicine recommendations
        medicine_pattern = r'-\s*([A-Za-z\s]+(?:\([^\)]+\))?)\s*-\s*([^-\n]+?)\s*-\s*([^-\n]+)'
        medicine_matches = re.findall(medicine_pattern, response_text)
        
        if medicine_matches:
            medicines = []
            for match in medicine_matches:
                name, dosage, purpose = match
                if any(word in name.lower() for word in ['tablet', 'syrup', 'capsule', 'herb', 'powder', 'extract']):
                    medicines.append({
                        'name': name.strip(),
                        'dosage': dosage.strip(),
                        'purpose': purpose.strip()
                    })
            if medicines:
                metadata['suggested_medicines'] = medicines
        
        # Extract precautions
        if 'PRECAUTION' in response_text.upper():
            precaution_section = re.search(r'PRECAUTION[S]?:(.*?)(?=\n[A-Z]+:|$)', response_text, re.IGNORECASE | re.DOTALL)
            if precaution_section:
                metadata['precautions'] = precaution_section.group(1).strip()
        
        # Detect if response contains actionable items
        metadata['has_mappings'] = bool(icd_matches)
        metadata['has_medicines'] = bool(medicine_matches)
        metadata['requires_professional'] = any(word in response_text.lower() for word in ['consult doctor', 'seek medical', 'emergency', 'immediate'])
        
        return metadata
    
    def _extract_actionable_items(self, response_text: str, original_message: str = "") -> Dict[str, Any]:
        """Extract actionable items including mappings that can be created"""
        import re
        actionables = {}
        
        # Extract ICD-11 codes with full details for mapping creation
        icd_pattern = r'([A-Z]\d{2}\.?\d*)\s*-\s*([^-\n]+?)(?:\s*-\s*Confidence:\s*(\d+\.?\d*))?'
        icd_matches = re.findall(icd_pattern, response_text)
        
        if icd_matches:
            mappings = []
            for match in icd_matches:
                code, name, confidence = match
                mappings.append({
                    'icd_code': code.strip(),
                    'term_name': name.strip(),
                    'confidence': float(confidence) if confidence else 0.7,
                    'can_create': True  # Mark as creatable
                })
            actionables['suggested_mappings'] = mappings[:3]
            actionables['has_mapping_suggestions'] = True
        
        # Extract TRADMED term if mentioned
        tradmed_pattern = r'TRADMED[:\s]+([A-Z][a-z]+)|Term[:\s]+([A-Z][a-z]+)'
        tradmed_match = re.search(tradmed_pattern, response_text)
        if tradmed_match:
            term = tradmed_match.group(1) or tradmed_match.group(2)
            actionables['tradmed_term'] = term.strip()
        
        # Extract from original message if pattern suggests mapping
        if original_message:
            message_lower = original_message.lower()
            if any(word in message_lower for word in ['map', 'mapping', 'icd', 'code for']):
                # Try to extract term name from message
                for word in ['map', 'mapping for', 'icd for', 'code for']:
                    if word in message_lower:
                        parts = original_message.split(word, 1)
                        if len(parts) > 1:
                            potential_term = parts[1].strip().split()[0]
                            if potential_term:
                                actionables['tradmed_term'] = potential_term.title()
        
        # Extract confidence scores
        confidence_matches = re.findall(r'confidence[:\s]+(\d+\.?\d*)', response_text.lower())
        if confidence_matches:
            actionables['confidence_scores'] = [float(c) for c in confidence_matches]
        
        # Extract treatment recommendations
        if 'treatment' in response_text.lower() or 'medicine' in response_text.lower():
            actionables['has_treatment_recommendations'] = True
        
        # Extract safety alerts
        if any(word in response_text.lower() for word in ['caution', 'warning', 'contraindication', 'avoid', 'consult doctor']):
            actionables['has_safety_alerts'] = True
            actionables['requires_professional_consultation'] = True
        
        return actionables
    
    def _store_chat_message(self, session_id: int, message_type: str, content: str, metadata: Dict = None):
        """Store chat message in database"""
        try:
            from app import db
            message = ChatMessage(
                session_id=session_id,
                message_type=message_type,
                content=content,
                message_metadata=metadata
            )
            db.session.add(message)
            db.session.commit()
        except Exception as e:
            # Handle database errors silently for chat storage
            pass
    
    def _structure_text_response(self, response_text: str) -> Dict[str, Any]:
        """Structure unformatted text response into organized sections"""
        
        structured = {
            'primary_mappings': [],
            'treatment_pathways': '',
            'fhir_data': '',
            'knowledge_base': '',
            'clinical_decision_support': ''
        }
        
        # Use regex to extract structured information
        import re
        
        # Extract ICD codes and confidence scores
        icd_pattern = r'([A-Z]\d{2}\.?\d*)[:\s]+([^,\n]+)(?:[,\s]*confidence[:\s]*(\d+\.?\d*))?'
        icd_matches = re.findall(icd_pattern, response_text)
        
        for match in icd_matches:
            code, name, confidence = match
            structured['primary_mappings'].append({
                'icd_code': code,
                'name': name.strip(),
                'confidence': float(confidence) if confidence else 0.5,
                'mapping_type': 'suggested'
            })
        
        # Extract sections by keywords
        sections = {
            'treatment_pathways': r'treatment.*?pathway[s]?[:\s]*(.*?)(?=\n\n|\nFHIR|\nKnowledge|$)',
            'fhir_data': r'fhir.*?[:\s]*(.*?)(?=\n\n|\nKnowledge|\nClinical|$)',
            'knowledge_base': r'knowledge.*?base[:\s]*(.*?)(?=\n\n|\nClinical|$)',
            'clinical_decision_support': r'clinical.*?decision[:\s]*(.*?)(?=\n\n|$)'
        }
        
        for key, pattern in sections.items():
            match = re.search(pattern, response_text, re.IGNORECASE | re.DOTALL)
            if match:
                structured[key] = match.group(1).strip()
        
        return structured
    
    def _extract_metadata_from_response(self, response_text: str) -> Dict[str, Any]:
        """Extract metadata from AI response"""
        metadata = {}
        
        # Look for ICD-11 codes in the response
        import re
        icd_codes = re.findall(r'[A-Z]\d{2}\.?\d*', response_text)
        if icd_codes:
            metadata['suggested_icd_codes'] = list(set(icd_codes))
        
        # Look for confidence indicators
        confidence_match = re.search(r'confidence[:\s]+(\d+\.?\d*)', response_text.lower())
        if confidence_match:
            metadata['confidence'] = float(confidence_match.group(1))
        
        # Look for treatment mentions
        if 'treatment' in response_text.lower():
            metadata['contains_treatments'] = True
        
        # Look for safety alerts
        safety_keywords = ['caution', 'warning', 'contraindication', 'side effect', 'adverse']
        if any(keyword in response_text.lower() for keyword in safety_keywords):
            metadata['has_safety_alerts'] = True
        
        return metadata
    
    def _parse_mapping_from_text(self, text: str, tradmed_term: TradmedTerm) -> List[Dict[str, Any]]:
        """Parse ICD-11 mappings from text response"""
        import re
        
        mappings = []
        
        # Try to extract ICD codes with descriptions
        # Pattern: ICD code followed by colon and description, optionally with confidence
        pattern = r'([A-Z]\d{2}\.?\d*)[:\s-]+([^,\n]+?)(?:confidence[:\s]*(\d+\.?\d*)|conf[:\s]*(\d+\.?\d*))?(?:\n|$|,)'
        matches = re.findall(pattern, text, re.IGNORECASE)
        
        for match in matches:
            code = match[0]
            name = match[1].strip()
            confidence_str = match[2] or match[3]
            confidence = float(confidence_str) / 100 if confidence_str else 0.65
            
            mappings.append({
                'icd_code': code,
                'term_name': name,
                'confidence': confidence,
                'reasoning': f'AI-suggested mapping for {tradmed_term.term_name}',
                'mapping_type': 'suggested'
            })
        
        # If no mappings found, provide a generic one
        if not mappings:
            mappings.append({
                'icd_code': 'R69',
                'term_name': 'Illness, unspecified',
                'confidence': 0.50,
                'reasoning': f'Generic mapping for {tradmed_term.term_name} - requires manual review',
                'mapping_type': 'suggested'
            })
        
        return mappings[:5]  # Return top 5
    
    def _get_fallback_mapping(self, tradmed_term: TradmedTerm, error_msg: str) -> List[Dict[str, Any]]:
        """Provide intelligent fallback mappings based on term analysis"""
        
        # Enhanced fallback mappings based on common TRADMED terms
        intelligent_fallbacks = {
            'jwara': [
                {'icd_code': 'MG26', 'term_name': 'Fever, unspecified', 'confidence': 0.85, 'mapping_type': 'direct'},
                {'icd_code': '1A40', 'term_name': 'Viral fever', 'confidence': 0.75, 'mapping_type': 'symptomatic'},
                {'icd_code': 'MD11.0', 'term_name': 'Fever of other and unknown origin', 'confidence': 0.70, 'mapping_type': 'symptomatic'}
            ],
            'prameha': [
                {'icd_code': '5A10', 'term_name': 'Type 2 diabetes mellitus', 'confidence': 0.80, 'mapping_type': 'direct'},
                {'icd_code': '5A11', 'term_name': 'Type 1 diabetes mellitus', 'confidence': 0.65, 'mapping_type': 'indirect'}
            ],
            'atisara': [
                {'icd_code': 'DA92', 'term_name': 'Diarrhoea', 'confidence': 0.85, 'mapping_type': 'direct'},
                {'icd_code': '1A40', 'term_name': 'Infectious gastroenteritis', 'confidence': 0.70, 'mapping_type': 'etiological'}
            ],
            'kasa': [
                {'icd_code': 'CA40', 'term_name': 'Cough', 'confidence': 0.85, 'mapping_type': 'direct'},
                {'icd_code': 'CA20', 'term_name': 'Acute bronchitis', 'confidence': 0.70, 'mapping_type': 'symptomatic'}
            ],
            'shwasa': [
                {'icd_code': 'CA23', 'term_name': 'Asthma', 'confidence': 0.80, 'mapping_type': 'direct'},
                {'icd_code': 'MD12', 'term_name': 'Dyspnoea', 'confidence': 0.75, 'mapping_type': 'symptomatic'}
            ]
        }
        
        term_lower = tradmed_term.term_name.lower()
        
        # Check for known terms first
        for known_term, mappings in intelligent_fallbacks.items():
            if known_term in term_lower:
                print(f"✅ Using intelligent fallback for '{known_term}'")
                for mapping in mappings:
                    mapping['reasoning'] = f'Intelligent fallback for {tradmed_term.term_name}. API temporarily unavailable.'
                return mappings
        
        # Smart fallback based on symptoms or term type
        if 'fever' in term_lower or 'jvar' in term_lower:
            base_mappings = intelligent_fallbacks['jwara']
        elif 'diabet' in term_lower or 'prameha' in term_lower or 'madhumeha' in term_lower:
            base_mappings = intelligent_fallbacks['prameha']
        elif 'diarr' in term_lower or 'atisara' in term_lower:
            base_mappings = intelligent_fallbacks['atisara']
        elif 'cough' in term_lower or 'kasa' in term_lower:
            base_mappings = intelligent_fallbacks['kasa']
        elif 'asthma' in term_lower or 'breath' in term_lower or 'shwasa' in term_lower:
            base_mappings = intelligent_fallbacks['shwasa']
        else:
            # Generic fallback only as last resort
            print(f"⚠️ Using generic fallback for '{tradmed_term.term_name}'")
            base_mappings = [{
                'icd_code': 'R69', 
                'term_name': 'Illness, unspecified', 
                'confidence': 0.50, 
                'mapping_type': 'fallback'
            }]
        
        # Add reasoning to all fallback mappings
        for mapping in base_mappings:
            if mapping.get('reasoning') is None:
                mapping['reasoning'] = f'Fallback mapping for {tradmed_term.term_name}. API error: {error_msg[:100]}'
        
        return base_mappings
    
    def _parse_mapping_response(self, response: str, tradmed_term: TradmedTerm) -> List[Dict[str, Any]]:
        """Parse structured mapping response from precise AI prompts"""
        
        try:
            mappings = []
            
            # Look for PRIMARY_MAPPING section
            primary_match = re.search(r'PRIMARY_MAPPING:\s*\n(.*?)(?=ALTERNATIVE_MAPPINGS:|MAPPING_METADATA:|$)', response, re.DOTALL)
            if primary_match:
                primary_section = primary_match.group(1)
                primary_mapping = self._extract_single_mapping(primary_section, 'primary')
                if primary_mapping:
                    mappings.append(primary_mapping)
            
            # Look for ALTERNATIVE_MAPPINGS section
            alt_match = re.search(r'ALTERNATIVE_MAPPINGS:\s*\n(.*?)(?=MAPPING_METADATA:|$)', response, re.DOTALL)
            if alt_match:
                alt_section = alt_match.group(1)
                alt_mappings = self._extract_alternative_mappings(alt_section)
                mappings.extend(alt_mappings)
            
            # If no structured response found, fallback to text parsing
            if not mappings:
                mappings = self._parse_mapping_from_text(response, tradmed_term)
            
            # Return up to 5 mappings to increase coverage for auto-mapping
            return mappings[:5]
            
        except Exception as e:
            logger.error(f"Error parsing mapping response: {str(e)}")
            return self._parse_mapping_from_text(response, tradmed_term)
    
    def _extract_single_mapping(self, section_text: str, mapping_type: str = 'primary') -> Optional[Dict[str, Any]]:
        """Extract single mapping from response section"""
        
        try:
            mapping = {'mapping_type': mapping_type}
            
            # Extract ICD-11 Code
            code_match = re.search(r'ICD-11 Code:\s*([A-Z]\d{2}\.?\d*)', section_text)
            if code_match:
                mapping['icd_code'] = code_match.group(1)
            
            # Extract ICD-11 Name
            name_match = re.search(r'ICD-11 Name:\s*([^\n]+)', section_text)
            if name_match:
                mapping['term_name'] = name_match.group(1).strip()
            
            # Extract Confidence
            conf_match = re.search(r'Confidence:\s*([0-9]\.\d+)', section_text)
            if conf_match:
                mapping['confidence'] = float(conf_match.group(1))
            
            # Extract Reasoning
            reasoning_match = re.search(r'Reasoning:\s*([^\n]+)', section_text)
            if reasoning_match:
                mapping['reasoning'] = reasoning_match.group(1).strip()
            
            # Only return if we have essential fields
            if 'icd_code' in mapping and 'term_name' in mapping:
                return mapping
            
            return None
            
        except Exception as e:
            logger.error(f"Error extracting single mapping: {str(e)}")
            return None
    
    def _extract_alternative_mappings(self, section_text: str) -> List[Dict[str, Any]]:
        """Extract alternative mappings from response section"""
        
        mappings = []
        
        try:
            # Look for lines with ICD codes
            lines = section_text.split('\n')
            for line in lines:
                if re.search(r'[A-Z]\d{2}\.?\d*', line):
                    mapping = self._parse_alternative_line(line)
                    if mapping:
                        mappings.append(mapping)
            
            return mappings
            
        except Exception as e:
            logger.error(f"Error extracting alternative mappings: {str(e)}")
            return []
    
    def _parse_alternative_line(self, line: str) -> Optional[Dict[str, Any]]:
        """Parse single alternative mapping line"""
        
        try:
            # Pattern: ICD-11 Code: CODE | Confidence: X.XX | Reason: description
            pattern = r'ICD-11 Code:\s*([A-Z]\d{2}\.?\d*)\s*\|\s*Confidence:\s*([0-9]\.\d+)\s*\|\s*Reason:\s*(.+)'
            match = re.search(pattern, line)
            
            if match:
                return {
                    'icd_code': match.group(1),
                    'term_name': f"Alternative mapping for {match.group(1)}",
                    'confidence': float(match.group(2)),
                    'reasoning': match.group(3).strip(),
                    'mapping_type': 'alternative'
                }
            
            return None
            
        except Exception as e:
            logger.error(f"Error parsing alternative line: {str(e)}")
            return None
    
    def _parse_reverse_mapping_response(self, response: str, icd_code: str) -> Dict[str, Any]:
        """Enhanced parsing of reverse mapping response with better structure handling"""
        
        try:
            result = {
                'success': True,
                'icd_code': icd_code,
                'traditional_systems_found': 0,
                'traditional_equivalents': {},
                'herbal_medicines': [],
                'dietary_therapy': {},
                'confidence_assessment': {}
            }
            
            # Extract traditional systems with improved patterns
            traditional_patterns = {
                'ayurvedic': [r'AYURVEDIC:\s*([^\n-]+?)(?:\s*-\s*([^\n]+))?', r'Ayurveda[:\s]*([^\n-]+?)(?:\s*-\s*([^\n]+))?'],
                'tcm': [r'TCM:\s*([^\n-]+?)(?:\s*-\s*([^\n]+))?', r'Traditional Chinese Medicine[:\s]*([^\n-]+?)(?:\s*-\s*([^\n]+))?'],
                'unani': [r'UNANI:\s*([^\n-]+?)(?:\s*-\s*([^\n]+))?', r'Unani[:\s]*([^\n-]+?)(?:\s*-\s*([^\n]+))?']
            }
            
            for system, patterns in traditional_patterns.items():
                for pattern in patterns:
                    match = re.search(pattern, response, re.IGNORECASE)
                    if match:
                        result['traditional_equivalents'][system] = {
                            'term': match.group(1).strip('*').strip(),
                            'description': match.group(2).strip() if match.group(2) else ""
                        }
                        result['traditional_systems_found'] += 1
                        logger.info(f"✅ Found {system.upper()} equivalent: {match.group(1)[:50]}")
                        break
            
            # Enhanced herbal medicine extraction
            herbal_patterns = [
                r'HERBAL_MEDICINES:\s*\n(.*?)(?=DIETARY_THERAPY:|CONFIDENCE_ASSESSMENT:|$)',
                r'Herbal\s+Medicines:\s*\n(.*?)(?=Dietary|Confidence|$)',
                r'(?:Herbs?|Medicines?):\s*\n(.*?)(?=\n[A-Z_]+:|$)'
            ]
            
            for pattern in herbal_patterns:
                herbal_section = re.search(pattern, response, re.DOTALL | re.IGNORECASE)
                if herbal_section:
                    herbal_text = herbal_section.group(1)
                    herbs = self._extract_herbal_medicines_enhanced(herbal_text)
                    if herbs:
                        result['herbal_medicines'] = herbs
                        logger.info(f"✅ Found {len(herbs)} herbal medicines")
                        break
            
            # Enhanced dietary therapy extraction
            dietary_patterns = [
                r'DIETARY_THERAPY:\s*\n(.*?)(?=CONFIDENCE_ASSESSMENT:|$)',
                r'Include:\s*([^\n]+).*?Avoid:\s*([^\n]+)',
                r'Diet[ary]*[:\s]*([^\n]+)'
            ]
            
            for pattern in dietary_patterns:
                dietary_section = re.search(pattern, response, re.DOTALL | re.IGNORECASE)
                if dietary_section:
                    if len(dietary_section.groups()) >= 2:
                        # Include/Avoid pattern
                        result['dietary_therapy'] = {
                            'include': [food.strip() for food in dietary_section.group(1).split(',')],
                            'avoid': [food.strip() for food in dietary_section.group(2).split(',')]
                        }
                    else:
                        # General dietary text
                        result['dietary_therapy'] = self._extract_dietary_therapy_enhanced(dietary_section.group(1))
                    
                    if result['dietary_therapy']:
                        logger.info("✅ Found dietary recommendations")
                        break
            
            # Enhanced confidence assessment
            conf_patterns = [
                r'CONFIDENCE_ASSESSMENT:\s*\n(.*?)$',
                r'Mapping_Confidence:\s*([0-9]\.\d+)',
                r'Evidence_Level:\s*([^\n]+)'
            ]
            
            confidence_data = {}
            for pattern in conf_patterns:
                conf_match = re.search(pattern, response, re.DOTALL | re.IGNORECASE)
                if conf_match:
                    if 'Mapping_Confidence' in pattern:
                        confidence_data['mapping_confidence'] = float(conf_match.group(1))
                    elif 'Evidence_Level' in pattern:
                        confidence_data['evidence_level'] = conf_match.group(1).strip()
                    else:
                        confidence_data = self._extract_confidence_assessment_enhanced(conf_match.group(1))
            
            result['confidence_assessment'] = confidence_data
            
            # Log summary
            logger.info(f"📊 Reverse mapping summary - Systems: {result['traditional_systems_found']}, Herbs: {len(result['herbal_medicines'])}")
            
            return result
            
        except Exception as e:
            logger.error(f"❌ Error parsing reverse mapping response: {str(e)}")
            return {
                'success': False,
                'error': str(e),
                'traditional_systems_found': 0,
                'traditional_equivalents': {},
                'herbal_medicines': []
            }
    
    def _extract_herbal_medicines(self, herbal_text: str) -> List[Dict[str, Any]]:
        """Extract herbal medicine recommendations"""
        
        herbs = []
        
        try:
            lines = herbal_text.split('\n')
            for line in lines:
                if '|' in line and any(keyword in line.lower() for keyword in ['dosage', 'purpose']):
                    parts = [p.strip() for p in line.split('|')]
                    if len(parts) >= 3:
                        herb = {
                            'name': parts[0].replace('-', '').strip(),
                            'dosage': parts[1].replace('Dosage:', '').strip(),
                            'purpose': parts[2].replace('Purpose:', '').strip()
                        }
                        herbs.append(herb)
            
            return herbs
            
        except Exception as e:
            logger.error(f"Error extracting herbal medicines: {str(e)}")
            return []
    
    def _extract_dietary_therapy(self, dietary_text: str) -> Dict[str, Any]:
        """Extract dietary therapy recommendations"""
        
        try:
            dietary = {}
            
            # Extract foods to include
            include_match = re.search(r'Foods to include:\s*([^\n]+)', dietary_text)
            if include_match:
                dietary['include'] = [food.strip() for food in include_match.group(1).split(',')]
            
            # Extract foods to avoid  
            avoid_match = re.search(r'Foods to avoid:\s*([^\n]+)', dietary_text)
            if avoid_match:
                dietary['avoid'] = [food.strip() for food in avoid_match.group(1).split(',')]
            
            # Extract dietary principles
            principles_match = re.search(r'Dietary principles:\s*([^\n]+)', dietary_text)
            if principles_match:
                dietary['principles'] = principles_match.group(1).strip()
            
            return dietary
            
        except Exception as e:
            logger.error(f"Error extracting dietary therapy: {str(e)}")
            return {}
    
    def _extract_confidence_assessment(self, conf_text: str) -> Dict[str, Any]:
        """Extract confidence assessment information"""
        
        try:
            assessment = {}
            
            # Extract mapping confidence
            conf_match = re.search(r'Mapping Confidence:\s*([0-9]\.\d+)', conf_text)
            if conf_match:
                assessment['mapping_confidence'] = float(conf_match.group(1))
            
            # Extract treatment evidence
            evidence_match = re.search(r'Treatment Evidence:\s*([^\n]+)', conf_text)
            if evidence_match:
                assessment['treatment_evidence'] = evidence_match.group(1).strip()
            
            # Extract safety profile
            safety_match = re.search(r'Safety Profile:\s*([^\n]+)', conf_text)
            if safety_match:
                assessment['safety_profile'] = safety_match.group(1).strip()
            
            return assessment
            
        except Exception as e:
            logger.error(f"Error extracting confidence assessment: {str(e)}")
            return {}
    
    def _parse_document_analysis_response(self, response: str, document_type: str) -> Dict[str, Any]:
        """Parse medical document analysis response"""
        
        try:
            analysis = {
                'success': True,
                'document_type': document_type,
                'structured_extraction': {},
                'icd_mapping_suggestions': [],
                'quality_assessment': {}
            }
            
            # Extract patient information
            patient_section = re.search(r'Patient_Information:\s*\n(.*?)(?=Clinical_Assessment:|$)', response, re.DOTALL)
            if patient_section:
                analysis['structured_extraction']['patient_info'] = self._extract_patient_info(patient_section.group(1))
            
            # Extract clinical assessment
            clinical_section = re.search(r'Clinical_Assessment:\s*\n(.*?)(?=Diagnostic_Information:|$)', response, re.DOTALL)
            if clinical_section:
                analysis['structured_extraction']['clinical_assessment'] = self._extract_clinical_assessment(clinical_section.group(1))
            
            # Extract ICD mapping suggestions
            icd_section = re.search(r'ICD_MAPPING_SUGGESTIONS:\s*\n(.*?)(?=QUALITY_ASSESSMENT:|$)', response, re.DOTALL)
            if icd_section:
                analysis['icd_mapping_suggestions'] = self._extract_icd_suggestions(icd_section.group(1))
            
            return analysis
            
        except Exception as e:
            logger.error(f"Error parsing document analysis: {str(e)}")
            return {
                'success': False,
                'error': str(e),
                'structured_extraction': {}
            }
    
    def _extract_patient_info(self, section_text: str) -> Dict[str, Any]:
        """Extract patient information from document analysis"""
        
        patient_info = {}
        
        try:
            # Extract demographics
            demo_match = re.search(r'Demographics:\s*([^\n]+)', section_text)
            if demo_match:
                patient_info['demographics'] = demo_match.group(1).strip()
            
            # Extract contact information
            contact_match = re.search(r'Contact:\s*([^\n]+)', section_text)
            if contact_match:
                patient_info['contact'] = contact_match.group(1).strip()
            
            return patient_info
            
        except Exception as e:
            logger.error(f"Error extracting patient info: {str(e)}")
            return {}
    
    def _extract_clinical_assessment(self, section_text: str) -> Dict[str, Any]:
        """Extract clinical assessment from document analysis"""
        
        assessment = {}
        
        try:
            # Extract chief complaint
            complaint_match = re.search(r'Chief_Complaint:\s*([^\n]+)', section_text)
            if complaint_match:
                assessment['chief_complaint'] = complaint_match.group(1).strip()
            
            # Extract symptoms
            symptoms_match = re.search(r'Symptoms:\s*([^\n]+)', section_text)
            if symptoms_match:
                assessment['symptoms'] = symptoms_match.group(1).strip()
            
            return assessment
            
        except Exception as e:
            logger.error(f"Error extracting clinical assessment: {str(e)}")
            return {}
    
    def _extract_icd_suggestions(self, section_text: str) -> List[Dict[str, Any]]:
        """Extract ICD mapping suggestions from document analysis"""
        
        suggestions = []
        
        try:
            lines = section_text.split('\n')
            for line in lines:
                if re.search(r'[A-Z]\d{2}\.?\d*', line):
                    suggestion = self._parse_icd_suggestion_line(line)
                    if suggestion:
                        suggestions.append(suggestion)
            
            return suggestions
            
        except Exception as e:
            logger.error(f"Error extracting ICD suggestions: {str(e)}")
            return []
    
    def _parse_icd_suggestion_line(self, line: str) -> Optional[Dict[str, Any]]:
        """Parse single ICD suggestion line"""
        
        try:
            # Look for ICD code pattern
            code_match = re.search(r'([A-Z]\d{2}\.?\d*)', line)
            if code_match:
                return {
                    'icd_code': code_match.group(1),
                    'suggestion_text': line.strip(),
                    'confidence': 0.75  # Default confidence for document suggestions
                }
            
            return None
            
        except Exception as e:
            logger.error(f"Error parsing ICD suggestion line: {str(e)}")
            return None
    
    def generate_herbal_recommendations(self, condition: str, patient_context: Optional[PatientContext] = None) -> Dict[str, Any]:
        """Generate herbal medicine recommendations for a specific condition"""
        
        try:
            # Create AI prompt request for herbal recommendations
            prompt_data = {
                'condition': condition,
                'patient_context_summary': self._create_patient_summary(patient_context) if patient_context else None
            }
            
            prompt_request = AIPromptRequest(
                interaction_type=AIInteractionType.RECOMMENDATION,
                primary_input=f"Generate herbal medicine recommendations for: {condition}",
                patient_context=patient_context,
                additional_context=prompt_data
            )
            
            enhanced_prompt, metadata = self.ai_prompt_manager.generate_prompt(prompt_request)
            
            # Send request to Gemini Pro
            response = self._send_gemini_request(enhanced_prompt)
            
            if response and response.get('candidates'):
                response_text = response['candidates'][0]['content']['parts'][0]['text']
                
                # Parse herbal recommendations
                herbal_data = {
                    'condition': condition,
                    'herbal_medicines': [],
                    'preparation_methods': [],
                    'dosage_guidelines': {},
                    'contraindications': [],
                    'evidence_level': 'traditional'
                }
                
                # Extract herbal medicines
                lines = response_text.split('\n')
                for line in lines:
                    if 'herb:' in line.lower() or '•' in line:
                        herb_info = self._parse_herbal_line(line)
                        if herb_info:
                            herbal_data['herbal_medicines'].append(herb_info)
                
                return herbal_data
                
            return {'condition': condition, 'herbal_medicines': [], 'error': 'No recommendations generated'}
            
        except Exception as e:
            logger.error(f"Error generating herbal recommendations: {str(e)}")
            return {'condition': condition, 'herbal_medicines': [], 'error': str(e)}
    
    def generate_herbal_recommendations_by_icd(self, icd_codes: List[str], patient_context: Optional[PatientContext] = None) -> Dict[str, Any]:
        """Generate herbal recommendations based on ICD-11 codes"""
        
        try:
            conditions_text = ', '.join(icd_codes)
            
            prompt_data = {
                'icd_codes': icd_codes,
                'patient_context_summary': self._create_patient_summary(patient_context) if patient_context else None
            }
            
            prompt_request = AIPromptRequest(
                interaction_type=AIInteractionType.RECOMMENDATION,
                primary_input=f"Generate herbal medicine recommendations for ICD-11 codes: {conditions_text}",
                patient_context=patient_context,
                additional_context=prompt_data
            )
            
            enhanced_prompt, metadata = self.ai_prompt_manager.generate_prompt(prompt_request)
            response = self._send_gemini_request(enhanced_prompt)
            
            if response and response.get('candidates'):
                response_text = response['candidates'][0]['content']['parts'][0]['text']
                
                herbal_data = {
                    'icd_codes': icd_codes,
                    'herbal_medicines': [],
                    'synergistic_combinations': [],
                    'treatment_approach': 'holistic'
                }
                
                # Parse response for herbal recommendations
                lines = response_text.split('\n')
                for line in lines:
                    if any(keyword in line.lower() for keyword in ['herb:', 'medicine:', 'formula:']):
                        herb_info = self._parse_herbal_line(line)
                        if herb_info:
                            herbal_data['herbal_medicines'].append(herb_info)
                
                return herbal_data
                
            return {'icd_codes': icd_codes, 'herbal_medicines': [], 'error': 'No recommendations generated'}
            
        except Exception as e:
            logger.error(f"Error generating ICD-based herbal recommendations: {str(e)}")
            return {'icd_codes': icd_codes, 'herbal_medicines': [], 'error': str(e)}
    
    def generate_lifestyle_recommendations(self, icd_code: str, recommendation_type: str = 'comprehensive', patient_context: Optional[PatientContext] = None) -> Dict[str, Any]:
        """Generate lifestyle and dietary recommendations for ICD-11 code"""
        
        try:
            prompt_data = {
                'icd_code': icd_code,
                'recommendation_type': recommendation_type,
                'patient_context_summary': self._create_patient_summary(patient_context) if patient_context else None
            }
            
            interaction_type = AIInteractionType.RECOMMENDATION
            primary_input = f"Generate {recommendation_type} lifestyle recommendations for ICD-11 code: {icd_code}"
            
            prompt_request = AIPromptRequest(
                interaction_type=interaction_type,
                primary_input=primary_input,
                patient_context=patient_context,
                additional_context=prompt_data
            )
            
            enhanced_prompt, metadata = self.ai_prompt_manager.generate_prompt(prompt_request)
            response = self._send_gemini_request(enhanced_prompt)
            
            if response and response.get('candidates'):
                response_text = response['candidates'][0]['content']['parts'][0]['text']
                
                lifestyle_data = {
                    'icd_code': icd_code,
                    'recommendation_type': recommendation_type,
                    'dietary_recommendations': {},
                    'exercise_recommendations': {},
                    'lifestyle_modifications': {},
                    'stress_management': {},
                    'sleep_hygiene': {}
                }
                
                # Parse different sections
                sections = {
                    'dietary': ['diet', 'food', 'nutrition', 'eat'],
                    'exercise': ['exercise', 'physical', 'activity', 'movement'],
                    'lifestyle': ['lifestyle', 'habit', 'daily', 'routine'],
                    'stress': ['stress', 'anxiety', 'relaxation', 'mental'],
                    'sleep': ['sleep', 'rest', 'bedtime', 'insomnia']
                }
                
                lines = response_text.split('\n')
                current_section = 'general'
                
                for line in lines:
                    line_lower = line.lower()
                    
                    # Determine section
                    for section, keywords in sections.items():
                        if any(keyword in line_lower for keyword in keywords):
                            current_section = section
                            break
                    
                    # Extract recommendations
                    if '•' in line or '-' in line or line.strip().startswith(('1.', '2.', '3.')):
                        recommendation = line.strip().lstrip('•-123456789. ')
                        if recommendation:
                            if current_section == 'dietary':
                                if 'include' in line_lower:
                                    lifestyle_data['dietary_recommendations']['include'] = lifestyle_data['dietary_recommendations'].get('include', []) + [recommendation]
                                elif 'avoid' in line_lower:
                                    lifestyle_data['dietary_recommendations']['avoid'] = lifestyle_data['dietary_recommendations'].get('avoid', []) + [recommendation]
                                else:
                                    lifestyle_data['dietary_recommendations']['general'] = lifestyle_data['dietary_recommendations'].get('general', []) + [recommendation]
                            elif current_section == 'exercise':
                                lifestyle_data['exercise_recommendations']['activities'] = lifestyle_data['exercise_recommendations'].get('activities', []) + [recommendation]
                            elif current_section == 'lifestyle':
                                lifestyle_data['lifestyle_modifications']['changes'] = lifestyle_data['lifestyle_modifications'].get('changes', []) + [recommendation]
                            elif current_section == 'stress':
                                lifestyle_data['stress_management']['techniques'] = lifestyle_data['stress_management'].get('techniques', []) + [recommendation]
                            elif current_section == 'sleep':
                                lifestyle_data['sleep_hygiene']['practices'] = lifestyle_data['sleep_hygiene'].get('practices', []) + [recommendation]
                
                return lifestyle_data
                
            return {'icd_code': icd_code, 'error': 'No recommendations generated'}
            
        except Exception as e:
            logger.error(f"Error generating lifestyle recommendations: {str(e)}")
            return {'icd_code': icd_code, 'error': str(e)}
    
    def _parse_herbal_line(self, line: str) -> Optional[Dict[str, Any]]:
        """Parse a single line of herbal medicine information"""
        
        try:
            line = line.strip().lstrip('•-123456789. ')
            
            if len(line) < 5:  # Too short to be useful
                return None
            
            # Try to extract structured information
            herb_info = {'name': '', 'dosage': '', 'purpose': '', 'preparation': ''}
            
            # Look for patterns
            if '|' in line:
                parts = [p.strip() for p in line.split('|')]
                herb_info['name'] = parts[0]
                for part in parts[1:]:
                    if 'dosage' in part.lower():
                        herb_info['dosage'] = part.replace('Dosage:', '').strip()
                    elif 'purpose' in part.lower():
                        herb_info['purpose'] = part.replace('Purpose:', '').strip()
                    elif 'prep' in part.lower():
                        herb_info['preparation'] = part.replace('Preparation:', '').strip()
            else:
                # Try to extract name from the beginning
                words = line.split()
                if len(words) > 0:
                    # Assume first 1-3 words are the herb name
                    if len(words) >= 3 and words[1].lower() in ['and', '&', '+']:
                        herb_info['name'] = ' '.join(words[:3])
                        herb_info['purpose'] = ' '.join(words[3:])
                    else:
                        herb_info['name'] = words[0]
                        herb_info['purpose'] = ' '.join(words[1:])
            
            # Only return if we have at least a name
            return herb_info if herb_info['name'] else None
            
        except Exception as e:
            logger.error(f"Error parsing herbal line: {str(e)}")
            return None
    
    def _create_patient_summary(self, patient_context: PatientContext) -> str:
        """Create a concise patient summary for AI context"""
        
        try:
            summary_parts = []
            
            if patient_context.age:
                summary_parts.append(f"Age: {patient_context.age}")
            
            if patient_context.gender:
                summary_parts.append(f"Gender: {patient_context.gender}")
            
            if patient_context.location:
                summary_parts.append(f"Location: {patient_context.location}")
            
            if patient_context.lifestyle:
                summary_parts.append(f"Lifestyle: {patient_context.lifestyle}")
            
            if patient_context.medical_history:
                history = ', '.join(patient_context.medical_history[:3])  # Limit to first 3
                summary_parts.append(f"Medical History: {history}")
            
            if patient_context.current_medications:
                meds = ', '.join(patient_context.current_medications[:3])  # Limit to first 3
                summary_parts.append(f"Current Medications: {meds}")
            
            return "; ".join(summary_parts)
            
        except Exception as e:
            logger.error(f"Error creating patient summary: {str(e)}")
            return "No patient context provided"
    
    def _generate_offline_reverse_mapping(self, icd_code: str, icd_name: str = "") -> Dict[str, Any]:
        """Generate offline fallback reverse mapping with realistic medical data"""
        
        # Medical knowledge-based mappings for common ICD codes
        offline_mappings = {
            'R50': {
                'ayurvedic': {'term': 'Jwara', 'description': 'Classical fever concept with imbalance of doshas'},
                'tcm': {'term': 'Re Bing', 'description': 'Heat illness from external or internal heat pathogen'},
                'unani': {'term': 'Humma', 'description': 'Febrile condition with heat and moisture imbalance'},
                'herbs': [
                    {'name': 'Giloy (Tinospora cordifolia)', 'dosage': '500mg twice daily', 'purpose': 'Antipyretic and immune modulation'},
                    {'name': 'Tulsi (Ocimum sanctum)', 'dosage': '2-3 fresh leaves or 1 cup decoction', 'purpose': 'Anti-inflammatory and fever reduction'},
                    {'name': 'Ginger (Zingiber officinale)', 'dosage': '1-2g fresh or powder', 'purpose': 'Diaphoretic and warming'}
                ],
                'dietary': {
                    'include': ['warm water', 'rice gruel', 'light soups', 'fresh fruits'],
                    'avoid': ['cold drinks', 'heavy oily foods', 'dairy products', 'raw foods'],
                    'principles': 'Light, warm, easily digestible diet to support recovery'
                },
                'confidence': 0.75
            },
            'E11': {
                'ayurvedic': {'term': 'Madhumeha (Prameha)', 'description': 'Sweet urine disorder with Kapha-Vata imbalance'},
                'tcm': {'term': 'Xiao Ke', 'description': 'Wasting-thirst syndrome with Yin deficiency'},
                'unani': {'term': 'Ziabetes', 'description': 'Condition of excessive urination and thirst'},
                'herbs': [
                    {'name': 'Gudmar (Gymnema sylvestre)', 'dosage': '400mg twice daily', 'purpose': 'Blood sugar regulation'},
                    {'name': 'Bitter Melon (Momordica charantia)', 'dosage': '50-100ml juice', 'purpose': 'Natural insulin-like effects'},
                    {'name': 'Fenugreek (Trigonella foenum-graecum)', 'dosage': '2-5g seeds', 'purpose': 'Glucose metabolism'}
                ],
                'dietary': {
                    'include': ['whole grains', 'bitter vegetables', 'leafy greens', 'nuts'],
                    'avoid': ['refined sugars', 'white rice', 'processed foods', 'sweet fruits'],
                    'principles': 'Low glycemic index foods with emphasis on fiber'
                },
                'confidence': 0.82
            },
            'I10': {
                'ayurvedic': {'term': 'Raktagata Vata', 'description': 'Vata vitiation in blood circulation'},
                'tcm': {'term': 'Gan Yang Shang Kang', 'description': 'Liver Yang rising causing pressure'},
                'unani': {'term': 'Zaghtud Dam Qawi', 'description': 'Strong blood pressure condition'},
                'herbs': [
                    {'name': 'Sarpagandha (Rauwolfia serpentina)', 'dosage': '200-300mg', 'purpose': 'Blood pressure regulation'},
                    {'name': 'Arjuna (Terminalia arjuna)', 'dosage': '500mg twice daily', 'purpose': 'Cardio-protective and pressure control'},
                    {'name': 'Ashwagandha (Withania somnifera)', 'dosage': '300-500mg', 'purpose': 'Stress reduction and adaptogenic'}
                ],
                'dietary': {
                    'include': ['garlic', 'celery', 'beetroot', 'green tea'],
                    'avoid': ['excess salt', 'alcohol', 'caffeine', 'processed meats'],
                    'principles': 'DASH diet principles with reduced sodium'
                },
                'confidence': 0.78
            }
        }
        
        # Get mapping data or use generic fallback
        mapping_data = offline_mappings.get(icd_code, {
            'ayurvedic': {'term': 'General condition', 'description': 'Traditional approach based on symptom manifestation'},
            'tcm': {'term': 'Pattern imbalance', 'description': 'Qi and blood harmony approach'},
            'unani': {'term': 'Mizaj disturbance', 'description': 'Temperament-based treatment'},
            'herbs': [
                {'name': 'Tulsi (Holy Basil)', 'dosage': '500mg', 'purpose': 'General wellness and immune support'},
                {'name': 'Turmeric (Curcuma longa)', 'dosage': '500-1000mg', 'purpose': 'Anti-inflammatory'},
            ],
            'dietary': {
                'include': ['fresh vegetables', 'whole grains', 'lean proteins'],
                'avoid': ['processed foods', 'excess sugar', 'artificial additives'],
                'principles': 'Balanced diet supporting natural healing'
            },
            'confidence': 0.65
        })
        
        return {
            'success': True,
            'icd_code': icd_code,
            'icd_name': icd_name or 'Condition lookup',
            'traditional_systems_found': 3,
            'traditional_equivalents': {
                'ayurvedic': mapping_data['ayurvedic'],
                'tcm': mapping_data['tcm'],
                'unani': mapping_data['unani']
            },
            'treatment_recommendations': {
                'herbal_medicines': mapping_data['herbs']
            },
            'dietary_therapy': mapping_data['dietary'],
            'confidence_assessment': {
                'mapping_confidence': mapping_data['confidence'],
                'evidence_level': 'moderate',
                'treatment_evidence': 'Based on traditional practice and available research',
                'safety_profile': 'Generally safe with standard precautions; consult healthcare provider'
            },
            'offline_mode': True,
            'note': 'Generated using offline fallback data. For AI-powered recommendations, please configure GEMINI_API_KEY.'
        }

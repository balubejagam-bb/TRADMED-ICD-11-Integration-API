"""
Comprehensive Audit Trail System for TRADMED-ICD11 Mapping
Provides immutable audit logging, decision tracking, and transparency features
"""

import json
import logging
from datetime import datetime
from typing import Dict, List, Any, Optional
from dataclasses import dataclass, asdict
from enum import Enum
import hashlib
import uuid

logger = logging.getLogger(__name__)

class AuditEventType(Enum):
    """Types of audit events"""
    MAPPING_CREATED = "mapping_created"
    MAPPING_UPDATED = "mapping_updated" 
    MAPPING_VALIDATED = "mapping_validated"
    AI_SUGGESTION = "ai_suggestion"
    USER_DECISION = "user_decision"
    SEMANTIC_ANALYSIS = "semantic_analysis"
    EXPERT_REVIEW = "expert_review"
    SYSTEM_ACTION = "system_action"

class DecisionSource(Enum):
    """Source of mapping decisions"""
    AI_GEMINI = "ai_gemini"
    SEMANTIC_SIMILARITY = "semantic_similarity"
    DATABASE_MATCH = "database_match"
    EXPERT_MANUAL = "expert_manual"
    USER_SELECTION = "user_selection"
    SYSTEM_AUTO = "system_auto"

@dataclass
class AIReasoningStep:
    """Individual step in AI reasoning process"""
    step_number: int
    action: str
    input_data: Dict[str, Any]
    output_data: Dict[str, Any]
    confidence: float
    reasoning: str
    timestamp: str = None
    
    def __post_init__(self):
        if self.timestamp is None:
            self.timestamp = datetime.utcnow().isoformat()

@dataclass
class AlternativeMapping:
    """Alternative mapping considered during decision"""
    icd_code: str
    term_name: str
    confidence: float
    reasoning: str
    source: DecisionSource
    metadata: Dict[str, Any] = None
    
    def __post_init__(self):
        if self.metadata is None:
            self.metadata = {}

@dataclass
class AuditEntry:
    """Immutable audit trail entry"""
    id: str
    event_type: AuditEventType
    timestamp: str
    user_id: Optional[int]
    ip_address: Optional[str]
    
    # Core mapping information
    tradmed_term_id: Optional[int] = None
    tradmed_term_name: Optional[str] = None
    icd11_term_id: Optional[int] = None
    icd11_code: Optional[str] = None
    icd11_term_name: Optional[str] = None
    
    # Decision details
    decision_source: Optional[DecisionSource] = None
    confidence_score: Optional[float] = None
    final_decision: Optional[str] = None
    
    # AI reasoning chain
    ai_model: Optional[str] = None
    ai_reasoning_steps: List[AIReasoningStep] = None
    alternatives_considered: List[AlternativeMapping] = None
    
    # Context and metadata
    session_id: Optional[str] = None
    request_data: Dict[str, Any] = None
    response_data: Dict[str, Any] = None
    additional_context: Dict[str, Any] = None
    
    # Integrity
    checksum: Optional[str] = None
    
    def __post_init__(self):
        if self.id is None:
            self.id = str(uuid.uuid4())
        if self.timestamp is None:
            self.timestamp = datetime.utcnow().isoformat()
        if self.ai_reasoning_steps is None:
            self.ai_reasoning_steps = []
        if self.alternatives_considered is None:
            self.alternatives_considered = []
        if self.request_data is None:
            self.request_data = {}
        if self.response_data is None:
            self.response_data = {}
        if self.additional_context is None:
            self.additional_context = {}
        
        # Calculate checksum for integrity
        self._calculate_checksum()
    
    def _calculate_checksum(self):
        """Calculate checksum for audit entry integrity"""
        # Create a copy without checksum for calculation
        data = asdict(self)
        data.pop('checksum', None)
        
        # Convert to JSON string and calculate hash
        json_str = json.dumps(data, sort_keys=True, default=str)
        self.checksum = hashlib.sha256(json_str.encode()).hexdigest()
    
    def verify_integrity(self) -> bool:
        """Verify audit entry hasn't been tampered with"""
        current_checksum = self.checksum
        self._calculate_checksum()
        return current_checksum == self.checksum

class AuditTrailManager:
    """Manages audit trail operations"""
    
    def __init__(self, storage_path: str = "data/audit_trail.jsonl"):
        self.storage_path = storage_path
        self._ensure_storage_directory()
    
    def _ensure_storage_directory(self):
        """Ensure audit storage directory exists"""
        import os
        os.makedirs(os.path.dirname(self.storage_path), exist_ok=True)
    
    def log_mapping_creation(self, user_id: int, ip_address: str, 
                           tradmed_term_id: int, tradmed_term_name: str,
                           icd11_term_id: int, icd11_code: str, icd11_term_name: str,
                           decision_source: DecisionSource, confidence: float,
                           ai_reasoning: List[AIReasoningStep] = None,
                           alternatives: List[AlternativeMapping] = None,
                           session_id: str = None, **kwargs) -> str:
        """Log mapping creation with full audit trail"""
        
        audit_entry = AuditEntry(
            event_type=AuditEventType.MAPPING_CREATED,
            user_id=user_id,
            ip_address=ip_address,
            tradmed_term_id=tradmed_term_id,
            tradmed_term_name=tradmed_term_name,
            icd11_term_id=icd11_term_id,
            icd11_code=icd11_code,
            icd11_term_name=icd11_term_name,
            decision_source=decision_source,
            confidence_score=confidence,
            final_decision=f"MAPPED: {tradmed_term_name} -> {icd11_code}",
            ai_reasoning_steps=ai_reasoning or [],
            alternatives_considered=alternatives or [],
            session_id=session_id,
            additional_context=kwargs
        )
        
        return self._write_audit_entry(audit_entry)
    
    def log_ai_suggestion(self, user_id: int, ip_address: str,
                         tradmed_term_name: str, ai_model: str,
                         reasoning_steps: List[AIReasoningStep],
                         alternatives: List[AlternativeMapping],
                         session_id: str = None, **kwargs) -> str:
        """Log AI suggestion process with detailed reasoning"""
        
        audit_entry = AuditEntry(
            event_type=AuditEventType.AI_SUGGESTION,
            user_id=user_id,
            ip_address=ip_address,
            tradmed_term_name=tradmed_term_name,
            ai_model=ai_model,
            ai_reasoning_steps=reasoning_steps,
            alternatives_considered=alternatives,
            session_id=session_id,
            additional_context=kwargs
        )
        
        return self._write_audit_entry(audit_entry)
    
    def log_user_decision(self, user_id: int, ip_address: str,
                         decision: str, context: Dict[str, Any],
                         session_id: str = None, **kwargs) -> str:
        """Log user decision with context"""
        
        audit_entry = AuditEntry(
            event_type=AuditEventType.USER_DECISION,
            user_id=user_id,
            ip_address=ip_address,
            final_decision=decision,
            session_id=session_id,
            request_data=context,
            additional_context=kwargs
        )
        
        return self._write_audit_entry(audit_entry)
    
    def log_expert_review(self, user_id: int, ip_address: str,
                         mapping_id: int, review_result: str,
                         comments: str, session_id: str = None, **kwargs) -> str:
        """Log expert review of mapping"""
        
        audit_entry = AuditEntry(
            event_type=AuditEventType.EXPERT_REVIEW,
            user_id=user_id,
            ip_address=ip_address,
            final_decision=review_result,
            session_id=session_id,
            additional_context={
                'mapping_id': mapping_id,
                'review_comments': comments,
                **kwargs
            }
        )
        
        return self._write_audit_entry(audit_entry)
    
    def _write_audit_entry(self, entry: AuditEntry) -> str:
        """Write audit entry to storage (append-only)"""
        try:
            # Convert dataclasses to dict for JSON serialization
            entry_dict = asdict(entry)
            
            # Convert enums to their values
            if entry_dict.get('event_type'):
                entry_dict['event_type'] = entry_dict['event_type'].value
            if entry_dict.get('decision_source'):
                entry_dict['decision_source'] = entry_dict['decision_source'].value
            
            # Convert nested dataclasses
            if entry_dict.get('ai_reasoning_steps'):
                entry_dict['ai_reasoning_steps'] = [
                    asdict(step) for step in entry.ai_reasoning_steps
                ]
            
            if entry_dict.get('alternatives_considered'):
                entry_dict['alternatives_considered'] = [
                    {**asdict(alt), 'source': alt.source.value} 
                    for alt in entry.alternatives_considered
                ]
            
            # Write to append-only log file
            with open(self.storage_path, 'a', encoding='utf-8') as f:
                f.write(json.dumps(entry_dict, default=str) + '\n')
            
            logger.info(f"📋 Audit entry logged: {entry.event_type.value} [{entry.id}]")
            return entry.id
            
        except Exception as e:
            logger.error(f"❌ Failed to write audit entry: {e}")
            return None
    
    def get_audit_trail(self, limit: int = 100, offset: int = 0,
                       event_type: AuditEventType = None,
                       user_id: int = None,
                       start_date: str = None, 
                       end_date: str = None) -> List[Dict[str, Any]]:
        """Retrieve audit trail with filters"""
        try:
            entries = []
            
            with open(self.storage_path, 'r', encoding='utf-8') as f:
                for line_num, line in enumerate(f):
                    # Apply offset
                    if line_num < offset:
                        continue
                    
                    # Apply limit
                    if len(entries) >= limit:
                        break
                    
                    try:
                        entry = json.loads(line.strip())
                        
                        # Apply filters
                        if event_type and entry.get('event_type') != event_type.value:
                            continue
                        
                        if user_id and entry.get('user_id') != user_id:
                            continue
                        
                        if start_date and entry.get('timestamp', '') < start_date:
                            continue
                        
                        if end_date and entry.get('timestamp', '') > end_date:
                            continue
                        
                        entries.append(entry)
                        
                    except json.JSONDecodeError as e:
                        logger.warning(f"⚠️ Corrupted audit entry at line {line_num}: {e}")
                        continue
            
            return entries[::-1]  # Return in reverse chronological order
            
        except FileNotFoundError:
            logger.info("📋 No audit trail file found, returning empty list")
            return []
        except Exception as e:
            logger.error(f"❌ Failed to read audit trail: {e}")
            return []
    
    def get_mapping_audit_chain(self, mapping_id: int = None,
                               tradmed_term_id: int = None,
                               session_id: str = None) -> List[Dict[str, Any]]:
        """Get complete audit chain for a specific mapping"""
        try:
            chain = []
            
            with open(self.storage_path, 'r', encoding='utf-8') as f:
                for line in f:
                    try:
                        entry = json.loads(line.strip())
                        
                        # Match by mapping ID, term ID, or session ID
                        if (mapping_id and entry.get('additional_context', {}).get('mapping_id') == mapping_id) or \
                           (tradmed_term_id and entry.get('tradmed_term_id') == tradmed_term_id) or \
                           (session_id and entry.get('session_id') == session_id):
                            chain.append(entry)
                            
                    except json.JSONDecodeError:
                        continue
            
            # Sort by timestamp
            chain.sort(key=lambda x: x.get('timestamp', ''))
            
            return chain
            
        except FileNotFoundError:
            return []
        except Exception as e:
            logger.error(f"❌ Failed to get mapping audit chain: {e}")
            return []
    
    def export_audit_trail(self, format: str = 'json',
                          start_date: str = None,
                          end_date: str = None) -> str:
        """Export audit trail in specified format"""
        try:
            entries = self.get_audit_trail(
                limit=10000,  # Large limit for export
                start_date=start_date,
                end_date=end_date
            )
            
            if format.lower() == 'json':
                return json.dumps(entries, indent=2, default=str)
            
            elif format.lower() == 'csv':
                import csv
                import io
                
                if not entries:
                    return ""
                
                output = io.StringIO()
                writer = csv.DictWriter(output, fieldnames=entries[0].keys())
                writer.writeheader()
                
                for entry in entries:
                    # Flatten complex fields for CSV
                    flattened = {}
                    for key, value in entry.items():
                        if isinstance(value, (list, dict)):
                            flattened[key] = json.dumps(value, default=str)
                        else:
                            flattened[key] = value
                    writer.writerow(flattened)
                
                return output.getvalue()
            
            else:
                raise ValueError(f"Unsupported export format: {format}")
                
        except Exception as e:
            logger.error(f"❌ Failed to export audit trail: {e}")
            return ""
    
    def verify_audit_integrity(self) -> Dict[str, Any]:
        """Verify integrity of entire audit trail"""
        try:
            total_entries = 0
            valid_entries = 0
            corrupted_entries = []
            
            with open(self.storage_path, 'r', encoding='utf-8') as f:
                for line_num, line in enumerate(f):
                    total_entries += 1
                    
                    try:
                        entry_dict = json.loads(line.strip())
                        
                        # Reconstruct AuditEntry to verify checksum
                        # Note: This is simplified - full reconstruction would need enum conversion
                        stored_checksum = entry_dict.get('checksum')
                        entry_dict.pop('checksum', None)
                        
                        # Calculate expected checksum
                        json_str = json.dumps(entry_dict, sort_keys=True, default=str)
                        expected_checksum = hashlib.sha256(json_str.encode()).hexdigest()
                        
                        if stored_checksum == expected_checksum:
                            valid_entries += 1
                        else:
                            corrupted_entries.append({
                                'line': line_num + 1,
                                'id': entry_dict.get('id'),
                                'timestamp': entry_dict.get('timestamp')
                            })
                            
                    except (json.JSONDecodeError, Exception) as e:
                        corrupted_entries.append({
                            'line': line_num + 1,
                            'error': str(e),
                            'timestamp': None
                        })
            
            return {
                'total_entries': total_entries,
                'valid_entries': valid_entries,
                'corrupted_entries': len(corrupted_entries),
                'integrity_percentage': (valid_entries / total_entries * 100) if total_entries > 0 else 100,
                'corruption_details': corrupted_entries[:10]  # Limit details
            }
            
        except FileNotFoundError:
            return {
                'total_entries': 0,
                'valid_entries': 0,
                'corrupted_entries': 0,
                'integrity_percentage': 100,
                'corruption_details': []
            }
        except Exception as e:
            logger.error(f"❌ Failed to verify audit integrity: {e}")
            return {'error': str(e)}

# Global audit trail manager instance
audit_manager = None

def initialize_audit_trail():
    """Initialize global audit trail manager"""
    global audit_manager
    try:
        audit_manager = AuditTrailManager()
        logger.info("📋 Audit trail system initialized")
        return audit_manager
    except Exception as e:
        logger.error(f"❌ Failed to initialize audit trail: {e}")
        return None

def get_audit_manager() -> Optional[AuditTrailManager]:
    """Get global audit trail manager"""
    return audit_manager

# Convenience functions for common audit operations
def log_mapping_decision(user_id: int, ip_address: str,
                        tradmed_term_id: int, tradmed_term_name: str,
                        icd11_term_id: int, icd11_code: str, icd11_term_name: str,
                        confidence: float, ai_model: str = None,
                        reasoning_steps: List[Dict] = None,
                        alternatives: List[Dict] = None,
                        session_id: str = None) -> str:
    """Convenience function to log mapping decision with AI reasoning"""
    
    if not audit_manager:
        return None
    
    # Convert reasoning steps to AIReasoningStep objects
    ai_steps = []
    if reasoning_steps:
        for i, step in enumerate(reasoning_steps):
            ai_steps.append(AIReasoningStep(
                step_number=i + 1,
                action=step.get('action', 'analysis'),
                input_data=step.get('input', {}),
                output_data=step.get('output', {}),
                confidence=step.get('confidence', 0.0),
                reasoning=step.get('reasoning', '')
            ))
    
    # Convert alternatives to AlternativeMapping objects
    alt_mappings = []
    if alternatives:
        for alt in alternatives:
            alt_mappings.append(AlternativeMapping(
                icd_code=alt.get('icd_code', ''),
                term_name=alt.get('term_name', ''),
                confidence=alt.get('confidence', 0.0),
                reasoning=alt.get('reasoning', ''),
                source=DecisionSource.AI_GEMINI if ai_model else DecisionSource.SYSTEM_AUTO,
                metadata=alt.get('metadata', {})
            ))
    
    return audit_manager.log_mapping_creation(
        user_id=user_id,
        ip_address=ip_address,
        tradmed_term_id=tradmed_term_id,
        tradmed_term_name=tradmed_term_name,
        icd11_term_id=icd11_term_id,
        icd11_code=icd11_code,
        icd11_term_name=icd11_term_name,
        decision_source=DecisionSource.AI_GEMINI if ai_model else DecisionSource.SYSTEM_AUTO,
        confidence=confidence,
        ai_reasoning=ai_steps,
        alternatives=alt_mappings,
        session_id=session_id,
        ai_model=ai_model
    )
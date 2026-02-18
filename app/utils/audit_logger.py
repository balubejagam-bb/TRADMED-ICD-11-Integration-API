"""
Audit Logger for TRADMED-ICD-11 Mapping System
Implements HACKATHON REQUIREMENT #6: Audit & Traceability Dashboard
"""

from flask import request
from datetime import datetime
from app.database import db
from app.models import MappingAuditLog
from typing import Dict, Any, Optional
import json


class AuditLogger:
    """
    Comprehensive audit logging for mapping decisions
    Ensures transparency and explainability in AI-based mappings
    """
    
    @staticmethod
    def log_mapping_creation(
        mapping_id: int,
        user_id: int,
        ai_response: Dict[str, Any],
        confidence_factors: Optional[Dict[str, float]] = None,
        suggested_alternatives: Optional[list] = None
    ) -> MappingAuditLog:
        """
        Log the creation of a new mapping with full AI decision details
        
        Args:
            mapping_id: ID of the created mapping
            user_id: ID of the user who created the mapping
            ai_response: Complete AI response with reasoning
            confidence_factors: Breakdown of confidence scoring factors
            suggested_alternatives: Other ICD-11 codes that were considered
        """
        
        try:
            # Defensive: ensure ai_response is a dict
            if not isinstance(ai_response, dict):
                try:
                    ai_response = {'raw_response': str(ai_response)}
                except Exception:
                    ai_response = {'raw_response': 'unavailable'}

            # Extract reasoning chain from AI response
            reasoning_chain = AuditLogger._extract_reasoning_chain(ai_response)

            # Get request context
            ip_address = request.remote_addr if request else None
            user_agent = request.headers.get('User-Agent') if request else None

            audit_log = MappingAuditLog(
                mapping_id=mapping_id,
                action_type='created',
                reasoning_chain=reasoning_chain,
                confidence_factors=confidence_factors or {},
                ai_model_version='gemini-2.5-flash',
                ai_temperature=0.6,
                ai_max_tokens=800,
                suggested_alternatives=suggested_alternatives,
                linguistic_similarity_score=confidence_factors.get('linguistic_similarity') if confidence_factors else None,
                symptom_match_percentage=confidence_factors.get('symptom_match') if confidence_factors else None,
                treatment_correlation=confidence_factors.get('treatment_correlation') if confidence_factors else None,
                cultural_context_relevance=confidence_factors.get('cultural_context') if confidence_factors else None,
                user_id=user_id,
                timestamp=datetime.utcnow(),
                ip_address=ip_address,
                user_agent=user_agent
            )

            db.session.add(audit_log)
            db.session.commit()
            return audit_log
        except Exception as e:
            # Fail-safe: if audit logging fails, rollback and return None
            try:
                db.session.rollback()
            except Exception:
                pass
            # Log to standard output - do not raise further to avoid breaking main flow
            print(f"⚠️ AuditLogger.log_mapping_creation failed: {e}")
            return None
    
    @staticmethod
    def log_mapping_modification(
        mapping_id: int,
        user_id: int,
        previous_values: Dict[str, Any],
        new_values: Dict[str, Any],
        modification_reason: str
    ) -> MappingAuditLog:
        """
        Log modifications to an existing mapping
        
        Args:
            mapping_id: ID of the modified mapping
            user_id: ID of the user who modified the mapping
            previous_values: Previous mapping state
            new_values: New mapping state
            modification_reason: Why the mapping was modified
        """
        
        try:
            ip_address = request.remote_addr if request else None
            user_agent = request.headers.get('User-Agent') if request else None

            audit_log = MappingAuditLog(
                mapping_id=mapping_id,
                action_type='modified',
                user_id=user_id,
                previous_values=previous_values,
                new_values=new_values,
                modification_reason=modification_reason,
                timestamp=datetime.utcnow(),
                ip_address=ip_address,
                user_agent=user_agent
            )

            db.session.add(audit_log)
            db.session.commit()
            return audit_log
        except Exception as e:
            try:
                db.session.rollback()
            except Exception:
                pass
            print(f"⚠️ AuditLogger.log_mapping_modification failed: {e}")
            return None
    
    @staticmethod
    def log_mapping_verification(
        mapping_id: int,
        user_id: int,
        verification_notes: Optional[str] = None
    ) -> MappingAuditLog:
        """
        Log verification of a mapping by an authorized user
        
        Args:
            mapping_id: ID of the verified mapping
            user_id: ID of the verifying user
            verification_notes: Optional notes about the verification
        """
        
        try:
            ip_address = request.remote_addr if request else None
            user_agent = request.headers.get('User-Agent') if request else None

            audit_log = MappingAuditLog(
                mapping_id=mapping_id,
                action_type='verified',
                user_id=user_id,
                modification_reason=verification_notes,
                timestamp=datetime.utcnow(),
                ip_address=ip_address,
                user_agent=user_agent
            )

            db.session.add(audit_log)
            db.session.commit()
            return audit_log
        except Exception as e:
            try:
                db.session.rollback()
            except Exception:
                pass
            print(f"⚠️ AuditLogger.log_mapping_verification failed: {e}")
            return None
    
    @staticmethod
    def log_fhir_generation(
        mapping_id: int,
        user_id: int,
        fhir_validation_status: str = 'valid'
    ) -> MappingAuditLog:
        """
        Log FHIR resource generation for a mapping
        
        Args:
            mapping_id: ID of the mapping
            user_id: ID of the user requesting FHIR generation
            fhir_validation_status: Validation status of generated FHIR
        """
        
        try:
            audit_log = MappingAuditLog(
                mapping_id=mapping_id,
                action_type='fhir_generated',
                user_id=user_id,
                fhir_generated=True,
                fhir_generation_timestamp=datetime.utcnow(),
                fhir_validation_status=fhir_validation_status,
                timestamp=datetime.utcnow()
            )

            db.session.add(audit_log)
            db.session.commit()
            return audit_log
        except Exception as e:
            try:
                db.session.rollback()
            except Exception:
                pass
            print(f"⚠️ AuditLogger.log_fhir_generation failed: {e}")
            return None
    
    @staticmethod
    def get_mapping_audit_trail(mapping_id: int) -> list:
        """
        Retrieve complete audit trail for a mapping
        
        Args:
            mapping_id: ID of the mapping
            
        Returns:
            List of audit log entries in chronological order
        """
        
        audit_logs = MappingAuditLog.query.filter_by(mapping_id=mapping_id)\
            .order_by(MappingAuditLog.timestamp.asc())\
            .all()
        
        return [
            {
                'id': log.id,
                'action_type': log.action_type,
                'timestamp': log.timestamp.isoformat(),
                'user_id': log.user_id,
                'reasoning_chain': log.reasoning_chain,
                'confidence_factors': log.confidence_factors,
                'ai_model_version': log.ai_model_version,
                'linguistic_similarity': log.linguistic_similarity_score,
                'symptom_match': log.symptom_match_percentage,
                'treatment_correlation': log.treatment_correlation,
                'cultural_context': log.cultural_context_relevance,
                'suggested_alternatives': log.suggested_alternatives,
                'fhir_generated': log.fhir_generated,
                'fhir_validation_status': log.fhir_validation_status,
                'modification_reason': log.modification_reason,
                'previous_values': log.previous_values,
                'new_values': log.new_values,
                'ip_address': log.ip_address
            }
            for log in audit_logs
        ]
    
    @staticmethod
    def get_explainability_data(mapping_id: int) -> Dict[str, Any]:
        """
        Get detailed explainability data for a mapping decision
        
        Args:
            mapping_id: ID of the mapping
            
        Returns:
            Dictionary with complete decision explanation
        """
        
        # Get the creation audit log
        creation_log = MappingAuditLog.query.filter_by(
            mapping_id=mapping_id,
            action_type='created'
        ).first()
        
        if not creation_log:
            return {'error': 'No audit log found for this mapping'}
        
        return {
            'ai_model': creation_log.ai_model_version,
            'ai_settings': {
                'temperature': creation_log.ai_temperature,
                'max_tokens': creation_log.ai_max_tokens
            },
            'reasoning_steps': creation_log.reasoning_chain,
            'confidence_breakdown': {
                'linguistic_similarity': creation_log.linguistic_similarity_score,
                'symptom_match': creation_log.symptom_match_percentage,
                'treatment_correlation': creation_log.treatment_correlation,
                'cultural_context': creation_log.cultural_context_relevance,
                'overall_factors': creation_log.confidence_factors
            },
            'alternatives_considered': creation_log.suggested_alternatives,
            'decision_timestamp': creation_log.timestamp.isoformat(),
            'created_by_user_id': creation_log.user_id
        }
    
    @staticmethod
    def _extract_reasoning_chain(ai_response: Dict[str, Any]) -> Dict[str, Any]:
        """
        Extract structured reasoning chain from AI response
        
        Args:
            ai_response: Raw AI response dictionary
            
        Returns:
            Structured reasoning chain
        """
        
        reasoning_chain = {
            'semantic_analysis': None,
            'symptom_mapping': None,
            'treatment_correlation': None,
            'cultural_context': None,
            'evidence_validation': None,
            'final_recommendation': None
        }
        
        # Extract from comprehensive_mapping if available
        if 'comprehensive_mapping' in ai_response:
            comp_map = ai_response['comprehensive_mapping']
            
            if isinstance(comp_map, dict):
                reasoning_chain['semantic_analysis'] = comp_map.get('semantic_analysis')
                reasoning_chain['symptom_mapping'] = comp_map.get('symptom_mapping')
                reasoning_chain['treatment_correlation'] = comp_map.get('treatment_pathways')
                reasoning_chain['cultural_context'] = comp_map.get('cultural_considerations')
                reasoning_chain['evidence_validation'] = comp_map.get('evidence_based')
                
                # Extract primary mappings as final recommendation
                if 'primary_mappings' in comp_map:
                    reasoning_chain['final_recommendation'] = comp_map['primary_mappings'][:3]
        
        # Fallback: Extract from raw response text
        if not any(reasoning_chain.values()) and 'raw_response' in ai_response:
            reasoning_chain['raw_ai_response'] = ai_response['raw_response']
        
        return reasoning_chain


def init_audit_logger(app):
    """Initialize audit logger with Flask app context"""
    app.audit_logger = AuditLogger()

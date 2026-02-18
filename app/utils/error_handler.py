"""
Enhanced Error Handler for TRADMED-ICD-11 Medical System
Provides comprehensive error handling with medical context and user-friendly messages
"""

import logging
import traceback
import sys
from typing import Dict, Any, Optional, List, Tuple
from dataclasses import dataclass
from datetime import datetime
from enum import Enum
from functools import wraps
import json

logger = logging.getLogger(__name__)

class ErrorSeverity(Enum):
    LOW = "low"
    MEDIUM = "medium"
    HIGH = "high"
    CRITICAL = "critical"

class ErrorCategory(Enum):
    SYSTEM = "system"
    MEDICAL = "medical"
    USER_INPUT = "user_input"
    API = "api"
    DATABASE = "database"
    AI_MODEL = "ai_model"
    AUTHENTICATION = "authentication"
    VALIDATION = "validation"

@dataclass
class MedicalError:
    """Structured medical error with context"""
    error_id: str
    category: ErrorCategory
    severity: ErrorSeverity
    title: str
    message: str
    technical_details: str
    user_message: str
    suggested_actions: List[str]
    medical_context: Optional[str] = None
    error_code: Optional[str] = None
    timestamp: datetime = None
    stack_trace: Optional[str] = None
    
    def __post_init__(self):
        if self.timestamp is None:
            self.timestamp = datetime.now()

class MedicalErrorHandler:
    """
    Comprehensive error handler for medical applications
    """
    
    def __init__(self):
        self.logger = logging.getLogger(__name__)
        self.error_registry = {}
        self._setup_medical_error_messages()
    
    def _setup_medical_error_messages(self):
        """Setup predefined medical error messages"""
        self.medical_messages = {
            # System Errors
            "system_unavailable": {
                "title": "Medical System Temporarily Unavailable",
                "user_message": "Our medical mapping system is currently undergoing maintenance. Please try again in a few minutes.",
                "actions": ["Wait 5-10 minutes and retry", "Contact medical IT support if persistent", "Use manual mapping as backup"]
            },
            "database_connection": {
                "title": "Medical Database Connection Issue",
                "user_message": "Unable to connect to the medical terminology database. Patient data remains secure.",
                "actions": ["Check network connection", "Verify database server status", "Use offline mode if available"]
            },
            
            # Medical Data Errors
            "invalid_medical_term": {
                "title": "Unrecognized Medical Terminology",
                "user_message": "The medical term entered is not recognized in our database. Please verify the spelling or use standard medical terminology.",
                "actions": ["Check spelling and format", "Use ICD-11 standard terms", "Consult medical terminology guide", "Contact medical coding specialist"]
            },
            "mapping_confidence_low": {
                "title": "Low Confidence Medical Mapping",
                "user_message": "The AI system has low confidence in this medical mapping. Manual verification is recommended.",
                "actions": ["Review mapping manually", "Consult medical coding expert", "Use alternative search terms", "Check for recent terminology updates"]
            },
            
            # AI Model Errors
            "ai_model_unavailable": {
                "title": "AI Medical Assistant Unavailable",
                "user_message": "The AI medical assistant is currently unavailable. Manual processes are still functional.",
                "actions": ["Use manual mapping tools", "Check AI service status", "Contact technical support", "Try again in a few minutes"]
            },
            "gemini_api_error": {
                "title": "AI Analysis Service Error",
                "user_message": "The AI analysis service encountered an issue. Your data has been saved and you can continue with manual review.",
                "actions": ["Continue with manual review", "Save work and retry later", "Check internet connection", "Contact AI service support"]
            },
            
            # User Input Errors
            "invalid_input_format": {
                "title": "Invalid Medical Data Format",
                "user_message": "The medical data format is incorrect. Please follow the standard medical terminology format.",
                "actions": ["Check data format guidelines", "Use provided templates", "Validate input against standards", "Contact data entry training"]
            },
            "missing_required_fields": {
                "title": "Missing Required Medical Information",
                "user_message": "Some required medical fields are missing. Complete information ensures accurate mapping.",
                "actions": ["Fill in all required fields", "Review medical data completeness", "Use field validation guide", "Save draft and return later"]
            },
            
            # Authentication Errors
            "unauthorized_access": {
                "title": "Medical System Access Denied",
                "user_message": "Your medical credentials do not have permission for this operation. Contact your administrator.",
                "actions": ["Verify medical credentials", "Contact system administrator", "Check role permissions", "Request access upgrade"]
            },
            "session_expired": {
                "title": "Medical Session Expired",
                "user_message": "Your medical session has expired for security. Please log in again to continue.",
                "actions": ["Log in again", "Save any unsaved work", "Check auto-save features", "Contact IT if issues persist"]
            },
            
            # API Errors
            "external_api_failure": {
                "title": "External Medical Service Unavailable",
                "user_message": "An external medical service is currently unavailable. Core functions remain operational.",
                "actions": ["Use internal tools only", "Check service status page", "Try alternative methods", "Contact service provider"]
            },
            "rate_limit_exceeded": {
                "title": "Medical API Usage Limit Reached",
                "user_message": "You have reached the hourly limit for medical API calls. Please wait or upgrade your plan.",
                "actions": ["Wait for limit reset", "Upgrade service plan", "Optimize API usage", "Contact billing department"]
            }
        }
    
    def handle_error(self, error: Exception, 
                    category: ErrorCategory = ErrorCategory.SYSTEM,
                    severity: ErrorSeverity = ErrorSeverity.MEDIUM,
                    medical_context: str = None,
                    user_action: str = None) -> MedicalError:
        """
        Handle and structure any error with medical context
        """
        error_id = f"MED_{datetime.now().strftime('%Y%m%d_%H%M%S')}_{id(error)}"
        
        # Determine error type and get appropriate message
        error_type = self._classify_error(error)
        error_info = self.medical_messages.get(error_type, {
            "title": "Medical System Error",
            "user_message": "An unexpected error occurred. The system is working to resolve this automatically.",
            "actions": ["Try again in a few minutes", "Contact medical IT support", "Use manual backup processes"]
        })
        
        # Create structured medical error
        medical_error = MedicalError(
            error_id=error_id,
            category=category,
            severity=severity,
            title=error_info["title"],
            message=str(error),
            technical_details=self._get_technical_details(error),
            user_message=error_info["user_message"],
            suggested_actions=error_info["actions"],
            medical_context=medical_context,
            error_code=getattr(error, 'code', None),
            stack_trace=traceback.format_exc() if severity in [ErrorSeverity.HIGH, ErrorSeverity.CRITICAL] else None
        )
        
        # Log error appropriately
        self._log_error(medical_error, error)
        
        # Store error for analytics
        self.error_registry[error_id] = medical_error
        
        # Send alerts for critical errors
        if severity == ErrorSeverity.CRITICAL:
            self._send_critical_alert(medical_error)
        
        return medical_error
    
    def _classify_error(self, error: Exception) -> str:
        """Classify error type based on exception characteristics"""
        error_class = error.__class__.__name__
        error_message = str(error).lower()
        
        # Database errors
        if any(term in error_message for term in ['database', 'connection', 'sql', 'db']):
            return "database_connection"
        
        # API errors
        if any(term in error_message for term in ['api', 'request', 'timeout', 'network']):
            if 'rate limit' in error_message or '429' in error_message:
                return "rate_limit_exceeded"
            return "external_api_failure"
        
        # AI/Gemini errors
        if any(term in error_message for term in ['gemini', 'ai', 'model', 'generation']):
            return "gemini_api_error"
        
        # Authentication errors
        if any(term in error_message for term in ['unauthorized', 'permission', 'access denied', '401', '403']):
            return "unauthorized_access"
        
        # Session errors
        if any(term in error_message for term in ['session', 'expired', 'token']):
            return "session_expired"
        
        # Validation errors
        if any(term in error_message for term in ['validation', 'invalid', 'format', 'required']):
            if 'required' in error_message or 'missing' in error_message:
                return "missing_required_fields"
            return "invalid_input_format"
        
        # Medical term errors
        if any(term in error_message for term in ['medical term', 'icd', 'tradmed', 'terminology']):
            return "invalid_medical_term"
        
        # Default system error
        return "system_unavailable"
    
    def _get_technical_details(self, error: Exception) -> str:
        """Extract technical details for debugging"""
        details = {
            "error_type": error.__class__.__name__,
            "error_message": str(error),
            "error_args": str(error.args) if hasattr(error, 'args') else None,
        }
        
        # Add specific attributes if available
        if hasattr(error, '__dict__'):
            for key, value in error.__dict__.items():
                if not key.startswith('_'):
                    details[key] = str(value)
        
        return json.dumps(details, indent=2)
    
    def _log_error(self, medical_error: MedicalError, original_error: Exception):
        """Log error with appropriate level"""
        log_message = f"[{medical_error.error_id}] {medical_error.title}: {medical_error.message}"
        
        if medical_error.severity == ErrorSeverity.CRITICAL:
            self.logger.critical(log_message, exc_info=original_error)
        elif medical_error.severity == ErrorSeverity.HIGH:
            self.logger.error(log_message, exc_info=original_error)
        elif medical_error.severity == ErrorSeverity.MEDIUM:
            self.logger.warning(log_message)
        else:
            self.logger.info(log_message)
    
    def _send_critical_alert(self, medical_error: MedicalError):
        """Send alerts for critical medical system errors"""
        try:
            # In production, this would send alerts via email, SMS, or monitoring system
            alert_message = f"""
            🚨 CRITICAL MEDICAL SYSTEM ERROR 🚨
            
            Error ID: {medical_error.error_id}
            Time: {medical_error.timestamp}
            Title: {medical_error.title}
            Category: {medical_error.category.value}
            
            Medical Context: {medical_error.medical_context or 'None provided'}
            
            Immediate action required!
            """
            
            self.logger.critical(f"CRITICAL ALERT: {alert_message}")
            
            # TODO: Implement actual alerting mechanism
            # - Email to medical IT team
            # - SMS to on-call personnel  
            # - Integration with monitoring systems
            # - Slack/Teams notifications
            
        except Exception as e:
            self.logger.error(f"Failed to send critical alert: {e}")
    
    def get_user_friendly_message(self, error_id: str) -> Dict[str, Any]:
        """Get user-friendly error message for display"""
        if error_id not in self.error_registry:
            return {
                "title": "Medical System Error",
                "message": "An error occurred. Please contact support.",
                "actions": ["Contact medical IT support", "Try again later"],
                "severity": "medium"
            }
        
        medical_error = self.error_registry[error_id]
        return {
            "title": medical_error.title,
            "message": medical_error.user_message,
            "actions": medical_error.suggested_actions,
            "severity": medical_error.severity.value,
            "medical_context": medical_error.medical_context,
            "error_id": error_id
        }
    
    def get_error_statistics(self) -> Dict[str, Any]:
        """Get error statistics for monitoring"""
        if not self.error_registry:
            return {"total_errors": 0}
        
        stats = {
            "total_errors": len(self.error_registry),
            "by_severity": {},
            "by_category": {},
            "recent_errors": [],
            "critical_count": 0
        }
        
        for error in self.error_registry.values():
            # Count by severity
            severity = error.severity.value
            stats["by_severity"][severity] = stats["by_severity"].get(severity, 0) + 1
            
            # Count by category
            category = error.category.value
            stats["by_category"][category] = stats["by_category"].get(category, 0) + 1
            
            # Track critical errors
            if error.severity == ErrorSeverity.CRITICAL:
                stats["critical_count"] += 1
            
            # Recent errors (last 10)
            if len(stats["recent_errors"]) < 10:
                stats["recent_errors"].append({
                    "id": error.error_id,
                    "title": error.title,
                    "severity": error.severity.value,
                    "timestamp": error.timestamp.isoformat()
                })
        
        return stats

# Decorator for automatic error handling
def medical_error_handler(category: ErrorCategory = ErrorCategory.SYSTEM,
                         severity: ErrorSeverity = ErrorSeverity.MEDIUM,
                         medical_context: str = None):
    """
    Decorator to automatically handle errors in medical functions
    """
    def decorator(func):
        @wraps(func)
        def wrapper(*args, **kwargs):
            try:
                return func(*args, **kwargs)
            except Exception as e:
                handler = MedicalErrorHandler()
                medical_error = handler.handle_error(
                    error=e,
                    category=category,
                    severity=severity,
                    medical_context=medical_context or f"Error in {func.__name__}"
                )
                
                # Return error response for API functions
                if hasattr(func, '__name__') and any(term in func.__name__ for term in ['api_', 'route_', 'endpoint_']):
                    return {
                        "success": False,
                        "error_id": medical_error.error_id,
                        "message": medical_error.user_message,
                        "actions": medical_error.suggested_actions
                    }
                
                # Re-raise for non-API functions
                raise e
        
        return wrapper
    return decorator

# Global error handler instance
medical_error_handler_instance = MedicalErrorHandler()

def handle_medical_error(error: Exception, **kwargs) -> MedicalError:
    """Convenience function for handling medical errors"""
    return medical_error_handler_instance.handle_error(error, **kwargs)

def get_error_message(error_id: str) -> Dict[str, Any]:
    """Convenience function for getting user-friendly error messages"""
    return medical_error_handler_instance.get_user_friendly_message(error_id)

# Error recovery utilities
class ErrorRecovery:
    """Utilities for error recovery in medical systems"""
    
    @staticmethod
    def retry_with_backoff(func, max_retries: int = 3, backoff_factor: float = 1.5):
        """Retry function with exponential backoff"""
        import time
        
        for attempt in range(max_retries):
            try:
                return func()
            except Exception as e:
                if attempt == max_retries - 1:
                    raise e
                
                wait_time = backoff_factor ** attempt
                logger.warning(f"Attempt {attempt + 1} failed, retrying in {wait_time}s: {e}")
                time.sleep(wait_time)
    
    @staticmethod
    def fallback_to_cache(func, cache_key: str, cache_duration: int = 300):
        """Fallback to cached results if function fails"""
        try:
            return func()
        except Exception as e:
            logger.warning(f"Function failed, attempting cache fallback: {e}")
            # TODO: Implement cache fallback mechanism
            raise e
    
    @staticmethod
    def graceful_degradation(primary_func, fallback_func, error_message: str = None):
        """Gracefully degrade to fallback function on error"""
        try:
            return primary_func()
        except Exception as e:
            logger.warning(f"Primary function failed, using fallback: {e}")
            if error_message:
                logger.info(error_message)
            return fallback_func()
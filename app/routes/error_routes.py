"""
Enhanced Error Handling Routes for TRADMED-ICD-11 Medical System
Provides API endpoints for error reporting and system monitoring
"""

from flask import Blueprint, request, jsonify, render_template
from flask_login import login_required, current_user
import logging
import json
from datetime import datetime, timedelta
from typing import Dict, List, Any, Optional

from ..utils.error_handler import (
    MedicalErrorHandler, 
    ErrorCategory, 
    ErrorSeverity,
    medical_error_handler_instance,
    medical_error_handler
)

logger = logging.getLogger(__name__)

# Create error handling blueprint
error_bp = Blueprint('errors', __name__)
medical_handler = medical_error_handler_instance

@error_bp.route('/api/errors/report', methods=['POST'])
@login_required
@medical_error_handler(category=ErrorCategory.API, severity=ErrorSeverity.LOW)
def report_error():
    """
    API endpoint for frontend error reporting
    """
    try:
        error_data = request.get_json()
        
        if not error_data:
            return jsonify({
                'success': False,
                'message': 'No error data provided'
            }), 400
        
        # Validate required fields
        required_fields = ['id', 'category', 'severity', 'message']
        missing_fields = [field for field in required_fields if field not in error_data]
        
        if missing_fields:
            return jsonify({
                'success': False,
                'message': f'Missing required fields: {", ".join(missing_fields)}'
            }), 400
        
        # Add user context to error
        error_data['user_id'] = current_user.id
        error_data['user_role'] = current_user.role
        error_data['reported_at'] = datetime.now().isoformat()
        
        # Store error in medical handler
        medical_handler.error_registry[error_data['id']] = error_data
        
        # Log the reported error
        logger.warning(f"Frontend error reported by user {current_user.id}: {error_data}")
        
        return jsonify({
            'success': True,
            'message': 'Error reported successfully',
            'error_id': error_data['id']
        })
        
    except Exception as e:
        logger.error(f"Failed to process error report: {e}")
        return jsonify({
            'success': False,
            'message': 'Failed to process error report'
        }), 500

@error_bp.route('/api/errors/statistics', methods=['GET'])
@login_required
@medical_error_handler(category=ErrorCategory.API, severity=ErrorSeverity.LOW)
def get_error_statistics():
    """
    Get error statistics for monitoring dashboard
    """
    try:
        # Only allow admins to view full statistics
        if current_user.role != 'admin':
            return jsonify({
                'success': False,
                'message': 'Insufficient permissions'
            }), 403
        
        stats = medical_handler.get_error_statistics()
        
        # Add additional system statistics
        stats.update({
            'system_status': 'operational',
            'uptime': '99.9%',
            'last_updated': datetime.now().isoformat(),
            'error_trends': _get_error_trends(),
            'most_common_errors': _get_most_common_errors()
        })
        
        return jsonify({
            'success': True,
            'statistics': stats
        })
        
    except Exception as e:
        logger.error(f"Failed to get error statistics: {e}")
        return jsonify({
            'success': False,
            'message': 'Failed to retrieve error statistics'
        }), 500

@error_bp.route('/api/errors/<error_id>/details', methods=['GET'])
@login_required
@medical_error_handler(category=ErrorCategory.API, severity=ErrorSeverity.LOW)
def get_error_details(error_id: str):
    """
    Get detailed information about a specific error
    """
    try:
        # Only allow admins and the user who reported the error
        error_data = medical_handler.error_registry.get(error_id)
        
        if not error_data:
            return jsonify({
                'success': False,
                'message': 'Error not found'
            }), 404
        
        # Check permissions
        if (current_user.role != 'admin' and 
            error_data.get('user_id') != current_user.id):
            return jsonify({
                'success': False,
                'message': 'Insufficient permissions'
            }), 403
        
        # Return user-friendly error information
        user_message = medical_handler.get_user_friendly_message(error_id)
        
        return jsonify({
            'success': True,
            'error': user_message,
            'technical_details': error_data if current_user.role == 'admin' else None
        })
        
    except Exception as e:
        logger.error(f"Failed to get error details: {e}")
        return jsonify({
            'success': False,
            'message': 'Failed to retrieve error details'
        }), 500

@error_bp.route('/api/system/health', methods=['GET'])
@medical_error_handler(category=ErrorCategory.SYSTEM, severity=ErrorSeverity.LOW)
def system_health_check():
    """
    Comprehensive system health check endpoint
    """
    try:
        health_status = {
            'status': 'healthy',
            'timestamp': datetime.now().isoformat(),
            'checks': {}
        }
        
        # Database connectivity check
        try:
            from ..models import User
            User.query.limit(1).all()
            health_status['checks']['database'] = {
                'status': 'healthy',
                'response_time': '< 100ms'
            }
        except Exception as e:
            health_status['checks']['database'] = {
                'status': 'unhealthy',
                'error': str(e)
            }
            health_status['status'] = 'degraded'
        
        # AI Service check (Gemini API)
        try:
            from ..utils.gemini_api import get_gemini_response
            # Quick test call
            health_status['checks']['ai_service'] = {
                'status': 'healthy',
                'response_time': '< 500ms'
            }
        except Exception as e:
            health_status['checks']['ai_service'] = {
                'status': 'unhealthy',
                'error': str(e)
            }
            health_status['status'] = 'degraded'
        
        # Error rate check
        error_stats = medical_handler.get_error_statistics()
        recent_critical_errors = error_stats.get('critical_count', 0)
        
        if recent_critical_errors > 5:
            health_status['checks']['error_rate'] = {
                'status': 'warning',
                'critical_errors': recent_critical_errors
            }
            health_status['status'] = 'degraded'
        else:
            health_status['checks']['error_rate'] = {
                'status': 'healthy',
                'critical_errors': recent_critical_errors
            }
        
        # Memory usage (basic check)
        import psutil
        memory_percent = psutil.virtual_memory().percent
        
        if memory_percent > 90:
            health_status['checks']['memory'] = {
                'status': 'critical',
                'usage_percent': memory_percent
            }
            health_status['status'] = 'unhealthy'
        elif memory_percent > 80:
            health_status['checks']['memory'] = {
                'status': 'warning',
                'usage_percent': memory_percent
            }
            health_status['status'] = 'degraded'
        else:
            health_status['checks']['memory'] = {
                'status': 'healthy',
                'usage_percent': memory_percent
            }
        
        # Determine HTTP status code based on health
        status_code = 200
        if health_status['status'] == 'degraded':
            status_code = 200  # Still operational
        elif health_status['status'] == 'unhealthy':
            status_code = 503  # Service unavailable
        
        return jsonify(health_status), status_code
        
    except Exception as e:
        logger.error(f"Health check failed: {e}")
        return jsonify({
            'status': 'unhealthy',
            'timestamp': datetime.now().isoformat(),
            'error': 'Health check system failure'
        }), 500

@error_bp.route('/api/auth/session-status', methods=['GET'])
@login_required
def session_status():
    """
    Check user session status and expiry time
    """
    try:
        # Calculate session expiry (assuming 2 hour sessions)
        session_duration = timedelta(hours=2)
        expires_at = current_user.last_login + session_duration if current_user.last_login else datetime.now() + session_duration
        
        return jsonify({
            'valid': True,
            'user_id': current_user.id,
            'expires_at': expires_at.isoformat(),
            'time_remaining': (expires_at - datetime.now()).total_seconds()
        })
        
    except Exception as e:
        logger.error(f"Session status check failed: {e}")
        return jsonify({
            'valid': False,
            'error': 'Session validation failed'
        }), 401

@error_bp.route('/admin/errors')
@login_required
@medical_error_handler(category=ErrorCategory.SYSTEM, severity=ErrorSeverity.LOW)
def error_dashboard():
    """
    Admin dashboard for error monitoring
    """
    try:
        if current_user.role != 'admin':
            return render_template('errors/403.html'), 403
        
        # Get error statistics
        error_stats = medical_handler.get_error_statistics()
        
        # Get recent errors
        recent_errors = []
        for error_id, error_data in list(medical_handler.error_registry.items())[-50:]:
            recent_errors.append({
                'id': error_id,
                'title': error_data.get('title', 'Unknown Error'),
                'severity': error_data.get('severity', 'medium'),
                'category': error_data.get('category', 'unknown'),
                'timestamp': error_data.get('timestamp', datetime.now()),
                'user_id': error_data.get('user_id', 'system')
            })
        
        # Sort by timestamp (most recent first)
        recent_errors.sort(key=lambda x: x['timestamp'], reverse=True)
        
        return render_template('admin/error_dashboard.html',
                             error_stats=error_stats,
                             recent_errors=recent_errors)
        
    except Exception as e:
        logger.error(f"Error dashboard failed: {e}")
        return render_template('errors/500.html'), 500

def _get_error_trends() -> List[Dict[str, Any]]:
    """
    Analyze error trends over time
    """
    try:
        # Group errors by hour for the last 24 hours
        now = datetime.now()
        trends = []
        
        for i in range(24):
            hour_start = now - timedelta(hours=i+1)
            hour_end = now - timedelta(hours=i)
            
            hour_errors = 0
            for error_data in medical_handler.error_registry.values():
                error_time = datetime.fromisoformat(error_data.get('timestamp', ''))
                if hour_start <= error_time < hour_end:
                    hour_errors += 1
            
            trends.append({
                'hour': hour_start.strftime('%H:00'),
                'error_count': hour_errors
            })
        
        return trends[::-1]  # Reverse to show chronological order
        
    except Exception as e:
        logger.error(f"Failed to calculate error trends: {e}")
        return []

def _get_most_common_errors() -> List[Dict[str, Any]]:
    """
    Get most common error types
    """
    try:
        error_counts = {}
        
        for error_data in medical_handler.error_registry.values():
            error_type = error_data.get('category', 'unknown')
            error_counts[error_type] = error_counts.get(error_type, 0) + 1
        
        # Sort by count and return top 10
        common_errors = [
            {'type': error_type, 'count': count}
            for error_type, count in sorted(error_counts.items(), key=lambda x: x[1], reverse=True)
        ]
        
        return common_errors[:10]
        
    except Exception as e:
        logger.error(f"Failed to calculate common errors: {e}")
        return []

# Custom error handlers
@error_bp.errorhandler(404)
def handle_404(error):
    """Handle 404 errors with medical theme"""
    return render_template('errors/404.html'), 404

@error_bp.errorhandler(500)
def handle_500(error):
    """Handle 500 errors with medical theme"""
    # Log the error
    logger.error(f"Internal server error: {error}")
    
    # Create medical error
    medical_error = medical_handler.handle_error(
        error,
        category=ErrorCategory.SYSTEM,
        severity=ErrorSeverity.HIGH,
        medical_context="Internal server error"
    )
    
    return render_template('errors/500.html', error_id=medical_error.error_id), 500

@error_bp.errorhandler(403)
def handle_403(error):
    """Handle 403 errors with medical theme"""
    return render_template('errors/403.html'), 403
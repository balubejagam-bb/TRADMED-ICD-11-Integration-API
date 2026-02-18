"""
Audit Trail API Routes
Provides REST endpoints for accessing and managing audit trails
"""

from flask import Blueprint, request, jsonify, current_app, make_response
from flask_login import login_required, current_user
from app.utils.audit_trail import get_audit_manager, AuditEventType
from datetime import datetime
import logging

logger = logging.getLogger(__name__)

audit_bp = Blueprint('audit', __name__)

@audit_bp.route('/trail', methods=['GET'])
@login_required
def get_audit_trail():
    """Get audit trail with filters"""
    try:
        audit_manager = get_audit_manager()
        if not audit_manager:
            return jsonify({'error': 'Audit system not initialized'}), 500
        
        # Get query parameters
        limit = int(request.args.get('limit', 50))
        offset = int(request.args.get('offset', 0))
        event_type = request.args.get('event_type')
        user_id = request.args.get('user_id', type=int)
        start_date = request.args.get('start_date')
        end_date = request.args.get('end_date')
        
        # Convert event_type string to enum
        event_type_enum = None
        if event_type:
            try:
                event_type_enum = AuditEventType(event_type)
            except ValueError:
                return jsonify({'error': f'Invalid event type: {event_type}'}), 400
        
        # Get audit entries
        entries = audit_manager.get_audit_trail(
            limit=limit,
            offset=offset,
            event_type=event_type_enum,
            user_id=user_id,
            start_date=start_date,
            end_date=end_date
        )
        
        # Clean up entries for display (remove sensitive data for non-admin users)
        if current_user.role != 'admin':
            for entry in entries:
                entry.pop('ip_address', None)
                entry.pop('checksum', None)
        
        return jsonify({
            'entries': entries,
            'total': len(entries),
            'offset': offset,
            'limit': limit,
            'filters': {
                'event_type': event_type,
                'user_id': user_id,
                'start_date': start_date,
                'end_date': end_date
            }
        })
        
    except Exception as e:
        logger.error(f"❌ Failed to get audit trail: {e}")
        return jsonify({'error': str(e)}), 500

@audit_bp.route('/mapping/<int:mapping_id>', methods=['GET'])
@audit_bp.route('/term/<int:term_id>', methods=['GET'])
@audit_bp.route('/session/<session_id>', methods=['GET'])
@login_required
def get_mapping_audit_chain(mapping_id=None, term_id=None, session_id=None):
    """Get complete audit chain for a specific mapping, term, or session"""
    try:
        audit_manager = get_audit_manager()
        if not audit_manager:
            return jsonify({'error': 'Audit system not initialized'}), 500
        
        # Get audit chain
        chain = audit_manager.get_mapping_audit_chain(
            mapping_id=mapping_id,
            tradmed_term_id=term_id,
            session_id=session_id
        )
        
        if not chain:
            return jsonify({
                'chain': [],
                'message': 'No audit entries found for the specified criteria'
            })
        
        # Process chain for display
        processed_chain = []
        for entry in chain:
            processed_entry = entry.copy()
            
            # Clean up sensitive data for non-admin users
            if current_user.role != 'admin':
                processed_entry.pop('ip_address', None)
                processed_entry.pop('checksum', None)
            
            # Add display-friendly information
            processed_entry['display_info'] = {
                'event_title': _get_event_title(entry),
                'event_description': _get_event_description(entry),
                'confidence_display': f"{(entry.get('confidence_score', 0.0) * 100):.1f}%" if entry.get('confidence_score') else None,
                'timestamp_display': _format_timestamp(entry.get('timestamp'))
            }
            
            processed_chain.append(processed_entry)
        
        # Calculate chain statistics
        chain_stats = {
            'total_events': len(chain),
            'event_types': list(set([entry.get('event_type') for entry in chain])),
            'duration': _calculate_chain_duration(chain),
            'ai_steps': sum(1 for entry in chain if entry.get('ai_reasoning_steps')),
            'alternatives_considered': sum(len(entry.get('alternatives_considered', [])) for entry in chain)
        }
        
        return jsonify({
            'chain': processed_chain,
            'statistics': chain_stats,
            'metadata': {
                'mapping_id': mapping_id,
                'term_id': term_id,
                'session_id': session_id
            }
        })
        
    except Exception as e:
        logger.error(f"❌ Failed to get audit chain: {e}")
        return jsonify({'error': str(e)}), 500

@audit_bp.route('/reasoning/<entry_id>', methods=['GET'])
@login_required
def get_ai_reasoning_details(entry_id):
    """Get detailed AI reasoning for a specific audit entry"""
    try:
        audit_manager = get_audit_manager()
        if not audit_manager:
            return jsonify({'error': 'Audit system not initialized'}), 500
        
        # Find the specific entry
        entries = audit_manager.get_audit_trail(limit=1000)  # Search in recent entries
        target_entry = None
        
        for entry in entries:
            if entry.get('id') == entry_id:
                target_entry = entry
                break
        
        if not target_entry:
            return jsonify({'error': 'Audit entry not found'}), 404
        
        # Extract AI reasoning information
        reasoning_info = {
            'entry_id': entry_id,
            'ai_model': target_entry.get('ai_model'),
            'reasoning_steps': target_entry.get('ai_reasoning_steps', []),
            'alternatives_considered': target_entry.get('alternatives_considered', []),
            'final_decision': target_entry.get('final_decision'),
            'confidence_score': target_entry.get('confidence_score'),
            'decision_source': target_entry.get('decision_source'),
            'timestamp': target_entry.get('timestamp')
        }
        
        # Add summary statistics
        reasoning_steps = reasoning_info['reasoning_steps']
        alternatives = reasoning_info['alternatives_considered']
        
        reasoning_info['summary'] = {
            'total_steps': len(reasoning_steps),
            'average_step_confidence': sum(step.get('confidence', 0.0) for step in reasoning_steps) / len(reasoning_steps) if reasoning_steps else 0.0,
            'total_alternatives': len(alternatives),
            'highest_alternative_confidence': max((alt.get('confidence', 0.0) for alt in alternatives), default=0.0),
            'decision_path': [step.get('action', 'unknown') for step in reasoning_steps]
        }
        
        # Format for display
        reasoning_info['display'] = {
            'formatted_steps': [_format_reasoning_step(step) for step in reasoning_steps],
            'formatted_alternatives': [_format_alternative(alt) for alt in alternatives],
            'confidence_breakdown': _calculate_confidence_breakdown(reasoning_info),
            'decision_timeline': _create_decision_timeline(reasoning_steps)
        }
        
        return jsonify(reasoning_info)
        
    except Exception as e:
        logger.error(f"❌ Failed to get AI reasoning details: {e}")
        return jsonify({'error': str(e)}), 500

@audit_bp.route('/export', methods=['GET'])
@login_required
def export_audit_trail():
    """Export audit trail data"""
    try:
        # Check permissions
        if current_user.role not in ['admin', 'expert']:
            return jsonify({'error': 'Insufficient permissions'}), 403
        
        audit_manager = get_audit_manager()
        if not audit_manager:
            return jsonify({'error': 'Audit system not initialized'}), 500
        
        # Get export parameters
        format_type = request.args.get('format', 'json').lower()
        start_date = request.args.get('start_date')
        end_date = request.args.get('end_date')
        
        if format_type not in ['json', 'csv']:
            return jsonify({'error': 'Unsupported format. Use json or csv'}), 400
        
        # Export data
        exported_data = audit_manager.export_audit_trail(
            format=format_type,
            start_date=start_date,
            end_date=end_date
        )
        
        if not exported_data:
            return jsonify({'error': 'No data to export'}), 404
        
        # Create response with appropriate content type
        if format_type == 'json':
            response = make_response(exported_data)
            response.headers['Content-Type'] = 'application/json'
            response.headers['Content-Disposition'] = f'attachment; filename=audit_trail_{datetime.now().strftime("%Y%m%d_%H%M%S")}.json'
        else:  # csv
            response = make_response(exported_data)
            response.headers['Content-Type'] = 'text/csv'
            response.headers['Content-Disposition'] = f'attachment; filename=audit_trail_{datetime.now().strftime("%Y%m%d_%H%M%S")}.csv'
        
        return response
        
    except Exception as e:
        logger.error(f"❌ Failed to export audit trail: {e}")
        return jsonify({'error': str(e)}), 500

@audit_bp.route('/integrity', methods=['GET'])
@login_required
def verify_audit_integrity():
    """Verify audit trail integrity (admin only)"""
    try:
        if current_user.role != 'admin':
            return jsonify({'error': 'Admin access required'}), 403
        
        audit_manager = get_audit_manager()
        if not audit_manager:
            return jsonify({'error': 'Audit system not initialized'}), 500
        
        # Verify integrity
        integrity_report = audit_manager.verify_audit_integrity()
        
        return jsonify({
            'integrity_report': integrity_report,
            'verified_at': datetime.utcnow().isoformat(),
            'verified_by': current_user.username
        })
        
    except Exception as e:
        logger.error(f"❌ Failed to verify audit integrity: {e}")
        return jsonify({'error': str(e)}), 500

@audit_bp.route('/statistics', methods=['GET'])
@login_required
def get_audit_statistics():
    """Get audit trail statistics"""
    try:
        audit_manager = get_audit_manager()
        if not audit_manager:
            return jsonify({'error': 'Audit system not initialized'}), 500
        
        # Get recent entries for statistics
        recent_entries = audit_manager.get_audit_trail(limit=1000)
        
        # Calculate statistics
        stats = {
            'total_entries': len(recent_entries),
            'event_type_distribution': {},
            'user_activity': {},
            'daily_activity': {},
            'confidence_distribution': {
                'high': 0,    # > 0.8
                'medium': 0,  # 0.5 - 0.8
                'low': 0      # < 0.5
            },
            'ai_model_usage': {},
            'decision_sources': {}
        }
        
        for entry in recent_entries:
            # Event type distribution
            event_type = entry.get('event_type', 'unknown')
            stats['event_type_distribution'][event_type] = stats['event_type_distribution'].get(event_type, 0) + 1
            
            # User activity
            user_id = entry.get('user_id')
            if user_id:
                stats['user_activity'][str(user_id)] = stats['user_activity'].get(str(user_id), 0) + 1
            
            # Daily activity
            timestamp = entry.get('timestamp', '')
            date_key = timestamp[:10] if timestamp else 'unknown'
            stats['daily_activity'][date_key] = stats['daily_activity'].get(date_key, 0) + 1
            
            # Confidence distribution
            confidence = entry.get('confidence_score', 0.0)
            if confidence > 0.8:
                stats['confidence_distribution']['high'] += 1
            elif confidence >= 0.5:
                stats['confidence_distribution']['medium'] += 1
            else:
                stats['confidence_distribution']['low'] += 1
            
            # AI model usage
            ai_model = entry.get('ai_model')
            if ai_model:
                stats['ai_model_usage'][ai_model] = stats['ai_model_usage'].get(ai_model, 0) + 1
            
            # Decision sources
            decision_source = entry.get('decision_source')
            if decision_source:
                stats['decision_sources'][decision_source] = stats['decision_sources'].get(decision_source, 0) + 1
        
        return jsonify({
            'statistics': stats,
            'generated_at': datetime.utcnow().isoformat()
        })
        
    except Exception as e:
        logger.error(f"❌ Failed to get audit statistics: {e}")
        return jsonify({'error': str(e)}), 500

# Helper functions

def _get_event_title(entry):
    """Get display title for audit event"""
    event_type = entry.get('event_type', 'unknown')
    
    titles = {
        'mapping_created': 'Mapping Created',
        'ai_suggestion': 'AI Analysis',
        'user_decision': 'User Decision',
        'expert_review': 'Expert Review',
        'system_action': 'System Action'
    }
    
    return titles.get(event_type, event_type.replace('_', ' ').title())

def _get_event_description(entry):
    """Get display description for audit event"""
    event_type = entry.get('event_type')
    
    if event_type == 'mapping_created':
        tradmed = entry.get('tradmed_term_name', 'Unknown')
        icd11 = entry.get('icd11_code', 'Unknown')
        return f"Mapped {tradmed} to {icd11}"
    
    elif event_type == 'ai_suggestion':
        steps = len(entry.get('ai_reasoning_steps', []))
        alternatives = len(entry.get('alternatives_considered', []))
        return f"AI analysis with {steps} reasoning steps, {alternatives} alternatives considered"
    
    elif event_type == 'user_decision':
        decision = entry.get('final_decision', 'Unknown decision')
        return f"User decision: {decision}"
    
    else:
        return entry.get('final_decision', 'No description available')

def _format_timestamp(timestamp_str):
    """Format timestamp for display"""
    if not timestamp_str:
        return 'Unknown time'
    
    try:
        dt = datetime.fromisoformat(timestamp_str.replace('Z', '+00:00'))
        return dt.strftime('%Y-%m-%d %H:%M:%S UTC')
    except:
        return timestamp_str

def _calculate_chain_duration(chain):
    """Calculate duration of audit chain"""
    if len(chain) < 2:
        return None
    
    try:
        first_timestamp = datetime.fromisoformat(chain[0]['timestamp'].replace('Z', '+00:00'))
        last_timestamp = datetime.fromisoformat(chain[-1]['timestamp'].replace('Z', '+00:00'))
        duration = last_timestamp - first_timestamp
        return str(duration)
    except:
        return None

def _format_reasoning_step(step):
    """Format reasoning step for display"""
    return {
        'step_number': step.get('step_number', 0),
        'action_display': step.get('action', '').replace('_', ' ').title(),
        'confidence_display': f"{(step.get('confidence', 0.0) * 100):.1f}%",
        'reasoning': step.get('reasoning', ''),
        'timestamp_display': _format_timestamp(step.get('timestamp'))
    }

def _format_alternative(alternative):
    """Format alternative mapping for display"""
    return {
        'icd_code': alternative.get('icd_code', ''),
        'term_name': alternative.get('term_name', ''),
        'confidence_display': f"{(alternative.get('confidence', 0.0) * 100):.1f}%",
        'reasoning': alternative.get('reasoning', ''),
        'source_display': alternative.get('source', '').replace('_', ' ').title()
    }

def _calculate_confidence_breakdown(reasoning_info):
    """Calculate confidence breakdown"""
    steps = reasoning_info.get('reasoning_steps', [])
    alternatives = reasoning_info.get('alternatives_considered', [])
    
    return {
        'final_confidence': f"{(reasoning_info.get('confidence_score', 0.0) * 100):.1f}%",
        'step_confidences': [f"{(step.get('confidence', 0.0) * 100):.1f}%" for step in steps],
        'alternative_range': {
            'highest': f"{max((alt.get('confidence', 0.0) for alt in alternatives), default=0.0) * 100:.1f}%",
            'lowest': f"{min((alt.get('confidence', 0.0) for alt in alternatives), default=0.0) * 100:.1f}%"
        } if alternatives else None
    }

def _create_decision_timeline(reasoning_steps):
    """Create decision timeline"""
    timeline = []
    for i, step in enumerate(reasoning_steps):
        timeline.append({
            'step': i + 1,
            'action': step.get('action', '').replace('_', ' ').title(),
            'timestamp': _format_timestamp(step.get('timestamp')),
            'confidence': f"{(step.get('confidence', 0.0) * 100):.1f}%"
        })
    return timeline
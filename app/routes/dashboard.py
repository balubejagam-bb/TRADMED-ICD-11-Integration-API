from flask import Blueprint, render_template, request, jsonify, flash, redirect, url_for
from flask_login import login_required, current_user
from app.database import db
from app.models import User, Mapping, Notification, ChatSession, ChatMessage, TradmedTerm, ICD11Term
from datetime import datetime, timedelta
import json

dashboard_bp = Blueprint('dashboard', __name__)

@dashboard_bp.route('/')
@login_required
def index():
    # Get user statistics
    total_mappings = Mapping.query.filter_by(user_id=current_user.id).count()
    recent_mappings = Mapping.query.filter_by(user_id=current_user.id)\
        .order_by(Mapping.created_at.desc()).limit(5).all()
    
    # Get unread notifications
    unread_notifications = Notification.query.filter_by(
        user_id=current_user.id, 
        is_read=False
    ).order_by(Notification.created_at.desc()).limit(5).all()
    
    # Get recent chat sessions
    recent_chats = ChatSession.query.filter_by(user_id=current_user.id)\
        .order_by(ChatSession.last_activity.desc()).limit(3).all()
    
    # Get mapping statistics for charts
    mapping_stats_raw = db.session.query(
        db.func.date(Mapping.created_at).label('date'),
        db.func.count(Mapping.id).label('count')
    ).filter_by(user_id=current_user.id)\
    .group_by(db.func.date(Mapping.created_at))\
    .order_by(db.func.date(Mapping.created_at).desc())\
    .limit(30).all()
    
    # Convert Row objects to dictionaries for JSON serialization
    mapping_stats = [
        {
            'date': str(row.date) if row.date else None,
            'count': row.count
        }
        for row in mapping_stats_raw
    ]
    
    return render_template('dashboard/index.html',
                         total_mappings=total_mappings,
                         recent_mappings=recent_mappings,
                         unread_notifications=unread_notifications,
                         recent_chats=recent_chats,
                         mapping_stats=mapping_stats)

@dashboard_bp.route('/profile')
@login_required
def profile():
    return render_template('dashboard/profile.html')

@dashboard_bp.route('/profile', methods=['POST'])
@login_required
def update_profile():
    user = current_user
    
    user.first_name = request.form.get('first_name', user.first_name)
    user.last_name = request.form.get('last_name', user.last_name)
    user.email = request.form.get('email', user.email)
    user.phone = request.form.get('phone', user.phone)
    user.specialization = request.form.get('specialization', user.specialization)
    user.institution = request.form.get('institution', user.institution)
    
    try:
        db.session.commit()
        flash('Profile updated successfully!', 'success')
    except Exception as e:
        db.session.rollback()
        flash('Failed to update profile.', 'error')
    
    return redirect(url_for('dashboard.profile'))

@dashboard_bp.route('/notifications')
@login_required
def notifications():
    page = request.args.get('page', 1, type=int)
    notifications = Notification.query.filter_by(user_id=current_user.id)\
        .order_by(Notification.created_at.desc())\
        .paginate(page=page, per_page=20, error_out=False)
    
    return render_template('dashboard/notifications.html', notifications=notifications)

@dashboard_bp.route('/notifications/mark_read/<int:notification_id>')
@login_required
def mark_notification_read(notification_id):
    notification = Notification.query.filter_by(
        id=notification_id, 
        user_id=current_user.id
    ).first()
    
    if notification:
        notification.is_read = True
        notification.read_at = datetime.utcnow()
        db.session.commit()
        return jsonify({'success': True})
    
    return jsonify({'success': False}), 404

@dashboard_bp.route('/notifications/mark_all_read')
@login_required
def mark_all_notifications_read():
    Notification.query.filter_by(user_id=current_user.id, is_read=False)\
        .update({'is_read': True, 'read_at': datetime.utcnow()})
    db.session.commit()
    return jsonify({'success': True})

@dashboard_bp.route('/chat')
@login_required
def chat():
    sessions = ChatSession.query.filter_by(user_id=current_user.id)\
        .order_by(ChatSession.last_activity.desc()).all()
    return render_template('dashboard/chat.html', sessions=sessions)

@dashboard_bp.route('/chat/<int:session_id>')
@login_required
def chat_session(session_id):
    session = ChatSession.query.filter_by(
        id=session_id, 
        user_id=current_user.id
    ).first_or_404()
    
    messages = session.messages.order_by(ChatMessage.timestamp.asc()).all()
    return render_template('dashboard/chat_session.html', 
                         session=session, 
                         messages=messages)

@dashboard_bp.route('/mappings')
@login_required
def mappings():
    page = request.args.get('page', 1, type=int)
    mappings = Mapping.query.filter_by(user_id=current_user.id)\
        .order_by(Mapping.created_at.desc())\
        .paginate(page=page, per_page=20, error_out=False)
    
    return render_template('dashboard/mappings.html', mappings=mappings)

@dashboard_bp.route('/analytics')
@login_required
def analytics():
    """Enhanced analytics dashboard with comprehensive statistics"""
    from datetime import datetime, timedelta
    
    # Get mapping analytics
    total_mappings = Mapping.query.filter_by(user_id=current_user.id).count()
    
    # Verified mappings
    verified_mappings = Mapping.query.filter_by(
        user_id=current_user.id,
        is_verified=True
    ).count()
    
    verification_rate = (verified_mappings / total_mappings * 100) if total_mappings > 0 else 0
    
    # Average confidence
    avg_confidence_result = db.session.query(
        db.func.avg(Mapping.confidence_score)
    ).filter_by(user_id=current_user.id).scalar()
    avg_confidence = avg_confidence_result if avg_confidence_result else 0
    
    # Weekly mappings (last 7 days)
    week_ago = datetime.now() - timedelta(days=7)
    weekly_mappings = Mapping.query.filter(
        Mapping.user_id == current_user.id,
        Mapping.created_at >= week_ago
    ).count()
    
    # Month-over-month growth
    month_ago = datetime.now() - timedelta(days=30)
    two_months_ago = datetime.now() - timedelta(days=60)
    
    current_month_count = Mapping.query.filter(
        Mapping.user_id == current_user.id,
        Mapping.created_at >= month_ago
    ).count()
    
    previous_month_count = Mapping.query.filter(
        Mapping.user_id == current_user.id,
        Mapping.created_at >= two_months_ago,
        Mapping.created_at < month_ago
    ).count()
    
    mapping_growth = 0
    if previous_month_count > 0:
        mapping_growth = ((current_month_count - previous_month_count) / previous_month_count) * 100
    
    # Mappings by type counts
    direct_count = Mapping.query.filter_by(
        user_id=current_user.id,
        mapping_type='direct'
    ).count()
    
    indirect_count = Mapping.query.filter_by(
        user_id=current_user.id,
        mapping_type='symptomatic'
    ).count()
    
    direct_percentage = (direct_count / total_mappings * 100) if total_mappings > 0 else 0
    indirect_percentage = (indirect_count / total_mappings * 100) if total_mappings > 0 else 0
    
    # Confidence level counts
    high_confidence_count = Mapping.query.filter(
        Mapping.user_id == current_user.id,
        Mapping.confidence_score >= 0.9
    ).count()
    
    medium_confidence_count = Mapping.query.filter(
        Mapping.user_id == current_user.id,
        Mapping.confidence_score >= 0.7,
        Mapping.confidence_score < 0.9
    ).count()
    
    low_confidence_count = Mapping.query.filter(
        Mapping.user_id == current_user.id,
        Mapping.confidence_score < 0.7
    ).count()
    
    high_confidence_percentage = (high_confidence_count / total_mappings * 100) if total_mappings > 0 else 0
    medium_confidence_percentage = (medium_confidence_count / total_mappings * 100) if total_mappings > 0 else 0
    low_confidence_percentage = (low_confidence_count / total_mappings * 100) if total_mappings > 0 else 0
    
    # Create stats object
    stats = {
        'total_mappings': total_mappings,
        'verified_mappings': verified_mappings,
        'verification_rate': round(verification_rate, 1),
        'avg_confidence': avg_confidence,
        'weekly_mappings': weekly_mappings,
        'mapping_growth': round(mapping_growth, 1),
        'direct_count': direct_count,
        'indirect_count': indirect_count,
        'direct_percentage': round(direct_percentage, 1),
        'indirect_percentage': round(indirect_percentage, 1),
        'high_confidence_count': high_confidence_count,
        'medium_confidence_count': medium_confidence_count,
        'low_confidence_count': low_confidence_count,
        'high_confidence_percentage': round(high_confidence_percentage, 1),
        'medium_confidence_percentage': round(medium_confidence_percentage, 1),
        'low_confidence_percentage': round(low_confidence_percentage, 1)
    }
    
    # Mappings by type for charts
    mappings_by_type_raw = db.session.query(
        Mapping.mapping_type,
        db.func.count(Mapping.id).label('count')
    ).filter_by(user_id=current_user.id)\
    .group_by(Mapping.mapping_type).all()
    
    mappings_by_type = [
        {'type': row.mapping_type, 'count': row.count}
        for row in mappings_by_type_raw
    ]
    
    # Mappings by confidence score ranges
    confidence_ranges_raw = db.session.query(
        db.case(
            (Mapping.confidence_score >= 0.9, 'High (90-100%)'),
            (Mapping.confidence_score >= 0.7, 'Medium (70-89%)'),
            (Mapping.confidence_score >= 0.5, 'Low (50-69%)'),
            else_='Very Low (<50%)'
        ).label('range'),
        db.func.count(Mapping.id).label('count')
    ).filter_by(user_id=current_user.id)\
    .group_by('range').all()
    
    confidence_ranges = [
        {'range': row.range, 'count': row.count}
        for row in confidence_ranges_raw
    ]
    
    # Monthly mapping trends
    monthly_trends_raw = db.session.query(
        db.func.strftime('%Y-%m', Mapping.created_at).label('month'),
        db.func.count(Mapping.id).label('count')
    ).filter_by(user_id=current_user.id)\
    .group_by('month')\
    .order_by('month').all()
    
    monthly_trends = [
        {'month': row.month, 'count': row.count}
        for row in monthly_trends_raw
    ]
    
    # User growth (daily) for the last 30 days - used by growth chart
    user_growth_raw = db.session.query(
        db.func.date(Mapping.created_at).label('date'),
        db.func.count(Mapping.id).label('count')
    ).filter(
        Mapping.user_id == current_user.id,
        Mapping.created_at >= datetime.now() - timedelta(days=30)
    ).group_by(db.func.date(Mapping.created_at))\
    .order_by(db.func.date(Mapping.created_at)).all()

    user_growth = [
        {'date': str(row.date) if row.date else None, 'count': int(row.count)}
        for row in user_growth_raw
    ]

    # Confidence distribution expected by template (rename to match template variable)
    confidence_distribution = confidence_ranges

    # System usage (TRADMED system counts)
    system_usage_raw = db.session.query(
        TradmedTerm.system.label('system'),
        db.func.count(Mapping.id).label('count')
    ).join(TradmedTerm, TradmedTerm.id == Mapping.tradmed_term_id)\
    .filter(Mapping.user_id == current_user.id)\
    .group_by(TradmedTerm.system).all()

    system_usage = [
        {'system': row.system or 'Unknown', 'count': int(row.count)}
        for row in system_usage_raw
    ]

    # Top ICD-11 codes for this user
    top_icd_raw = db.session.query(
        ICD11Term.icd_code,
        ICD11Term.term_name,
        db.func.count(Mapping.id).label('mapping_count')
    ).join(ICD11Term, ICD11Term.id == Mapping.icd11_term_id)\
    .filter(Mapping.user_id == current_user.id)\
    .group_by(ICD11Term.id)\
    .order_by(db.func.count(Mapping.id).desc())\
    .limit(10).all()

    top_icd_codes = [
        {'icd_code': row.icd_code, 'term_name': row.term_name, 'mapping_count': int(row.mapping_count)}
        for row in top_icd_raw
    ]

    # Recent activities (map recent mappings to activity items)
    recent_mappings = Mapping.query.filter_by(user_id=current_user.id)\
        .order_by(Mapping.created_at.desc()).limit(5).all()

    recent_activities = []
    for m in recent_mappings:
        recent_activities.append({
            'title': f'Mapping #{m.id} created',
            'description': f"{m.tradmed_term.term_name} → {m.icd11_term.icd_code}",
            'timestamp': m.created_at,
            'badge_class': 'primary' if m.is_verified else 'secondary',
            'type': 'Verified' if m.is_verified else 'Pending'
        })

    return render_template('dashboard/analytics.html',
                         stats=stats,
                         total_mappings=total_mappings,
                         mappings_by_type=mappings_by_type,
                         confidence_ranges=confidence_ranges,
                         confidence_distribution=confidence_distribution,
                         monthly_trends=monthly_trends,
                         user_growth=user_growth,
                         system_usage=system_usage,
                         top_icd_codes=top_icd_codes,
                         recent_activities=recent_activities)

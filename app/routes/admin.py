from flask import Blueprint, render_template, request, jsonify, flash, redirect, url_for
from flask_login import login_required, current_user
from app.database import db
from app.models import User, Mapping, Notification, SystemLog, TradmedTerm, ICD11Term
from datetime import datetime, timedelta
from functools import wraps

admin_bp = Blueprint('admin', __name__)

def admin_required(f):
    @wraps(f)
    def decorated_function(*args, **kwargs):
        # If user is not authenticated, send them to the login page
        if not current_user.is_authenticated:
            return redirect(url_for('auth.login'))

        # If authenticated but not an admin, show an error and redirect to dashboard
        if current_user.role != 'admin':
            flash('Admin access required.', 'error')
            return redirect(url_for('dashboard.index'))
        return f(*args, **kwargs)
    return decorated_function

@admin_bp.route('/')
@login_required
@admin_required
def index():
    # Get system statistics
    total_users = User.query.count()
    total_mappings = Mapping.query.count()
    total_notifications = Notification.query.count()
    total_tradmed_terms = TradmedTerm.query.count()
    total_icd11_terms = ICD11Term.query.count()
    
    # Recent activity
    recent_users = User.query.order_by(User.created_at.desc()).limit(5).all()
    recent_mappings = Mapping.query.order_by(Mapping.created_at.desc()).limit(5).all()
    recent_logs = SystemLog.query.order_by(SystemLog.timestamp.desc()).limit(10).all()
    
    # User statistics by role
    users_by_role = db.session.query(
        User.role,
        db.func.count(User.id).label('count')
    ).group_by(User.role).all()
    # Convert SQLAlchemy Row objects to JSON-serializable dicts
    users_by_role = [
        {"role": row.role, "count": int(row.count)} for row in users_by_role
    ]
    
    # Daily statistics for charts
    daily_users_raw = db.session.query(
        db.func.date(User.created_at).label('date'),
        db.func.count(User.id).label('count')
    ).filter(User.created_at >= datetime.utcnow() - timedelta(days=30))\
    .group_by(db.func.date(User.created_at))\
    .order_by(db.func.date(User.created_at)).all()
    
    # Convert rows - date might be str or date object depending on database
    daily_users = [
        {
            "date": str(row.date) if row.date else None,
            "count": int(row.count)
        } for row in daily_users_raw
    ]
    
    daily_mappings_raw = db.session.query(
        db.func.date(Mapping.created_at).label('date'),
        db.func.count(Mapping.id).label('count')
    ).filter(Mapping.created_at >= datetime.utcnow() - timedelta(days=30))\
    .group_by(db.func.date(Mapping.created_at))\
    .order_by(db.func.date(Mapping.created_at)).all()
    
    daily_mappings = [
        {
            "date": str(row.date) if row.date else None,
            "count": int(row.count)
        } for row in daily_mappings_raw
    ]
    
    return render_template('admin/index.html',
                         total_users=total_users,
                         total_mappings=total_mappings,
                         total_notifications=total_notifications,
                         total_tradmed_terms=total_tradmed_terms,
                         total_icd11_terms=total_icd11_terms,
                         recent_users=recent_users,
                         recent_mappings=recent_mappings,
                         recent_logs=recent_logs,
                         users_by_role=users_by_role,
                         daily_users=daily_users,
                         daily_mappings=daily_mappings)

@admin_bp.route('/users')
@login_required
@admin_required
def users():
    page = request.args.get('page', 1, type=int)
    role_filter = request.args.get('role', '')
    
    query = User.query
    if role_filter:
        query = query.filter_by(role=role_filter)
    
    users = query.order_by(User.created_at.desc())\
        .paginate(page=page, per_page=20, error_out=False)
    
    return render_template('admin/users.html', users=users, role_filter=role_filter)

@admin_bp.route('/users/<int:user_id>/toggle-status')
@login_required
@admin_required
def toggle_user_status(user_id):
    user = User.query.get_or_404(user_id)
    user.is_active = not user.is_active
    
    try:
        db.session.commit()
        
        # Log admin action
        log = SystemLog(
            user_id=current_user.id,
            action=f'toggle_user_status_{"activate" if user.is_active else "deactivate"}',
            details=f'User {user.username} status changed'
        )
        db.session.add(log)
        db.session.commit()
        
        flash(f'User {user.username} {"activated" if user.is_active else "deactivated"} successfully.', 'success')
    except Exception as e:
        db.session.rollback()
        flash('Failed to update user status.', 'error')
    
    return redirect(url_for('admin.users'))

@admin_bp.route('/mappings')
@login_required
@admin_required
def mappings():
    page = request.args.get('page', 1, type=int)
    mappings = Mapping.query.order_by(Mapping.created_at.desc())\
        .paginate(page=page, per_page=20, error_out=False)
    
    return render_template('admin/mappings.html', mappings=mappings)

@admin_bp.route('/mappings/<int:mapping_id>/verify')
@login_required
@admin_required
def verify_mapping(mapping_id):
    mapping = Mapping.query.get_or_404(mapping_id)
    mapping.is_verified = True
    mapping.verified_by = current_user.id
    
    try:
        db.session.commit()
        
        # Create notification for the mapping owner
        notification = Notification(
            user_id=mapping.user_id,
            title='Mapping Verified',
            message=f'Your mapping has been verified by an administrator',
            notification_type='mapping_verified',
            priority='normal'
        )
        db.session.add(notification)
        
        # Log admin action
        log = SystemLog(
            user_id=current_user.id,
            action='verify_mapping',
            details=f'Mapping {mapping_id} verified'
        )
        db.session.add(log)
        db.session.commit()
        
        flash('Mapping verified successfully.', 'success')
    except Exception as e:
        db.session.rollback()
        flash('Failed to verify mapping.', 'error')
    
    return redirect(url_for('admin.mappings'))

@admin_bp.route('/notifications')
@login_required
@admin_required
def notifications():
    page = request.args.get('page', 1, type=int)
    notifications = Notification.query.order_by(Notification.created_at.desc())\
        .paginate(page=page, per_page=20, error_out=False)
    
    return render_template('admin/notifications.html', notifications=notifications)

@admin_bp.route('/notifications/send', methods=['GET', 'POST'])
@login_required
@admin_required
def send_notification():
    if request.method == 'POST':
        title = request.form.get('title')
        message = request.form.get('message')
        notification_type = request.form.get('type', 'system_update')
        priority = request.form.get('priority', 'normal')
        target_users = request.form.get('target_users', 'all')  # all, role, specific
        
        if target_users == 'all':
            users = User.query.filter_by(is_active=True).all()
        elif target_users.startswith('role:'):
            role = target_users.split(':')[1]
            users = User.query.filter_by(role=role, is_active=True).all()
        else:
            # Specific users - would need additional form handling
            users = []
        
        try:
            for user in users:
                notification = Notification(
                    user_id=user.id,
                    title=title,
                    message=message,
                    notification_type=notification_type,
                    priority=priority
                )
                db.session.add(notification)
            
            # Log admin action
            log = SystemLog(
                user_id=current_user.id,
                action='send_notification',
                details=f'Notification sent to {len(users)} users'
            )
            db.session.add(log)
            db.session.commit()
            
            flash(f'Notification sent to {len(users)} users successfully.', 'success')
            return redirect(url_for('admin.notifications'))
        except Exception as e:
            db.session.rollback()
            flash('Failed to send notification.', 'error')
    
    return render_template('admin/send_notification.html')

@admin_bp.route('/logs')
@login_required
@admin_required
def logs():
    page = request.args.get('page', 1, type=int)
    logs = SystemLog.query.order_by(SystemLog.timestamp.desc())\
        .paginate(page=page, per_page=50, error_out=False)
    
    return render_template('admin/logs.html', logs=logs)

@admin_bp.route('/terms/tradmed')
@login_required
@admin_required
def tradmed_terms():
    page = request.args.get('page', 1, type=int)
    terms = TradmedTerm.query.order_by(TradmedTerm.created_at.desc())\
        .paginate(page=page, per_page=20, error_out=False)
    
    return render_template('admin/tradmed_terms.html', terms=terms)

@admin_bp.route('/terms/icd11')
@login_required
@admin_required
def icd11_terms():
    page = request.args.get('page', 1, type=int)
    terms = ICD11Term.query.order_by(ICD11Term.created_at.desc())\
        .paginate(page=page, per_page=20, error_out=False)
    
    return render_template('admin/icd11_terms.html', terms=terms)

@admin_bp.route('/analytics')
@login_required
@admin_required
def analytics():
    # System-wide analytics
    total_users = User.query.count()
    active_users = User.query.filter_by(is_active=True).count()
    total_mappings = Mapping.query.count()
    verified_mappings = Mapping.query.filter_by(is_verified=True).count()
    
    # User growth over time
    user_growth = db.session.query(
        db.func.date(User.created_at).label('date'),
        db.func.count(User.id).label('count')
    ).group_by(db.func.date(User.created_at))\
    .order_by(db.func.date(User.created_at)).all()
    
    # Mapping statistics
    mappings_by_type = db.session.query(
        Mapping.mapping_type,
        db.func.count(Mapping.id).label('count')
    ).group_by(Mapping.mapping_type).all()
    
    # User activity statistics
    active_users_today = User.query.filter(
        User.last_login >= datetime.utcnow().date()
    ).count()
    
    # Convert SQLAlchemy Row objects to JSON-serializable structures for templates
    try:
        user_growth_serialized = [
            {"date": str(row.date) if getattr(row, 'date', None) is not None else None,
             "count": int(row.count)} for row in user_growth
        ]
    except Exception:
        user_growth_serialized = []

    try:
        mappings_by_type_serialized = [
            {"mapping_type": row.mapping_type, "count": int(row.count)} for row in mappings_by_type
        ]
    except Exception:
        mappings_by_type_serialized = []

    return render_template('admin/analytics.html',
                         total_users=total_users,
                         active_users=active_users,
                         total_mappings=total_mappings,
                         verified_mappings=verified_mappings,
                         user_growth=user_growth_serialized,
                         mappings_by_type=mappings_by_type_serialized,
                         active_users_today=active_users_today)

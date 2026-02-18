// Enhanced Medical Professional JavaScript - TRADMED-ICD-11 API
// Medical-grade error handling and professional UI interactions

// Global variables
let socket = null;
let currentUser = null;
let notificationCount = 0;
let errorHandler = null;

// Medical system configuration
const MEDICAL_CONFIG = {
    API_TIMEOUT: 30000,        // 30 seconds for medical operations
    RETRY_ATTEMPTS: 3,         // Retry failed requests 3 times
    ERROR_DISPLAY_DURATION: 8000,  // Show errors for 8 seconds
    SUCCESS_DISPLAY_DURATION: 4000, // Show success for 4 seconds
    AUTO_SAVE_INTERVAL: 30000, // Auto-save every 30 seconds
    SESSION_WARNING_TIME: 300000, // Warn 5 minutes before session expires
};

// Medical Error Handler Class
class MedicalErrorHandler {
    constructor() {
        this.errors = [];
        this.setupGlobalErrorHandling();
    }

    setupGlobalErrorHandling() {
        // Handle unhandled promise rejections
        window.addEventListener('unhandledrejection', (event) => {
            this.handleError(event.reason, 'PROMISE_REJECTION', 'high');
            event.preventDefault();
        });

        // Handle JavaScript errors
        window.addEventListener('error', (event) => {
            this.handleError(event.error, 'JAVASCRIPT_ERROR', 'medium');
        });

        // Handle network errors
        window.addEventListener('offline', () => {
            this.showMedicalAlert(
                'Network Connection Lost',
                'You are now offline. The system will continue to work with cached data.',
                'warning',
                ['Check network connection', 'Work will be saved locally', 'Sync when connection restored']
            );
        });

        window.addEventListener('online', () => {
            this.showMedicalAlert(
                'Network Connection Restored',
                'You are back online. Syncing any pending changes.',
                'success',
                ['All changes will be synchronized', 'System fully operational']
            );
        });
    }

    handleError(error, category = 'UNKNOWN', severity = 'medium', medicalContext = null) {
        const errorId = this.generateErrorId();
        const timestamp = new Date().toISOString();
        
        const medicalError = {
            id: errorId,
            timestamp: timestamp,
            category: category,
            severity: severity,
            message: error?.message || String(error),
            stack: error?.stack || 'No stack trace available',
            medicalContext: medicalContext,
            userAgent: navigator.userAgent,
            url: window.location.href
        };

        this.errors.push(medicalError);
        this.logError(medicalError);
        
        // Show user-friendly error message
        this.showUserErrorMessage(medicalError);
        
        // Send to server for monitoring
        this.reportErrorToServer(medicalError);
        
        return errorId;
    }

    generateErrorId() {
        return `MED_${Date.now()}_${Math.random().toString(36).substr(2, 9)}`;
    }

    logError(error) {
        console.group(`🏥 Medical System Error [${error.severity.toUpperCase()}]`);
        console.error('Error ID:', error.id);
        console.error('Category:', error.category);
        console.error('Message:', error.message);
        console.error('Medical Context:', error.medicalContext);
        console.error('Timestamp:', error.timestamp);
        if (error.stack) {
            console.error('Stack Trace:', error.stack);
        }
        console.groupEnd();
    }

    showUserErrorMessage(error) {
        const messages = this.getMedicalErrorMessages();
        const errorInfo = messages[error.category] || messages.DEFAULT;
        
        this.showMedicalAlert(
            errorInfo.title,
            errorInfo.message,
            this.getSeverityClass(error.severity),
            errorInfo.actions,
            error.id
        );
    }

    getMedicalErrorMessages() {
        return {
            'API_ERROR': {
                title: '🏥 Medical Service Unavailable',
                message: 'A medical service is temporarily unavailable. Your data is safe and other functions remain operational.',
                actions: ['Try again in a few moments', 'Check network connection', 'Contact medical IT if persistent']
            },
            'VALIDATION_ERROR': {
                title: '📋 Medical Data Validation Error',
                message: 'Please check the medical information entered. Some fields may need correction.',
                actions: ['Review all required fields', 'Check medical terminology', 'Use standard formats']
            },
            'NETWORK_ERROR': {
                title: '🌐 Network Connection Issue',
                message: 'Network connection lost. Working offline with cached data until connection is restored.',
                actions: ['Check network connection', 'Changes will be saved locally', 'Will sync when online']
            },
            'SESSION_EXPIRED': {
                title: '🔒 Medical Session Expired',
                message: 'Your medical session has expired for security. Please log in again.',
                actions: ['Save any unsaved work', 'Log in again', 'Contact IT if issues persist']
            },
            'PERMISSION_ERROR': {
                title: '🚫 Access Permission Required',
                message: 'You do not have permission to access this medical function.',
                actions: ['Contact your administrator', 'Verify your medical credentials', 'Check role permissions']
            },
            'DEFAULT': {
                title: '⚠️ Medical System Notice',
                message: 'An unexpected situation occurred. The system is working to resolve this automatically.',
                actions: ['Try the operation again', 'Contact medical support if needed', 'Your data remains secure']
            }
        };
    }

    getSeverityClass(severity) {
        const classes = {
            'low': 'info',
            'medium': 'warning', 
            'high': 'danger',
            'critical': 'danger'
        };
        return classes[severity] || 'warning';
    }

    showMedicalAlert(title, message, type = 'info', actions = [], errorId = null) {
        const alertContainer = this.getAlertContainer();
        
        const alert = document.createElement('div');
        alert.className = `alert alert-${type} alert-dismissible fade show medical-alert`;
        alert.setAttribute('role', 'alert');
        
        let actionsHtml = '';
        if (actions.length > 0) {
            actionsHtml = `
                <div class="mt-2">
                    <small><strong>Suggested Actions:</strong></small>
                    <ul class="mb-0 mt-1">
                        ${actions.map(action => `<li><small>${action}</small></li>`).join('')}
                    </ul>
                </div>
            `;
        }
        
        let errorIdHtml = '';
        if (errorId) {
            errorIdHtml = `<div class="mt-2"><small class="text-muted">Error ID: ${errorId}</small></div>`;
        }
        
        alert.innerHTML = `
            <div class="d-flex align-items-start">
                <div class="me-3">
                    ${this.getAlertIcon(type)}
                </div>
                <div class="flex-grow-1">
                    <h6 class="alert-heading mb-2">${title}</h6>
                    <p class="mb-0">${message}</p>
                    ${actionsHtml}
                    ${errorIdHtml}
                </div>
                <button type="button" class="btn-close" data-bs-dismiss="alert" aria-label="Close"></button>
            </div>
        `;
        
        alertContainer.appendChild(alert);
        
        // Auto-remove after configured time
        const duration = type === 'danger' ? MEDICAL_CONFIG.ERROR_DISPLAY_DURATION : MEDICAL_CONFIG.SUCCESS_DISPLAY_DURATION;
        setTimeout(() => {
            if (alert.parentNode) {
                const bsAlert = new bootstrap.Alert(alert);
                bsAlert.close();
            }
        }, duration);
    }

    getAlertIcon(type) {
        const icons = {
            'success': '<i class="fas fa-check-circle fa-lg text-success"></i>',
            'info': '<i class="fas fa-info-circle fa-lg text-info"></i>',
            'warning': '<i class="fas fa-exclamation-triangle fa-lg text-warning"></i>',
            'danger': '<i class="fas fa-exclamation-circle fa-lg text-danger"></i>'
        };
        return icons[type] || icons.info;
    }

    getAlertContainer() {
        let container = document.getElementById('medical-alerts');
        if (!container) {
            container = document.createElement('div');
            container.id = 'medical-alerts';
            container.className = 'position-fixed top-0 start-50 translate-middle-x mt-3';
            container.style.zIndex = '9999';
            container.style.maxWidth = '600px';
            container.style.width = '90%';
            document.body.appendChild(container);
        }
        return container;
    }

    async reportErrorToServer(error) {
        try {
            // Prefer navigator.sendBeacon for reliability during unloads and when network is flaky
            const payload = JSON.stringify(error);
            if (navigator && typeof navigator.sendBeacon === 'function') {
                try {
                    const blob = new Blob([payload], { type: 'application/json' });
                    const ok = navigator.sendBeacon('/api/errors/report', blob);
                    if (ok) return;
                } catch (beaconErr) {
                    // Fall back to fetch below
                }
            }

            // Best-effort fetch; swallow any errors silently to avoid cascading client-side failures
            fetch('/api/errors/report', {
                method: 'POST',
                headers: { 'Content-Type': 'application/json' },
                body: payload,
                credentials: 'same-origin'
            }).catch(() => {
                // Intentionally silent: we don't want error reporting failure to surface to the user
            });
        } catch (reportError) {
            // Silently ignore any unexpected failures here
        }
    }
}

// Enhanced API Request Handler
class MedicalAPIHandler {
    constructor(errorHandler) {
        this.errorHandler = errorHandler;
        this.pendingRequests = new Map();
    }

    async request(url, options = {}) {
        const requestId = this.generateRequestId();
        const controller = new AbortController();
        
        const defaultOptions = {
            headers: {
                'Content-Type': 'application/json',
                'Accept': 'application/json',
                'X-Requested-With': 'XMLHttpRequest',
                'X-Medical-Request-ID': requestId
            },
            signal: controller.signal,
            timeout: MEDICAL_CONFIG.API_TIMEOUT,
            credentials: 'same-origin'
        };
        
        const mergedOptions = { ...defaultOptions, ...options };
        
        // If body is FormData, let browser set proper Content-Type
        if (mergedOptions.body instanceof FormData) {
            try { delete mergedOptions.headers['Content-Type']; } catch (e) {}
        } else if (mergedOptions.body && typeof mergedOptions.body === 'object' && mergedOptions.headers['Content-Type'] === 'application/json') {
            // Auto-JSON stringify plain objects when Content-Type is JSON and body isn't a string
            mergedOptions.body = JSON.stringify(mergedOptions.body);
        }
        
        // Store pending request
        this.pendingRequests.set(requestId, controller);
        
        try {
            // Set timeout
            const timeoutId = setTimeout(() => {
                controller.abort();
            }, mergedOptions.timeout);
            
            const response = await this.retryRequest(() => fetch(url, mergedOptions), MEDICAL_CONFIG.RETRY_ATTEMPTS);
            clearTimeout(timeoutId);
            
            // Attempt robust content handling
            const contentType = (response.headers.get('content-type') || '').toLowerCase();
            let data;
            if (contentType.includes('application/json')) {
                data = await response.json();
            } else {
                const text = await response.text();
                // If HTML returned (often due to redirect to login), throw a descriptive error
                if (text && text.trim().startsWith('<')) {
                    const err = new Error(`Unexpected HTML response from ${url}`);
                    err.status = response.status;
                    err.responseText = text.slice(0, 512);
                    // Special case: likely unauthenticated or redirected
                    if (response.status === 401 || response.redirected) {
                        err.code = 'SESSION_EXPIRED';
                    }
                    throw err;
                } else {
                    // Non-JSON, non-HTML payload
                    data = { raw: text };
                }
            }

            if (!response.ok) {
                const msg = (data && (data.message || data.error)) || `HTTP ${response.status}: ${response.statusText}`;
                const err = new Error(msg);
                err.status = response.status;
                err.payload = data;
                throw err;
            }
            this.pendingRequests.delete(requestId);
            
            return data;
            
        } catch (error) {
            this.pendingRequests.delete(requestId);
            
            let errorCategory = 'API_ERROR';
            if (error.name === 'AbortError') {
                errorCategory = 'TIMEOUT_ERROR';
            } else if (!navigator.onLine) {
                errorCategory = 'NETWORK_ERROR';
            } else if (error.code === 'SESSION_EXPIRED' || error.status === 401) {
                errorCategory = 'SESSION_EXPIRED';
            }

            // For session expiration do NOT escalate to the global error handler or force redirects.
            // Background checks and non-interactive requests should surface 401 responses so
            // the UI (login/signup flows) can handle them gracefully without spamming errors.
            if (errorCategory === 'SESSION_EXPIRED') {
                // Provide a lightweight console warning and re-throw a normalized error object.
                console.warn(`Session expired during API request to ${url}`);
                this.pendingRequests.delete(requestId);
                throw { status: 401, payload: error.payload || null, category: 'SESSION_EXPIRED' };
            }

            // For all other categories, report through the global error handler as before.
            const errorId = this.errorHandler.handleError(error, errorCategory, 'medium', `API request to ${url}`);
            throw { ...error, errorId, category: errorCategory };
        }
    }

    async retryRequest(requestFunc, maxRetries) {
        let lastError;
        
        for (let attempt = 1; attempt <= maxRetries; attempt++) {
            try {
                return await requestFunc();
            } catch (error) {
                lastError = error;
                
                if (attempt < maxRetries) {
                    const delay = Math.pow(2, attempt) * 1000; // Exponential backoff
                    await this.delay(delay);
                }
            }
        }
        
        throw lastError;
    }

    delay(ms) {
        return new Promise(resolve => setTimeout(resolve, ms));
    }

    generateRequestId() {
        return `REQ_${Date.now()}_${Math.random().toString(36).substr(2, 6)}`;
    }

    cancelAllRequests() {
        for (const [requestId, controller] of this.pendingRequests) {
            controller.abort();
            this.pendingRequests.delete(requestId);
        }
    }
}

// Initialize the medical application
document.addEventListener('DOMContentLoaded', function() {
    try {
        // Inject a global loading overlay for long operations
        ensureLoadingOverlay();
        window.showLoadingOverlay = (text = 'Generating… please wait') => toggleLoadingOverlay(true, text);
        window.hideLoadingOverlay = () => toggleLoadingOverlay(false);

        // Initialize error handling first
        errorHandler = new MedicalErrorHandler();
        window.medicalAPI = new MedicalAPIHandler(errorHandler);
        
        // Initialize core systems
        initializeMedicalSocket();
        initializeMedicalNotifications();
        initializeMedicalTooltips();
        initializeMedicalCharts();
        setupMedicalEventListeners();
        initializeAutoSave();
        initializeSessionMonitoring();
        
        // Show system ready as a compact toast (top-right) instead of a large center alert
        setTimeout(() => {
            showNotificationToast(
                'Medical System Ready',
                'All medical systems are operational and ready for use.',
                'success'
            );
        }, 1000);
        
    } catch (error) {
        console.error('Failed to initialize medical application:', error);
        // Show fallback error message
        document.body.innerHTML = `
            <div class="container mt-5">
                <div class="alert alert-danger" role="alert">
                    <h4>🏥 Medical System Initialization Error</h4>
                    <p>The medical system failed to initialize properly. Please refresh the page or contact medical IT support.</p>
                    <hr>
                    <button class="btn btn-outline-danger" onclick="location.reload()">
                        <i class="fas fa-refresh me-2"></i>Refresh Page
                    </button>
                </div>
            </div>
        `;
    }
});

// Loading overlay helpers
function ensureLoadingOverlay() {
    if (document.getElementById('global-loading-overlay')) return;
    const overlay = document.createElement('div');
    overlay.id = 'global-loading-overlay';
    overlay.className = 'loading-overlay';
    overlay.innerHTML = `
        <div class="panel">
            <span class="medical-loading medical-loading-large" aria-hidden="true"></span>
            <span class="text" id="global-loading-text">Generating… please wait</span>
        </div>
    `;
    document.body.appendChild(overlay);
}

function toggleLoadingOverlay(show, text) {
    const overlay = document.getElementById('global-loading-overlay');
    if (!overlay) return;
    if (show) {
        if (text) {
            const t = document.getElementById('global-loading-text');
            if (t) t.textContent = text;
        }
        overlay.style.display = 'flex';
    } else {
        overlay.style.display = 'none';
    }
}

// Initialize Medical Socket.IO connection with robust error handling and timeout management
function initializeMedicalSocket() {
    if (typeof io === 'undefined') {
        console.warn('Socket.IO library not available - real-time features disabled');
        return;
    }

    try {
        // Enhanced Socket.IO configuration with better timeout handling
        socket = io({
            // Connection settings
            timeout: 20000,              // Increase connection timeout to 20 seconds
            reconnection: true,
            reconnectionAttempts: 10,    // More reconnection attempts
            reconnectionDelay: 3000,     // Wait 3 seconds before first retry
            reconnectionDelayMax: 10000, // Cap at 10 seconds between retries
            randomizationFactor: 0.5,    // Add jitter to prevent thundering herd
            
            // Transport settings - try WebSocket first, fall back to polling
            transports: ['websocket', 'polling'],
            upgrade: true,
            rememberUpgrade: true,
            
            // Ping/pong settings to keep connection alive
            pingTimeout: 30000,          // Wait 30 seconds for ping response
            pingInterval: 25000,         // Send ping every 25 seconds
            
            // Additional reliability settings
            forceNew: false,
            multiplex: true,
            autoConnect: true
        });
        
        let reconnectNotificationShown = false;
        let connectionAttempts = 0;
        
        socket.on('connect', function() {
            connectionAttempts = 0;
            reconnectNotificationShown = false;
            console.log('🏥 Connected to medical server via', socket.io.engine.transport.name);
            
            // Only show success toast if this was a reconnection
            if (socket.recovered) {
                showNotificationToast('Medical Server Reconnected', 'Real-time features restored.', 'success');
            }
        });
        
        socket.on('disconnect', function(reason) {
            console.log('🏥 Disconnected from medical server:', reason);
            
            // Don't show warning for intentional disconnects
            if (reason === 'io server disconnect' || reason === 'io client disconnect') {
                return;
            }
            
            // Show warning only once per disconnect cycle
            if (!reconnectNotificationShown) {
                reconnectNotificationShown = true;
                showNotificationToast('Connection Interrupted', 'Reconnecting to server...', 'warning');
            }
        });
        
        socket.on('connect_error', function(error) {
            connectionAttempts++;
            
            // Log but don't escalate - Socket.IO will handle reconnection
            console.warn('Socket.IO connect_error (attempt ' + connectionAttempts + '):', error && (error.message || error.type || error));
            
            // Show a single non-intrusive notification after multiple failures
            if (connectionAttempts === 3 && !reconnectNotificationShown) {
                reconnectNotificationShown = true;
                console.log('🔄 Real-time features temporarily unavailable - retrying in background');
            }
        });
        
        socket.on('connect_timeout', function(timeout) {
            console.warn('Socket.IO connection timeout after', timeout, 'ms');
        });
        
        socket.on('reconnect_attempt', function(attemptNumber) {
            console.log('🔄 Reconnection attempt', attemptNumber);
        });
        
        socket.on('reconnecting', function(attemptNumber) {
            console.log('🔄 Reconnecting (attempt', attemptNumber, ')');
        });
        
        socket.on('reconnect', function(attemptNumber) {
            console.log('✅ Reconnected to medical server after', attemptNumber, 'attempts');
            reconnectNotificationShown = false;
            showNotificationToast('Medical Server Reconnected', 'Real-time features restored.', 'success');
        });
        
        socket.on('reconnect_error', function(error) {
            console.warn('Socket.IO reconnect_error:', error && (error.message || error));
        });
        
        socket.on('reconnect_failed', function() {
            console.error('Socket.IO reconnection failed after maximum attempts');
            showNotificationToast('Connection Failed', 'Unable to reconnect to server. Please refresh the page.', 'error');
        });
        
        socket.on('error', function(error) {
            console.error('Socket.IO error:', error);
        });
        
        // Medical application event handlers
        socket.on('notification', function(data) {
            try {
                handleMedicalNotification(data);
            } catch (e) {
                console.error('Error handling notification:', e);
            }
        });
        
        socket.on('mapping_update', function(data) {
            try {
                handleMedicalMappingUpdate(data);
            } catch (e) {
                console.error('Error handling mapping update:', e);
            }
        });
        
        socket.on('chat_message', function(data) {
            try {
                handleMedicalChatMessage(data);
            } catch (e) {
                console.error('Error handling chat message:', e);
            }
        });
        
        socket.on('system_alert', function(data) {
            try {
                errorHandler.showMedicalAlert(data.title, data.message, data.type, data.actions);
            } catch (e) {
                console.error('Error handling system alert:', e);
            }
        });
        
        // Monitor transport changes
        socket.io.on('transport', function(transport) {
            console.log('🔄 Socket transport changed to:', transport.name);
        });
        
    } catch (error) {
        console.error('Failed to initialize Socket.IO:', error);
        // Don't escalate - the app can function without real-time features
    }
}

// Initialize medical notification system with enhanced error handling
async function initializeMedicalNotifications() {
    try {
        const data = await window.medicalAPI.request('/api/notifications/unread-count');
        updateMedicalNotificationCount(data.count);
        
        // Initialize notification permissions for browser notifications
        if ('Notification' in window && Notification.permission === 'default') {
            const permission = await Notification.requestPermission();
            if (permission === 'granted') {
                console.log('🏥 Browser notifications enabled for medical alerts');
            }
        }
        
    } catch (error) {
        console.error('Error initializing medical notifications:', error);
        // Don't show error alert for this - it's not critical
        updateMedicalNotificationCount(0);
    }
}

// Enhanced medical notification count update
function updateMedicalNotificationCount(count) {
    notificationCount = count;
    const countElement = document.getElementById('notification-count');
    if (countElement) {
        countElement.textContent = count;
        countElement.style.display = count > 0 ? 'inline' : 'none';
        
        // Add visual indicator for high priority notifications
        if (count > 5) {
            countElement.classList.add('bg-danger');
            countElement.classList.remove('bg-primary');
        } else {
            countElement.classList.add('bg-primary');
            countElement.classList.remove('bg-danger');
        }
    }
    
    // Update page title with notification count
    const originalTitle = document.title.replace(/^\(\d+\)\s*/, '');
    document.title = count > 0 ? `(${count}) ${originalTitle}` : originalTitle;
}

// Show notification toast
function showNotificationToast(title, message, type = 'info') {
    const toastContainer = getOrCreateToastContainer();
    
    const toast = document.createElement('div');
    toast.className = `toast align-items-center text-white bg-${getToastColor(type)} border-0`;
    toast.setAttribute('role', 'alert');
    toast.innerHTML = `
        <div class="d-flex">
            <div class="toast-body">
                <strong>${escapeHtml(title)}</strong><br>
                ${escapeHtml(message)}
            </div>
            <button type="button" class="btn-close btn-close-white me-2 m-auto" data-bs-dismiss="toast"></button>
        </div>
    `;
    
    toastContainer.appendChild(toast);
    const bsToast = new bootstrap.Toast(toast, { delay: 5000 });
    bsToast.show();
    
    // Remove toast element after it's hidden
    toast.addEventListener('hidden.bs.toast', function() {
        toast.remove();
    });
}

// Get toast container or create one
function getOrCreateToastContainer() {
    let container = document.getElementById('toast-container');
    if (!container) {
        container = document.createElement('div');
        container.id = 'toast-container';
        container.className = 'toast-container position-fixed top-0 end-0 p-2';
        container.style.zIndex = '9999';
        container.style.maxWidth = '360px';
        container.style.width = 'auto';
        document.body.appendChild(container);
    }
    return container;
}

// Get toast color based on notification type
function getToastColor(type) {
    const colors = {
        'success': 'success',
        'error': 'danger',
        'warning': 'warning',
        'info': 'primary',
        'mapping_complete': 'success',
        'system_update': 'info',
        'mapping_verified': 'success'
    };
    return colors[type] || 'primary';
}

// Initialize medical tooltips with enhanced content
function initializeMedicalTooltips() {
    const tooltipTriggerList = [].slice.call(document.querySelectorAll('[data-bs-toggle="tooltip"]'));
    tooltipTriggerList.map(function(tooltipTriggerEl) {
        return new bootstrap.Tooltip(tooltipTriggerEl, {
            delay: { show: 500, hide: 100 },
            html: true,
            template: '<div class="tooltip medical-tooltip" role="tooltip"><div class="tooltip-arrow"></div><div class="tooltip-inner"></div></div>'
        });
    });
}

// Initialize medical charts with error handling (unified implementation)
function initializeMedicalCharts() {
    const chartElements = document.querySelectorAll('canvas[data-chart]');
    chartElements.forEach(element => {
        try {
            initializeMedicalChart(element);
        } catch (error) {
            errorHandler.handleError(error, 'CHART_INITIALIZATION_ERROR', 'low', `Chart initialization for ${element.id}`);
            
            // Show fallback message
            const container = element.parentNode;
            container.innerHTML = `
                <div class="text-center p-4">
                    <i class="fas fa-chart-bar fa-3x text-muted mb-3"></i>
                    <p class="text-muted">Chart temporarily unavailable</p>
                    <button class="btn btn-outline-primary btn-sm" onclick="location.reload()">
                        <i class="fas fa-refresh me-1"></i>Refresh
                    </button>
                </div>
            `;
        }
    });
}

// Setup global event listeners
function setupEventListeners() {
    // Auto-dismiss alerts after 5 seconds
    const alerts = document.querySelectorAll('.alert:not(.alert-permanent)');
    alerts.forEach(alert => {
        setTimeout(() => {
            const bsAlert = new bootstrap.Alert(alert);
            bsAlert.close();
        }, 5000);
    });
    
    // Handle form submissions with loading states
    const forms = document.querySelectorAll('form[data-loading]');
    forms.forEach(form => {
        form.addEventListener('submit', function(e) {
            const submitBtn = form.querySelector('button[type="submit"]');
            if (submitBtn) {
                submitBtn.disabled = true;
                submitBtn.innerHTML = '<i class="fas fa-spinner fa-spin me-2"></i>Processing...';
                
                // Re-enable button after 10 seconds as fallback
                setTimeout(() => {
                    submitBtn.disabled = false;
                    submitBtn.innerHTML = submitBtn.dataset.originalText || 'Submit';
                }, 10000);
            }
        });
    });
    
    // Handle confirmation dialogs
    const confirmButtons = document.querySelectorAll('[data-confirm]');
    confirmButtons.forEach(button => {
        button.addEventListener('click', function(e) {
            const message = this.dataset.confirm;
            if (!confirm(message)) {
                e.preventDefault();
            }
        });
    });
}

// Utility functions
function escapeHtml(text) {
    const div = document.createElement('div');
    div.textContent = text;
    return div.innerHTML;
}

function formatDate(dateString) {
    const date = new Date(dateString);
    return date.toLocaleDateString() + ' ' + date.toLocaleTimeString();
}

function formatNumber(number) {
    return new Intl.NumberFormat().format(number);
}

function debounce(func, wait) {
    let timeout;
    return function executedFunction(...args) {
        const later = () => {
            clearTimeout(timeout);
            func(...args);
        };
        clearTimeout(timeout);
        timeout = setTimeout(later, wait);
    };
}

function throttle(func, limit) {
    let inThrottle;
    return function() {
        const args = arguments;
        const context = this;
        if (!inThrottle) {
            func.apply(context, args);
            inThrottle = true;
            setTimeout(() => inThrottle = false, limit);
        }
    };
}

// API helper functions
async function apiRequest(url, options = {}) {
    const defaultOptions = {
        headers: {
            'Content-Type': 'application/json',
            'Accept': 'application/json',
            'X-Requested-With': 'XMLHttpRequest'
        },
        credentials: 'same-origin'
    };
    
    const mergedOptions = { ...defaultOptions, ...options };
    
    // If body is an object and JSON header, stringify
    if (mergedOptions.body && typeof mergedOptions.body === 'object' && mergedOptions.headers['Content-Type'] === 'application/json') {
        mergedOptions.body = JSON.stringify(mergedOptions.body);
    }
    
    try {
        const response = await fetch(url, mergedOptions);
        const contentType = (response.headers.get('content-type') || '').toLowerCase();
        let data;
        if (contentType.includes('application/json')) {
            data = await response.json();
        } else {
            const text = await response.text();
            if (text && text.trim().startsWith('<')) {
                const err = new Error(`Unexpected HTML response from ${url}`);
                err.status = response.status;
                err.responseText = text.slice(0, 512);
                throw err;
            }
            data = { raw: text };
        }
        if (!response.ok) {
            const msg = (data && (data.message || data.error)) || 'Request failed';
            const err = new Error(msg);
            err.status = response.status;
            err.payload = data;
            throw err;
        }
        return data;
    } catch (error) {
        console.error('API request error:', error);
        throw error;
    }
}

// Show loading spinner
function showLoading(element) {
    if (typeof element === 'string') {
        element = document.querySelector(element);
    }
    
    if (element) {
        element.innerHTML = '<div class="text-center"><div class="spinner-border" role="status"><span class="visually-hidden">Loading...</span></div></div>';
    }
}

// Hide loading spinner
function hideLoading(element, originalContent) {
    if (typeof element === 'string') {
        element = document.querySelector(element);
    }
    
    if (element) {
        element.innerHTML = originalContent || '';
    }
}

// Show alert message
function showAlert(message, type = 'info', duration = 5000) {
    const alertDiv = document.createElement('div');
    alertDiv.className = `alert alert-${type === 'error' ? 'danger' : type} alert-dismissible fade show`;
    alertDiv.innerHTML = `
        ${escapeHtml(message)}
        <button type="button" class="btn-close" data-bs-dismiss="alert"></button>
    `;
    
    // Insert at the top of the main content
    const mainContent = document.querySelector('main');
    if (mainContent) {
        mainContent.insertBefore(alertDiv, mainContent.firstChild);
    } else {
        document.body.appendChild(alertDiv);
    }
    
    // Auto-dismiss after duration
    if (duration > 0) {
        setTimeout(() => {
            const bsAlert = new bootstrap.Alert(alertDiv);
            bsAlert.close();
        }, duration);
    }
}

// Copy text to clipboard
function copyToClipboard(text) {
    if (navigator.clipboard) {
        navigator.clipboard.writeText(text).then(() => {
            showAlert('Copied to clipboard!', 'success', 2000);
        }).catch(() => {
            showAlert('Failed to copy to clipboard', 'error');
        });
    } else {
        // Fallback for older browsers
        const textArea = document.createElement('textarea');
        textArea.value = text;
        document.body.appendChild(textArea);
        textArea.select();
        try {
            document.execCommand('copy');
            showAlert('Copied to clipboard!', 'success', 2000);
        } catch (err) {
            showAlert('Failed to copy to clipboard', 'error');
        }
        document.body.removeChild(textArea);
    }
}

// Download file
function downloadFile(data, filename, type = 'application/json') {
    const blob = new Blob([data], { type: type });
    const url = URL.createObjectURL(blob);
    const link = document.createElement('a');
    link.href = url;
    link.download = filename;
    document.body.appendChild(link);
    link.click();
    document.body.removeChild(link);
    URL.revokeObjectURL(url);
}

// Enhanced Medical Event Handlers (unified implementations)
function handleMedicalNotification(data) {
    updateMedicalNotificationCount(notificationCount + 1);
    
    // Show browser notification if permitted
    if ('Notification' in window && Notification.permission === 'granted') {
        new Notification(data.title, {
            body: data.message,
            icon: '/static/images/medical-icon.png',
            tag: data.id,
            requireInteraction: data.priority === 'high'
        });
    }
    
    // Show in-app notification as compact toast at top-right
    showNotificationToast(data.title, data.message, getMedicalNotificationType(data.type));
    
    // Update notification list if visible
    const notificationsList = document.getElementById('notificationsList');
    if (notificationsList) {
        addMedicalNotificationToList(data);
    }
}

function getMedicalNotificationType(type) {
    const typeMapping = {
        'mapping_complete': 'success',
        'mapping_verified': 'success',
        'validation_error': 'warning',
        'system_update': 'info',
        'critical_alert': 'danger'
    };
    return typeMapping[type] || 'info';
}

function handleMedicalMappingUpdate(data) {
    // Update mapping visualizations
    if (typeof updateMappingVisualization === 'function') {
        updateMappingVisualization(data);
    }
    
    // Show compact toast with medical context
    showNotificationToast(
        'Medical Mapping Updated',
        `Mapping for ${data.tradmed_term || 'term'} updated (${data.confidence || 0}% confidence).`,
        'info'
    );
}

function handleMedicalChatMessage(data) {
    // Update chat interface
    if (typeof addChatMessage === 'function') {
        addChatMessage(data);
    }
    
    // Show notification for important medical AI responses
    if (data.type === 'medical_recommendation') {
        showNotificationToast('Medical AI Recommendation', 'New recommendation available in AI chat.', 'info');
    }
}

// Add notification to list
function addNotificationToList(notification) {
    const notificationsList = document.getElementById('notificationsList');
    if (!notificationsList) return;
    
    const notificationElement = document.createElement('div');
    notificationElement.className = 'notification-item';
    notificationElement.innerHTML = `
        <div class="d-flex justify-content-between align-items-center">
            <div>
                <strong>${escapeHtml(notification.title)}</strong>
                <br>
                <small class="text-muted">${escapeHtml(notification.message)}</small>
            </div>
            <div class="text-end">
                <span class="badge bg-${getToastColor(notification.type)}">${notification.priority}</span>
                <br>
                <small class="text-muted">${formatDate(notification.created_at)}</small>
            </div>
        </div>
    `;
    
    notificationsList.insertBefore(notificationElement, notificationsList.firstChild);
}

// Medical Auto-Save Functionality
function initializeAutoSave() {
    const autoSaveForms = document.querySelectorAll('[data-autosave]');
    
    autoSaveForms.forEach(form => {
        const formId = form.id || `form_${Date.now()}`;
        const saveKey = `medical_autosave_${formId}`;
        
        // Load saved data
        loadAutoSavedData(form, saveKey);
        
        // Setup auto-save on form changes
        const debouncedSave = debounce(() => saveFormData(form, saveKey), 2000);
        
        form.addEventListener('input', debouncedSave);
        form.addEventListener('change', debouncedSave);
        
        // Clear auto-save on successful submission
        form.addEventListener('submit', () => {
            localStorage.removeItem(saveKey);
        });
    });
}

function saveFormData(form, saveKey) {
    try {
        const formData = new FormData(form);
        const data = {};
        
        for (let [key, value] of formData.entries()) {
            data[key] = value;
        }
        
        data.timestamp = new Date().toISOString();
        localStorage.setItem(saveKey, JSON.stringify(data));
        
        // Show subtle save indicator
        showAutoSaveIndicator();
        
    } catch (error) {
        console.warn('Auto-save failed:', error);
    }
}

function loadAutoSavedData(form, saveKey) {
    try {
        const savedData = localStorage.getItem(saveKey);
        if (!savedData) return;
        
        const data = JSON.parse(savedData);
        const savedTime = new Date(data.timestamp);
        const hoursSinceData = (Date.now() - savedTime.getTime()) / (1000 * 60 * 60);
        
        // Only restore data if it's less than 24 hours old
        if (hoursSinceData < 24) {
            Object.keys(data).forEach(key => {
                if (key === 'timestamp') return;
                
                const input = form.querySelector(`[name="${key}"]`);
                if (input && input.value === '') {
                    input.value = data[key];
                }
            });
            
            // Show restoration notice
            errorHandler.showMedicalAlert(
                'Medical Data Restored',
                `Auto-saved medical data from ${savedTime.toLocaleString()} has been restored.`,
                'info',
                ['Review restored data', 'Clear if not needed', 'Data auto-saves as you type']
            );
        }
        
    } catch (error) {
        console.warn('Failed to load auto-saved data:', error);
    }
}

function showAutoSaveIndicator() {
    const indicator = document.getElementById('autosave-indicator') || createAutoSaveIndicator();
    indicator.style.opacity = '1';
    setTimeout(() => {
        indicator.style.opacity = '0';
    }, 2000);
}

function createAutoSaveIndicator() {
    const indicator = document.createElement('div');
    indicator.id = 'autosave-indicator';
    indicator.innerHTML = '<i class="fas fa-save me-1"></i>Auto-saved';
    indicator.className = 'position-fixed bottom-0 end-0 m-3 px-3 py-2 bg-success text-white rounded small';
    indicator.style.cssText = 'opacity: 0; transition: opacity 0.3s; z-index: 9998;';
    document.body.appendChild(indicator);
    return indicator;
}

// Session Monitoring
function initializeSessionMonitoring() {
    let sessionWarningShown = false;
    
    // Check session status every 5 minutes
    setInterval(async () => {
        try {
            const response = await fetch('/api/auth/session-status');
            const data = await response.json();
            
            if (!data.valid) {
                // Avoid escalating session expiry as a high-severity system error.
                // Show a non-blocking, lightweight notice so users can log in when needed.
                console.warn('Session invalid according to /api/auth/session-status');
                try {
                    showNotificationToast('Session Expired', 'Your session has expired. Please log in again to continue.', 'warning');
                } catch (e) {
                    // Fallback to console if toast fails
                    console.warn('Session expired - please log in');
                }
                return;
            }
            
            // Warn user 5 minutes before expiry
            const timeUntilExpiry = new Date(data.expires_at) - new Date();
            if (timeUntilExpiry <= MEDICAL_CONFIG.SESSION_WARNING_TIME && !sessionWarningShown) {
                sessionWarningShown = true;
                errorHandler.showMedicalAlert(
                    'Medical Session Expiring Soon',
                    'Your medical session will expire in 5 minutes. Save your work and refresh to continue.',
                    'warning',
                    ['Save all current work', 'Refresh the page to extend session', 'Complete critical operations now']
                );
            }
            
        } catch (error) {
            console.warn('Session status check failed:', error);
        }
    }, 300000); // Check every 5 minutes
}

// Enhanced Medical Event Handlers
function handleMedicalNotification(data) {
    updateMedicalNotificationCount(notificationCount + 1);
    
    // Show browser notification if permitted
    if ('Notification' in window && Notification.permission === 'granted') {
        new Notification(data.title, {
            body: data.message,
            icon: '/static/images/medical-icon.png',
            tag: data.id,
            requireInteraction: data.priority === 'high'
        });
    }
    
    // Show in-app notification as compact toast at top-right
    showNotificationToast(data.title, data.message, getMedicalNotificationType(data.type));
    
    // Update notification list if visible
    const notificationsList = document.getElementById('notificationsList');
    if (notificationsList) {
        addMedicalNotificationToList(data);
    }
}

function getMedicalNotificationType(type) {
    const typeMapping = {
        'mapping_complete': 'success',
        'mapping_verified': 'success',
        'validation_error': 'warning',
        'system_update': 'info',
        'critical_alert': 'danger'
    };
    return typeMapping[type] || 'info';
}

function handleMedicalMappingUpdate(data) {
    // Update mapping visualizations
    if (typeof updateMappingVisualization === 'function') {
        updateMappingVisualization(data);
    }
    
    // Show compact toast with medical context
    showNotificationToast(
        'Medical Mapping Updated',
        `Mapping for ${data.tradmed_term} updated (${data.confidence}% confidence).`,
        'info'
    );
}

function handleMedicalChatMessage(data) {
    // Update chat interface
    if (typeof addChatMessage === 'function') {
        addChatMessage(data);
    }
    
    // Show notification for important medical AI responses
    if (data.type === 'medical_recommendation') {
        showNotificationToast('Medical AI Recommendation', 'New recommendation available in AI chat.', 'info');
    }
}

// Initialize medical tooltips with enhanced content
function initializeMedicalTooltips() {
    const tooltipTriggerList = [].slice.call(document.querySelectorAll('[data-bs-toggle="tooltip"]'));
    tooltipTriggerList.map(function(tooltipTriggerEl) {
        return new bootstrap.Tooltip(tooltipTriggerEl, {
            delay: { show: 500, hide: 100 },
            html: true,
            template: '<div class="tooltip medical-tooltip" role="tooltip"><div class="tooltip-arrow"></div><div class="tooltip-inner"></div></div>'
        });
    });
}

// Initialize medical charts with error handling
function initializeMedicalCharts() {
    const chartElements = document.querySelectorAll('canvas[data-chart]');
    chartElements.forEach(element => {
        try {
            initializeMedicalChart(element);
        } catch (error) {
            errorHandler.handleError(error, 'CHART_INITIALIZATION_ERROR', 'low', `Chart initialization for ${element.id}`);
            
            // Show fallback message
            const container = element.parentNode;
            container.innerHTML = `
                <div class="text-center p-4">
                    <i class="fas fa-chart-bar fa-3x text-muted mb-3"></i>
                    <p class="text-muted">Chart temporarily unavailable</p>
                    <button class="btn btn-outline-primary btn-sm" onclick="location.reload()">
                        <i class="fas fa-refresh me-1"></i>Refresh
                    </button>
                </div>
            `;
        }
    });
}

// Setup enhanced medical event listeners
function setupMedicalEventListeners() {
    // Enhanced form submission handling
    const medicalForms = document.querySelectorAll('form[data-medical]');
    medicalForms.forEach(form => {
        form.addEventListener('submit', async function(e) {
            e.preventDefault();
            
            const submitBtn = form.querySelector('button[type="submit"]');
            const originalText = submitBtn?.textContent;
            
            try {
                // Show loading state
                if (submitBtn) {
                    submitBtn.disabled = true;
                    submitBtn.innerHTML = '<span class="medical-loading"></span> Processing Medical Data...';
                }
                
                // Submit form data
                const formData = new FormData(form);
                const response = await window.medicalAPI.request(form.action, {
                    method: form.method || 'POST',
                    body: formData
                });
                
                // Handle success
                if (response.success) {
                    errorHandler.showMedicalAlert(
                        'Medical Operation Successful',
                        response.message || 'Medical data processed successfully.',
                        'success',
                        ['Operation completed', 'Data saved securely', 'Continue with workflow']
                    );
                    
                    // Clear auto-save data
                    const saveKey = `medical_autosave_${form.id}`;
                    localStorage.removeItem(saveKey);
                    
                    // Redirect or refresh if specified
                    if (response.redirect) {
                        setTimeout(() => {
                            window.location.href = response.redirect;
                        }, 1500);
                    }
                } else {
                    throw new Error(response.message || 'Operation failed');
                }
                
            } catch (error) {
                errorHandler.handleError(error, 'FORM_SUBMISSION_ERROR', 'medium', `Form submission: ${form.action}`);
            } finally {
                // Restore button state
                if (submitBtn) {
                    submitBtn.disabled = false;
                    submitBtn.textContent = originalText;
                }
            }
        });
    });
    
    // Enhanced confirmation dialogs for medical operations
    const confirmButtons = document.querySelectorAll('[data-medical-confirm]');
    confirmButtons.forEach(button => {
        button.addEventListener('click', function(e) {
            const message = this.dataset.medicalConfirm;
            const title = this.dataset.confirmTitle || 'Confirm Medical Operation';
            
            if (!showMedicalConfirmDialog(title, message)) {
                e.preventDefault();
            }
        });
    });
    
    // Medical keyboard shortcuts
    document.addEventListener('keydown', function(e) {
        // Ctrl+S for manual save
        if (e.ctrlKey && e.key === 's') {
            e.preventDefault();
            const activeForm = document.querySelector('form:focus-within');
            if (activeForm && activeForm.dataset.autosave !== undefined) {
                const saveKey = `medical_autosave_${activeForm.id}`;
                saveFormData(activeForm, saveKey);
                errorHandler.showMedicalAlert('Manual Save', 'Medical data saved successfully.', 'success');
            }
        }
        
        // ESC to cancel operations
        if (e.key === 'Escape') {
            window.medicalAPI.cancelAllRequests();
        }
    });
}

// Enhanced medical confirmation dialog
function showMedicalConfirmDialog(title, message) {
    return confirm(`🏥 ${title}\n\n${message}\n\nThis medical operation cannot be undone. Are you sure you want to continue?`);
}

// Initialize medical chart with enhanced error handling
function initializeMedicalChart(canvas) {
    const chartType = canvas.dataset.chart;
    const chartData = JSON.parse(canvas.dataset.data || '{}');
    
    const ctx = canvas.getContext('2d');
    // Determine background brightness to set contrasting label/grid colors
    let isDarkBg = false;
    try {
        const el = canvas.parentElement || canvas;
        const bg = window.getComputedStyle(el).backgroundColor || 'rgb(255,255,255)';
        const m = bg.match(/rgba?\((\d+),\s*(\d+),\s*(\d+)/i);
        if (m) {
            const r = parseInt(m[1], 10), g = parseInt(m[2], 10), b = parseInt(m[3], 10);
            const brightness = (r * 299 + g * 587 + b * 114) / 1000; // perceived luminance
            isDarkBg = brightness < 140;
        }
    } catch (e) {}

    const axisColor = isDarkBg ? '#ffffff' : '#2d3748';
    const gridColor = isDarkBg ? 'rgba(255,255,255,0.15)' : 'rgba(0,0,0,0.06)';
    const legendColor = axisColor;
    const tooltipBg = isDarkBg ? 'rgba(0,0,0,0.85)' : 'rgba(46, 139, 87, 0.9)';
    
    const medicalChartOptions = {
        responsive: true,
        maintainAspectRatio: false,
        plugins: {
            legend: {
                display: true,
                position: 'top',
                labels: {
                    font: {
                        family: "'Inter', sans-serif",
                        size: 12
                    },
                    color: legendColor
                }
            },
            tooltip: {
                backgroundColor: tooltipBg,
                titleColor: '#fff',
                bodyColor: '#fff',
                cornerRadius: 8,
                titleFont: {
                    family: "'Inter', sans-serif",
                    size: 14,
                    weight: 'bold'
                },
                bodyFont: {
                    family: "'Inter', sans-serif",
                    size: 12
                }
            }
        },
        scales: chartType !== 'doughnut' ? {
            y: {
                beginAtZero: true,
                grid: {
                    color: gridColor
                },
                ticks: {
                    color: axisColor,
                    font: {
                        family: "'Inter', sans-serif"
                    }
                }
            },
            x: {
                grid: {
                    color: gridColor
                },
                ticks: {
                    color: axisColor,
                    font: {
                        family: "'Inter', sans-serif"
                    }
                }
            }
        } : undefined
    };
    
    // Apply medical color scheme to chart data
    if (chartData.datasets) {
        chartData.datasets.forEach(dataset => {
            if (!dataset.backgroundColor) {
                dataset.backgroundColor = [
                    'rgba(46, 139, 87, 0.7)',    // Medical green
                    'rgba(76, 175, 80, 0.7)',    // Success green
                    'rgba(13, 115, 119, 0.7)',   // Healthcare blue
                    'rgba(20, 160, 133, 0.7)',   // Healthcare teal
                    'rgba(255, 152, 0, 0.7)'     // Medical orange
                ];
            }
            if (!dataset.borderColor) {
                dataset.borderColor = [
                    '#2e8b57', '#4caf50', '#0d7377', '#14a085', '#ff9800'
                ];
            }
            dataset.borderWidth = dataset.borderWidth || 2;
        });
    }
    
    new Chart(ctx, {
        type: chartType,
        data: chartData,
        options: medicalChartOptions
    });
}

// Export enhanced medical API
window.MedicalTradmedAPI = {
    // Error handling
    handleError: (error, category, severity, context) => errorHandler.handleError(error, category, severity, context),
    showAlert: (title, message, type, actions) => errorHandler.showMedicalAlert(title, message, type, actions),
    
    // API requests
    request: (url, options) => window.medicalAPI.request(url, options),
    cancelRequests: () => window.medicalAPI.cancelAllRequests(),
    
    // Utilities
    formatDate,
    formatNumber,
    debounce,
    throttle,
    escapeHtml,
    copyToClipboard,
    downloadFile,
    
    // Medical-specific
    saveFormData: (form, key) => saveFormData(form, key || `medical_form_${Date.now()}`),
    showConfirm: showMedicalConfirmDialog,
    
    // System info
    getErrorStats: () => errorHandler.errors,
    getSystemStatus: () => ({
        connected: socket?.connected || false,
        notifications: notificationCount,
        errors: errorHandler.errors.length,
        sessionActive: true
    })
};

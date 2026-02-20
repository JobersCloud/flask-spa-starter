# ============================================
# Flask SPA Starter - Main Application
# ============================================

from flask import Flask, jsonify, send_from_directory, request, redirect, url_for, session
from flask_cors import CORS
from flask_limiter import Limiter
from flask_limiter.util import get_remote_address
from datetime import timedelta, datetime
from flask_login import LoginManager, login_user, logout_user, login_required, current_user
from flasgger import Swagger
from werkzeug.middleware.proxy_fix import ProxyFix
from routes.api_key_routes import api_key_bp
from routes.register_routes import register_bp
from routes.usuario_routes import usuario_bp
from routes.parametros_routes import parametros_bp
from routes.email_config_routes import email_config_bp
from routes.user_session_routes import user_session_bp
from routes.audit_routes import audit_bp
from database.users_db import verify_user, get_user_by_id
from models.user import User
from models.user_session_model import UserSessionModel
from models.audit_model import AuditModel, AuditAction, AuditResult
from utils.password_policy import get_policy_info, PASSWORD_POLICY

import os
import re
import secrets


def parse_user_agent(ua_string):
    """Parsear User-Agent para extraer navegador, SO y tipo de dispositivo."""
    if not ua_string:
        return {'browser': 'Unknown', 'os': 'Unknown', 'device_type': 'Unknown'}

    browser = 'Other'
    if 'Edg/' in ua_string:
        m = re.search(r'Edg/([\d.]+)', ua_string)
        browser = f"Edge {m.group(1).split('.')[0]}" if m else 'Edge'
    elif 'Chrome/' in ua_string and 'Safari/' in ua_string:
        m = re.search(r'Chrome/([\d.]+)', ua_string)
        browser = f"Chrome {m.group(1).split('.')[0]}" if m else 'Chrome'
    elif 'Firefox/' in ua_string:
        m = re.search(r'Firefox/([\d.]+)', ua_string)
        browser = f"Firefox {m.group(1).split('.')[0]}" if m else 'Firefox'
    elif 'Safari/' in ua_string:
        m = re.search(r'Version/([\d.]+)', ua_string)
        browser = f"Safari {m.group(1).split('.')[0]}" if m else 'Safari'

    os_name = 'Other'
    if 'Windows NT 10.0' in ua_string:
        os_name = 'Windows 10/11'
    elif 'Mac OS X' in ua_string:
        os_name = 'macOS'
    elif 'Android' in ua_string:
        os_name = 'Android'
    elif 'iPhone' in ua_string or 'iPad' in ua_string:
        os_name = 'iOS'
    elif 'Linux' in ua_string:
        os_name = 'Linux'

    device_type = 'Desktop'
    ua_lower = ua_string.lower()
    if 'mobile' in ua_lower or 'iphone' in ua_lower:
        device_type = 'Mobile'
    elif 'ipad' in ua_lower or 'tablet' in ua_lower:
        device_type = 'Tablet'

    return {'browser': browser, 'os': os_name, 'device_type': device_type}


def get_client_ip():
    """Obtener IP real del cliente, considerando proxies."""
    for header in ['X-Forwarded-For', 'X-Real-IP', 'CF-Connecting-IP']:
        ip = request.headers.get(header)
        if ip:
            return ip.split(',')[0].strip() if ',' in ip else ip
    return request.remote_addr


# Versión de la aplicación
APP_VERSION = 'v1.0.0'

FRONTEND_DIR = os.path.join(os.path.dirname(__file__), '..', 'frontend')

app = Flask(__name__, static_folder=FRONTEND_DIR)

# ==================== CONFIGURACIÓN DE SEGURIDAD ====================
app.secret_key = os.environ.get('SECRET_KEY', 'dev-key-change-in-production-' + str(hash('flask-spa-starter')))

app.config.update(
    SESSION_COOKIE_HTTPONLY=True,
    SESSION_COOKIE_SECURE=os.environ.get('FLASK_ENV') == 'production',
    SESSION_COOKIE_SAMESITE='Lax',
)

# Expiración de sesión por rol
SESSION_LIFETIME_USUARIO = timedelta(hours=2)
SESSION_LIFETIME_ADMIN = timedelta(hours=8)
SESSION_LIFETIME_SUPERUSUARIO = timedelta(days=7)

# ProxyFix para confiar en headers de proxy
app.wsgi_app = ProxyFix(app.wsgi_app, x_for=1, x_proto=1, x_host=1)

# CORS
cors_origins = os.environ.get('CORS_ORIGINS', '*').split(',')
CORS(app, resources={r"/api/*": {"origins": cors_origins}}, supports_credentials=True)

# ==================== RATE LIMITING ====================
redis_url = os.environ.get('REDIS_URL', 'memory://')
limiter = Limiter(
    key_func=get_remote_address,
    app=app,
    default_limits=[],
    storage_uri=redis_url,
)

# Swagger
swagger_config = {
    "headers": [],
    "specs": [{"endpoint": 'apispec', "route": '/apispec.json', "rule_filter": lambda rule: True, "model_filter": lambda tag: True}],
    "static_url_path": "/flasgger_static",
    "swagger_ui": True,
    "specs_route": "/apidocs/"
}

swagger_template = {
    "info": {
        "title": "Flask SPA Starter API",
        "description": "Template API with authentication, roles, and admin panel.\n\n**Auth:** API Key (header `X-API-Key`) or Session (POST /api/login)",
        "version": "1.0.0"
    },
    "securityDefinitions": {
        "apiKeyAuth": {"type": "apiKey", "name": "X-API-Key", "in": "header"}
    }
}

swagger = Swagger(app, config=swagger_config, template=swagger_template)

# Flask-Login
login_manager = LoginManager()
login_manager.init_app(app)
login_manager.login_view = 'login_page'

@login_manager.user_loader
def load_user(user_id):
    user_data = get_user_by_id(int(user_id))
    if user_data:
        return User(
            id=user_data['id'],
            username=user_data['username'],
            email=user_data.get('email'),
            full_name=user_data.get('full_name'),
            rol=user_data.get('rol', 'usuario'),
            debe_cambiar_password=user_data.get('debe_cambiar_password', False)
        )
    return None

# Registrar blueprints
app.register_blueprint(api_key_bp)
app.register_blueprint(register_bp)
app.register_blueprint(usuario_bp)
app.register_blueprint(parametros_bp, url_prefix='/api/parametros')
app.register_blueprint(email_config_bp)
app.register_blueprint(user_session_bp)
app.register_blueprint(audit_bp)

# ==================== VALIDACIÓN DE SESIÓN ====================

@app.before_request
def validate_session():
    """Verificar que la sesión existe en BD en cada petición."""
    if current_user.is_authenticated:
        session_token = session.get('session_token')
        if session_token:
            try:
                if not UserSessionModel.exists(session_token):
                    logout_user()
                    session.clear()
                    if request.path.startswith('/api/'):
                        return jsonify({'success': False, 'message': 'Sesión expirada'}), 401
                    return redirect(url_for('login_page'))
                UserSessionModel.update_activity(session_token)
            except Exception:
                pass

# ==================== RUTAS DE PÁGINAS ====================

@app.route('/')
@app.route('/index.html')
def home():
    if current_user.is_authenticated:
        return send_from_directory(FRONTEND_DIR, 'index.html')
    return redirect(url_for('login_page'))

@app.route('/login')
def login_page():
    if current_user.is_authenticated:
        return redirect(url_for('home'))
    return send_from_directory(FRONTEND_DIR, 'login.html')

@app.route('/register')
def register_page():
    if current_user.is_authenticated:
        return redirect(url_for('home'))
    return send_from_directory(FRONTEND_DIR, 'register.html')

@app.route('/verificar-email')
def verify_email_page():
    return send_from_directory(FRONTEND_DIR, 'verify-email.html')

@app.route('/usuarios.html')
@login_required
def usuarios_page():
    return send_from_directory(FRONTEND_DIR, 'usuarios.html')

@app.route('/email-config.html')
@login_required
def email_config_page():
    return send_from_directory(FRONTEND_DIR, 'email-config.html')

@app.route('/parametros.html')
@login_required
def parametros_page():
    return send_from_directory(FRONTEND_DIR, 'parametros.html')

@app.route('/api-keys.html')
@login_required
def api_keys_page():
    return send_from_directory(FRONTEND_DIR, 'api-keys.html')

@app.route('/auditoria.html')
@login_required
def auditoria_page():
    return send_from_directory(FRONTEND_DIR, 'auditoria.html')

# ==================== AUTENTICACIÓN ====================

@app.route('/api/login', methods=['POST'])
@limiter.limit("5 per minute")
def login():
    data = request.get_json()
    username = data.get('username')
    password = data.get('password')

    if not username or not password:
        return jsonify({'success': False, 'message': 'Usuario y contraseña requeridos'}), 400

    # Limpiar sesiones expiradas
    try:
        UserSessionModel.cleanup_expired()
    except Exception:
        pass

    user_data = verify_user(username, password)

    if user_data:
        user = User(
            id=user_data['id'],
            username=user_data['username'],
            email=user_data.get('email'),
            full_name=user_data.get('full_name'),
            rol=user_data.get('rol', 'usuario')
        )
        login_user(user)

        # Configurar expiración de sesión según rol
        session.permanent = True
        if user.rol == 'superusuario':
            app.permanent_session_lifetime = SESSION_LIFETIME_SUPERUSUARIO
        elif user.rol == 'administrador':
            app.permanent_session_lifetime = SESSION_LIFETIME_ADMIN
        else:
            app.permanent_session_lifetime = SESSION_LIFETIME_USUARIO

        session['user_id'] = user_data['id']

        # Eliminar sesiones anteriores del usuario
        try:
            UserSessionModel.delete_by_user_id(user_data['id'])
        except Exception:
            pass

        # Crear sesion en BD
        ip_address = get_client_ip()
        session_token = None
        try:
            session_token = UserSessionModel.create(user_data['id'], ip_address)
            if session_token:
                session['session_token'] = session_token
        except Exception:
            pass

        # Verificar si debe cambiar la contraseña
        debe_cambiar = user_data.get('debe_cambiar_password', False)

        if not debe_cambiar and PASSWORD_POLICY['expiration_days'] > 0:
            fecha_pwd = user_data.get('fecha_ultimo_cambio_password')
            if fecha_pwd:
                dias_desde_cambio = (datetime.now() - fecha_pwd).days
                if dias_desde_cambio > PASSWORD_POLICY['expiration_days']:
                    debe_cambiar = True

        # Generar CSRF token
        csrf_token = secrets.token_hex(32)
        session['csrf_token'] = csrf_token

        # Audit log
        try:
            ua_string = request.headers.get('User-Agent', '')
            ua_parsed = parse_user_agent(ua_string)
            AuditModel.log(
                accion=AuditAction.LOGIN,
                user_id=user_data['id'],
                username=user.username,
                recurso='session',
                recurso_id=session_token,
                ip_address=ip_address,
                user_agent=ua_string,
                detalles={'metodo': 'password', 'dispositivo': ua_parsed},
                resultado=AuditResult.SUCCESS
            )
        except Exception:
            pass

        return jsonify({
            'success': True,
            'message': 'Login exitoso',
            'debe_cambiar_password': debe_cambiar,
            'csrf_token': csrf_token,
            'user': {
                'username': user.username,
                'full_name': user.full_name,
                'rol': user.rol
            }
        })

    # Login fallido
    try:
        AuditModel.log(
            accion=AuditAction.LOGIN_FAILED,
            username=username,
            recurso='session',
            ip_address=get_client_ip(),
            user_agent=request.headers.get('User-Agent'),
            detalles={'motivo': 'credenciales_invalidas'},
            resultado=AuditResult.FAILED
        )
    except Exception:
        pass

    return jsonify({'success': False, 'message': 'Credenciales inválidas'}), 401

@app.route('/api/logout', methods=['POST'])
@login_required
def logout():
    try:
        AuditModel.log(
            accion=AuditAction.LOGOUT,
            user_id=current_user.id,
            username=current_user.username,
            recurso='session',
            recurso_id=session.get('session_token'),
            ip_address=get_client_ip(),
            user_agent=request.headers.get('User-Agent'),
            resultado=AuditResult.SUCCESS
        )
    except Exception:
        pass

    try:
        session_token = session.get('session_token')
        if session_token:
            UserSessionModel.delete(session_token)
    except Exception:
        pass

    session.pop('session_token', None)
    session.pop('csrf_token', None)
    logout_user()
    return jsonify({'success': True, 'message': 'Logout exitoso'})

@app.route('/api/current-user')
@login_required
def get_current_user():
    return jsonify({
        'username': current_user.username,
        'full_name': current_user.full_name,
        'email': current_user.email,
        'rol': current_user.rol,
        'debe_cambiar_password': getattr(current_user, 'debe_cambiar_password', False)
    })

@app.route('/api/version')
def get_version():
    return jsonify({'version': APP_VERSION})

@app.route('/api/password-policy')
def password_policy():
    return jsonify(get_policy_info())

@app.route('/api/csrf-token')
@login_required
def get_csrf_token():
    if 'csrf_token' not in session:
        session['csrf_token'] = secrets.token_hex(32)
    return jsonify({'csrf_token': session['csrf_token']})

# ==================== ARCHIVOS ESTÁTICOS ====================

@app.route('/js/<path:filename>')
def serve_js(filename):
    # Archivos públicos (login, register, i18n)
    public_js = ['login.js', 'register.js', 'i18n/i18n.js']
    if filename in public_js or filename.startswith('i18n/'):
        response = send_from_directory(os.path.join(FRONTEND_DIR, 'js'), filename)
    else:
        if not current_user.is_authenticated:
            return jsonify({'error': 'Not authenticated'}), 401
        response = send_from_directory(os.path.join(FRONTEND_DIR, 'js'), filename)

    response.headers['Cache-Control'] = 'no-cache, no-store, must-revalidate'
    response.headers['Pragma'] = 'no-cache'
    response.headers['Expires'] = '0'
    return response

@app.route('/css/styles.css')
def serve_css():
    return send_from_directory(os.path.join(FRONTEND_DIR, 'css'), 'styles.css', mimetype='text/css')

@app.route('/assets/<path:filename>')
def serve_assets(filename):
    return send_from_directory(os.path.join(FRONTEND_DIR, 'assets'), filename)

# ==================== ERROR HANDLERS ====================

@app.errorhandler(429)
def ratelimit_handler(e):
    return jsonify({
        'success': False,
        'message': 'Demasiados intentos. Espera un momento antes de intentar de nuevo.'
    }), 429

@login_manager.unauthorized_handler
def unauthorized():
    if request.path.startswith('/api/'):
        return jsonify({'success': False, 'message': 'No autenticado'}), 401
    return redirect(url_for('login_page'))

# ==================== MAIN ====================

if __name__ == '__main__':
    app.run(host='0.0.0.0', port=5000, debug=True)

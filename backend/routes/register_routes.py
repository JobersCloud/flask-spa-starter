# ============================================
# ARCHIVO: routes/register_routes.py
# Endpoints para registro público de usuarios
# ============================================
from flask import Blueprint, jsonify, request
from werkzeug.security import generate_password_hash
from models.parametros_model import ParametrosModel
from models.email_config_model import EmailConfigModel
from models.audit_model import AuditModel, AuditAction, AuditResult
from config.database import Database
from utils.password_policy import validate_password, get_password_error_message
from datetime import datetime, timedelta
import secrets
import json
import os
import smtplib
from email.mime.multipart import MIMEMultipart
from email.mime.text import MIMEText
from email.utils import formatdate

register_bp = Blueprint('register', __name__, url_prefix='/api')


def get_client_ip():
    """Obtener IP real del cliente, considerando proxies"""
    headers_to_check = [
        'X-Forwarded-For', 'X-Real-IP', 'CF-Connecting-IP',
        'True-Client-IP', 'X-Client-IP'
    ]
    for header in headers_to_check:
        ip = request.headers.get(header)
        if ip:
            if ',' in ip:
                ip = ip.split(',')[0].strip()
            return ip
    return request.remote_addr


# Cargar lista de paises
PAISES_FILE = os.path.join(os.path.dirname(__file__), '..', 'data', 'paises.json')
with open(PAISES_FILE, 'r', encoding='utf-8') as f:
    PAISES = json.load(f)


@register_bp.route('/registro-habilitado', methods=['GET'])
def registro_habilitado():
    """
    Verificar si el registro está habilitado
    ---
    tags:
      - Registro
    responses:
      200:
        description: Estado del registro
        schema:
          type: object
          properties:
            habilitado:
              type: boolean
    """
    habilitado = ParametrosModel.permitir_registro()
    return jsonify({'habilitado': habilitado}), 200


@register_bp.route('/paises', methods=['GET'])
def get_paises():
    """
    Obtener lista de paises
    ---
    tags:
      - Registro
    responses:
      200:
        description: Lista de paises
        schema:
          type: array
          items:
            type: object
            properties:
              nombre:
                type: string
              alfa2:
                type: string
                description: Código ISO 3166-1 alfa-2
              alfa3:
                type: string
                description: Código ISO 3166-1 alfa-3
    """
    return jsonify(PAISES), 200


@register_bp.route('/register', methods=['POST'])
def register():
    """
    Registrar nuevo usuario
    ---
    tags:
      - Registro
    parameters:
      - in: body
        name: body
        required: true
        schema:
          type: object
          required:
            - username
            - password
            - email
            - pais
            - full_name
          properties:
            username:
              type: string
              example: usuario1
            password:
              type: string
              example: mipassword123
            email:
              type: string
              example: usuario@email.com
            pais:
              type: string
              example: ES
            full_name:
              type: string
              example: Juan Garcia
    responses:
      201:
        description: Usuario registrado, pendiente verificación
      400:
        description: Error en los datos
      403:
        description: Registro no permitido
      409:
        description: Usuario o email ya existe
    """
    # Verificar si el registro está habilitado
    if not ParametrosModel.permitir_registro():
        return jsonify({
            'success': False,
            'message': 'El registro de usuarios no está habilitado'
        }), 403

    data = request.get_json()

    # Validar campos requeridos
    required = ['username', 'password', 'email', 'pais', 'full_name']
    for field in required:
        if not data.get(field):
            return jsonify({
                'success': False,
                'message': f'El campo {field} es requerido'
            }), 400

    username = data['username'].strip().lower()
    password = data['password']
    email = data['email'].strip().lower()
    pais = data['pais']
    full_name = data['full_name'].strip()

    # Validar contraseña contra política de complejidad
    is_valid, pwd_errors = validate_password(password)
    if not is_valid:
        return jsonify({
            'success': False,
            'message': get_password_error_message(pwd_errors),
            'password_errors': pwd_errors
        }), 400

    # Validar email
    if '@' not in email or '.' not in email:
        return jsonify({
            'success': False,
            'message': 'Email inválido'
        }), 400

    # Validar país (usando código alfa2)
    if not any(p['alfa2'] == pais for p in PAISES):
        return jsonify({
            'success': False,
            'message': 'País inválido'
        }), 400

    conn = Database.get_connection()
    cursor = conn.cursor()

    try:
        # Verificar si el usuario ya existe
        cursor.execute("SELECT id FROM users WHERE username = ?", (username,))
        if cursor.fetchone():
            return jsonify({
                'success': False,
                'message': 'El nombre de usuario ya está en uso'
            }), 409

        # Verificar si el email ya existe
        cursor.execute("SELECT id FROM users WHERE email = ?", (email,))
        if cursor.fetchone():
            return jsonify({
                'success': False,
                'message': 'El email ya está registrado'
            }), 409

        # Generar token de verificación
        token = secrets.token_urlsafe(32)
        token_expiracion = datetime.now() + timedelta(hours=24)

        # Crear usuario (inactivo hasta verificar email)
        password_hash = generate_password_hash(password)
        cursor.execute("""
            INSERT INTO users (username, password_hash, email, full_name, pais, active, email_verificado, token_verificacion, token_expiracion)
            OUTPUT INSERTED.id
            VALUES (?, ?, ?, ?, ?, 0, 0, ?, ?)
        """, (username, password_hash, email, full_name, pais, token, token_expiracion))

        user_id = cursor.fetchone()[0]
        conn.commit()
        print(f"Usuario {username} (id: {user_id}) registrado")

        # Log de auditoría - registro exitoso
        try:
            AuditModel.log(
                accion=AuditAction.USER_REGISTER,
                user_id=user_id,
                username=username,
                recurso='user',
                recurso_id=str(user_id),
                ip_address=get_client_ip(),
                user_agent=request.headers.get('User-Agent'),
                detalles={'email': email, 'full_name': full_name, 'pais': pais},
                resultado=AuditResult.SUCCESS
            )
        except Exception as e:
            print(f"Warning: No se pudo registrar audit log: {e}")

        # Enviar email de verificación
        try:
            enviar_email_verificacion(email, full_name, token)
        except Exception as e:
            print(f"Error al enviar email de verificación: {e}")
            # No fallar el registro si el email no se envía
            return jsonify({
                'success': True,
                'message': 'Usuario registrado. Error al enviar email de verificación, contacta al administrador.',
                'email_enviado': False
            }), 201

        return jsonify({
            'success': True,
            'message': 'Usuario registrado. Revisa tu email para verificar tu cuenta.',
            'email_enviado': True
        }), 201

    except Exception as e:
        conn.rollback()
        return jsonify({
            'success': False,
            'message': f'Error al registrar usuario: {str(e)}'
        }), 500
    finally:
        cursor.close()
        conn.close()


@register_bp.route('/resend-verification', methods=['POST'])
def resend_verification():
    """
    Reenviar email de verificación
    ---
    tags:
      - Registro
    parameters:
      - in: body
        name: body
        required: true
        schema:
          type: object
          required:
            - email
          properties:
            email:
              type: string
              example: usuario@email.com
    responses:
      200:
        description: Email reenviado
      400:
        description: Email no encontrado o ya verificado
      429:
        description: Demasiados intentos
    """
    data = request.get_json()
    email = data.get('email', '').strip().lower()

    if not email:
        return jsonify({
            'success': False,
            'message': 'Email requerido'
        }), 400

    conn = Database.get_connection()
    cursor = conn.cursor()

    try:
        # Buscar usuario con email no verificado
        cursor.execute("""
            SELECT id, username, full_name, token_verificacion, token_expiracion FROM users
            WHERE email = ? AND email_verificado = 0
        """, (email,))

        row = cursor.fetchone()

        if not row:
            return jsonify({
                'success': False,
                'message': 'No se encontró una cuenta pendiente de verificación con ese email'
            }), 400

        user_id, username, full_name, old_token, old_expiracion = row

        # Generar nuevo token (por seguridad)
        new_token = secrets.token_urlsafe(32)
        new_expiracion = datetime.now() + timedelta(hours=24)

        # Actualizar token
        cursor.execute("""
            UPDATE users
            SET token_verificacion = ?, token_expiracion = ?
            WHERE id = ?
        """, (new_token, new_expiracion, user_id))

        conn.commit()

        # Reenviar email
        try:
            enviar_email_verificacion(email, full_name, new_token)

            # Log de auditoría - reenvío exitoso
            try:
                AuditModel.log(
                    accion=AuditAction.USER_RESEND_VERIFICATION,
                    user_id=user_id,
                    username=username,
                    recurso='user',
                    recurso_id=str(user_id),
                    ip_address=get_client_ip(),
                    user_agent=request.headers.get('User-Agent'),
                    detalles={'email': email, 'full_name': full_name},
                    resultado=AuditResult.SUCCESS
                )
            except Exception as e:
                print(f"Warning: No se pudo registrar audit log: {e}")

            return jsonify({
                'success': True,
                'message': 'Email de verificación reenviado. Revisa tu bandeja de entrada.'
            }), 200
        except Exception as e:
            error_msg = str(e)
            print(f"Error al reenviar email: {error_msg}")

            # Mensajes de error mas específicos
            if "No hay configuración de email activa" in error_msg:
                user_message = 'No hay servidor de correo configurado. Contacte con el administrador.'
            elif "autenticación SMTP" in error_msg.lower() or "authentication" in error_msg.lower():
                user_message = 'Error de autenticación del servidor de correo. Contacte con el administrador.'
            elif "timeout" in error_msg.lower() or "timed out" in error_msg.lower():
                user_message = 'El servidor de correo no responde. Inténtelo más tarde.'
            else:
                user_message = 'Error al enviar el email. Por favor, inténtelo más tarde.'

            return jsonify({
                'success': False,
                'message': user_message
            }), 500

    except Exception as e:
        conn.rollback()
        return jsonify({
            'success': False,
            'message': f'Error al reenviar verificación: {str(e)}'
        }), 500
    finally:
        cursor.close()
        conn.close()


@register_bp.route('/verify-email', methods=['GET'])
def verify_email():
    """
    Verificar email con token
    ---
    tags:
      - Registro
    parameters:
      - name: token
        in: query
        type: string
        required: true
        description: Token de verificación
    responses:
      200:
        description: Email verificado
      400:
        description: Token inválido o expirado
    """
    token = request.args.get('token')

    if not token:
        return jsonify({
            'success': False,
            'message': 'Token requerido'
        }), 400

    conn = Database.get_connection()
    cursor = conn.cursor()

    try:
        # Buscar usuario con el token
        cursor.execute("""
            SELECT id, username, email, full_name, token_expiracion FROM users
            WHERE token_verificacion = ? AND email_verificado = 0
        """, (token,))

        row = cursor.fetchone()

        if not row:
            return jsonify({
                'success': False,
                'message': 'Token inválido o ya utilizado'
            }), 400

        user_id, username, email, full_name, token_expiracion = row

        # Verificar si el token ha expirado
        if token_expiracion and datetime.now() > token_expiracion:
            return jsonify({
                'success': False,
                'message': 'El token ha expirado. Solicita un nuevo registro.'
            }), 400

        # Activar usuario
        cursor.execute("""
            UPDATE users
            SET active = 1, email_verificado = 1, token_verificacion = NULL, token_expiracion = NULL
            WHERE id = ?
        """, (user_id,))

        conn.commit()

        # Log de auditoría - verificación exitosa
        try:
            AuditModel.log(
                accion=AuditAction.USER_EMAIL_VERIFY,
                user_id=user_id,
                username=username,
                recurso='user',
                recurso_id=str(user_id),
                ip_address=get_client_ip(),
                user_agent=request.headers.get('User-Agent'),
                detalles={'email': email, 'full_name': full_name},
                resultado=AuditResult.SUCCESS
            )
        except Exception as e:
            print(f"Warning: No se pudo registrar audit log: {e}")

        # Enviar email de bienvenida
        try:
            enviar_email_bienvenida(email, full_name)
            print(f"Email de bienvenida enviado a {email}")
        except Exception as e:
            print(f"Error al enviar email de bienvenida: {e}")
            # No fallar la verificación si el email de bienvenida no se envía

        return jsonify({
            'success': True,
            'message': 'Email verificado correctamente. Ya puedes iniciar sesión.'
        }), 200

    except Exception as e:
        conn.rollback()
        return jsonify({
            'success': False,
            'message': f'Error al verificar email: {str(e)}'
        }), 500
    finally:
        cursor.close()
        conn.close()


@register_bp.route('/forgot-password', methods=['POST'])
def forgot_password():
    """
    Solicitar recuperación de contraseña por email
    ---
    tags:
      - Registro
    parameters:
      - in: body
        name: body
        required: true
        schema:
          type: object
          required:
            - email
          properties:
            email:
              type: string
              example: usuario@email.com
    responses:
      200:
        description: Instrucciones enviadas (siempre responde OK para evitar enumeración)
    """
    data = request.get_json()
    email = data.get('email', '').strip().lower()

    if not email:
        return jsonify({
            'success': False,
            'message': 'Email requerido'
        }), 400

    # Respuesta genérica para evitar enumeración de usuarios
    generic_response = {
        'success': True,
        'message': 'Si el email existe en nuestro sistema, recibirás instrucciones para restablecer tu contraseña.'
    }

    conn = Database.get_connection()
    cursor = conn.cursor()

    try:
        # Buscar usuario activo con ese email
        cursor.execute("""
            SELECT id, username, full_name FROM users
            WHERE email = ? AND active = 1
        """, (email,))

        row = cursor.fetchone()

        if not row:
            # No revelar si el email existe o no
            return jsonify(generic_response), 200

        user_id, username, full_name = row

        # Generar token de reset (reutilizar columnas token_verificacion/token_expiracion)
        token = secrets.token_urlsafe(32)
        token_expiracion = datetime.now() + timedelta(hours=1)  # 1 hora (mas corto que verificación)

        cursor.execute("""
            UPDATE users
            SET token_verificacion = ?, token_expiracion = ?
            WHERE id = ?
        """, (token, token_expiracion, user_id))

        conn.commit()

        # Enviar email de recuperación
        try:
            enviar_email_reset_password(email, full_name, username, token)
        except Exception as e:
            print(f"Error al enviar email de recuperación: {e}")
            # No revelar el error al usuario
            return jsonify(generic_response), 200

        # Log de auditoría
        try:
            AuditModel.log(
                accion=AuditAction.PASSWORD_RESET_REQUEST,
                user_id=user_id,
                username=username,
                recurso='user',
                recurso_id=str(user_id),
                ip_address=get_client_ip(),
                user_agent=request.headers.get('User-Agent'),
                detalles={'email': email},
                resultado=AuditResult.SUCCESS
            )
        except Exception as e:
            print(f"Warning: No se pudo registrar audit log: {e}")

        return jsonify(generic_response), 200

    except Exception as e:
        conn.rollback()
        print(f"Error en forgot_password: {e}")
        return jsonify(generic_response), 200
    finally:
        cursor.close()
        conn.close()


@register_bp.route('/reset-password', methods=['POST'])
def reset_password():
    """
    Restablecer contraseña con token
    ---
    tags:
      - Registro
    parameters:
      - in: body
        name: body
        required: true
        schema:
          type: object
          required:
            - token
            - new_password
          properties:
            token:
              type: string
            new_password:
              type: string
    responses:
      200:
        description: Contraseña cambiada correctamente
      400:
        description: Token inválido o expirado
    """
    data = request.get_json()
    token = data.get('token', '').strip()
    new_password = data.get('new_password', '')

    if not token or not new_password:
        return jsonify({
            'success': False,
            'message': 'Token y nueva contraseña son requeridos'
        }), 400

    # Validar contraseña contra política de complejidad
    is_valid, pwd_errors = validate_password(new_password)
    if not is_valid:
        return jsonify({
            'success': False,
            'message': get_password_error_message(pwd_errors),
            'password_errors': pwd_errors
        }), 400

    conn = Database.get_connection()
    cursor = conn.cursor()

    try:
        # Buscar usuario por token
        cursor.execute("""
            SELECT id, username, email, full_name, token_expiracion FROM users
            WHERE token_verificacion = ? AND active = 1
        """, (token,))

        row = cursor.fetchone()

        if not row:
            return jsonify({
                'success': False,
                'message': 'El enlace no es válido o ya ha sido utilizado.'
            }), 400

        user_id, username, email, full_name, token_expiracion = row

        # Verificar expiración
        if token_expiracion and datetime.now() > token_expiracion:
            return jsonify({
                'success': False,
                'message': 'El enlace ha expirado. Solicita uno nuevo.'
            }), 400

        # Cambiar contraseña
        password_hash = generate_password_hash(new_password)
        cursor.execute("""
            UPDATE users
            SET password_hash = ?, token_verificacion = NULL, token_expiracion = NULL, debe_cambiar_password = 0
            WHERE id = ?
        """, (password_hash, user_id))

        # Actualizar fecha_ultimo_cambio_password (puede no existir la columna)
        try:
            cursor.execute("""
                UPDATE users SET fecha_ultimo_cambio_password = GETDATE() WHERE id = ?
            """, (user_id,))
        except Exception:
            pass  # Columna no existe aún

        conn.commit()

        # Log de auditoría
        try:
            AuditModel.log(
                accion=AuditAction.PASSWORD_CHANGE,
                user_id=user_id,
                username=username,
                recurso='user',
                recurso_id=str(user_id),
                ip_address=get_client_ip(),
                user_agent=request.headers.get('User-Agent'),
                detalles={'method': 'reset_token', 'email': email},
                resultado=AuditResult.SUCCESS
            )
        except Exception as e:
            print(f"Warning: No se pudo registrar audit log: {e}")

        # Enviar email de confirmación
        try:
            enviar_email_confirmacion_reset(email, full_name or username)
        except Exception as e:
            print(f"No se pudo enviar email de confirmación: {e}")

        return jsonify({
            'success': True,
            'message': 'Contraseña cambiada correctamente. Ya puedes iniciar sesión.'
        }), 200

    except Exception as e:
        conn.rollback()
        return jsonify({
            'success': False,
            'message': f'Error al restablecer contraseña: {str(e)}'
        }), 500
    finally:
        cursor.close()
        conn.close()


# ============================================
# Funciones auxiliares de email
# ============================================

def get_base_url():
    """
    Obtiene la URL base correcta detectando automáticamente el protocolo.
    Prioridad:
    1. Variable de entorno BASE_URL (si está configurada)
    2. Headers de proxy X-Forwarded-Proto/Host
    3. request.url_root como fallback
    """
    # 1. Variable de entorno tiene prioridad máxima
    base_url_env = os.environ.get('BASE_URL')
    if base_url_env:
        return base_url_env.rstrip('/')

    # 2. Detectar desde headers de proxy o request
    proto = request.headers.get('X-Forwarded-Proto', request.scheme)
    host = request.headers.get('X-Forwarded-Host', request.host)

    return f"{proto}://{host}"


def enviar_email_verificacion(email, nombre, token):
    """Envía el email de verificación"""
    email_config = EmailConfigModel.get_active_config()

    if not email_config:
        raise Exception("No hay configuración de email activa")

    # Construir URL de verificación
    base_url = get_base_url()
    verify_url = f"{base_url}/verificar-email?token={token}"

    msg = MIMEMultipart()
    msg['From'] = f"Sistema <{email_config['email_from']}>"
    msg['To'] = email
    msg['Subject'] = "Verifica tu cuenta"
    msg['Date'] = formatdate(localtime=True)
    msg['Message-ID'] = f"<{secrets.token_urlsafe(16)}@app.local>"
    msg['Reply-To'] = email_config['email_from']
    msg['X-Priority'] = '1'

    body = f"""
    <!DOCTYPE html>
    <html lang="es">
        <head>
            <meta charset="UTF-8">
            <meta name="viewport" content="width=device-width, initial-scale=1.0">
        </head>
        <body style="margin: 0; padding: 0; font-family: 'Segoe UI', Tahoma, Geneva, Verdana, sans-serif; background: linear-gradient(180deg, #1a1a2e 0%, #16213e 100%); min-height: 100vh;">
            <table role="presentation" width="100%" cellspacing="0" cellpadding="0" style="padding: 40px 20px;">
                <tr>
                    <td align="center">
                        <!-- Tarjeta principal -->
                        <table role="presentation" width="600" cellspacing="0" cellpadding="0" style="max-width: 600px; background-color: #ffffff; border-radius: 24px; overflow: hidden; box-shadow: 0 25px 50px rgba(0,0,0,0.3);">
                            <!-- Header con icono -->
                            <tr>
                                <td style="background: linear-gradient(135deg, #FF4338 0%, #FF6B5B 50%, #D32F2F 100%); padding: 60px 40px; text-align: center;">
                                    <div style="width: 100px; height: 100px; background: rgba(255,255,255,0.2); border-radius: 50%; margin: 0 auto 25px; display: inline-block; line-height: 100px; border: 2px solid rgba(255,255,255,0.3);">
                                        <span style="font-size: 50px; color: #ffffff;">&#9993;</span>
                                    </div>
                                    <h1 style="color: #ffffff; margin: 0; font-size: 32px; font-weight: 700;">Verifica tu Email</h1>
                                    <p style="color: rgba(255,255,255,0.95); margin: 15px 0 0; font-size: 17px; font-weight: 300;">Est&#225;s a un solo clic de comenzar</p>
                                </td>
                            </tr>
                            <!-- Contenido principal -->
                            <tr>
                                <td style="padding: 50px 45px;">
                                    <p style="color: #1a1a2e; font-size: 20px; margin: 0 0 25px; line-height: 1.5;">
                                        Hola <strong style="color: #FF4338;">{nombre}</strong>
                                    </p>
                                    <p style="color: #4a4a68; font-size: 16px; margin: 0 0 35px; line-height: 1.8;">
                                        Gracias por registrarte. Para activar tu cuenta, haz clic en el bot&#243;n de abajo.
                                    </p>
                                    <!-- Boton CTA -->
                                    <table role="presentation" width="100%" cellspacing="0" cellpadding="0">
                                        <tr>
                                            <td align="center" style="padding: 15px 0 40px;">
                                                <a href="{verify_url}" style="display: inline-block; background-color: #FF4338; color: #ffffff; padding: 20px 60px; text-decoration: none; border-radius: 50px; font-size: 17px; font-weight: 600;">
                                                    &#10003; &nbsp; Verificar mi cuenta
                                                </a>
                                            </td>
                                        </tr>
                                    </table>
                                    <!-- Separador -->
                                    <div style="height: 1px; background: linear-gradient(90deg, transparent, #e5e7eb, transparent); margin: 10px 0 30px;"></div>
                                    <!-- Info adicional -->
                                    <div style="background: linear-gradient(135deg, #f8f9fc 0%, #eef1f5 100%); border-radius: 16px; padding: 25px 30px; border: 1px solid #e5e7eb;">
                                        <p style="color: #6b7280; font-size: 14px; margin: 0 0 15px; line-height: 1.6;">
                                            <strong style="color: #4a4a68;">&#128279; Link alternativo</strong><br>
                                            Si el bot&#243;n no funciona, copia y pega este enlace:
                                        </p>
                                        <p style="color: #FF4338; font-size: 12px; margin: 0; word-break: break-all; background-color: #ffffff; padding: 15px; border-radius: 10px; border: 1px dashed #FF4338; font-family: monospace;">
                                            {verify_url}
                                        </p>
                                    </div>
                                    <!-- Aviso de expiracion -->
                                    <div style="margin-top: 30px; padding: 20px 25px; border-radius: 12px; background: linear-gradient(135deg, #fff5f5 0%, #ffe5e5 100%); border-left: 5px solid #FF4338;">
                                        <p style="color: #991b1b; font-size: 14px; margin: 0; font-weight: 500;">
                                            &#9200; <strong>Importante:</strong> Este enlace expira en <strong>24 horas</strong>.
                                        </p>
                                    </div>
                                </td>
                            </tr>
                            <!-- Footer -->
                            <tr>
                                <td style="background: linear-gradient(180deg, #f8f9fc 0%, #eef1f5 100%); padding: 35px 40px; border-top: 1px solid #e5e7eb;">
                                    <table role="presentation" width="100%" cellspacing="0" cellpadding="0">
                                        <tr>
                                            <td align="center">
                                                <p style="color: #9ca3af; font-size: 13px; margin: 0 0 15px;">
                                                    &#128274; Si no solicitaste esta cuenta, ignora este mensaje.
                                                </p>
                                                <div style="height: 1px; background: linear-gradient(90deg, transparent, #d1d5db, transparent); margin: 15px 0;"></div>
                                                <p style="color: #b0b0b0; font-size: 11px; margin: 0;">
                                                    &copy; {datetime.now().year} Sistema de Gesti&#243;n &bull; Todos los derechos reservados
                                                </p>
                                            </td>
                                        </tr>
                                    </table>
                                </td>
                            </tr>
                        </table>
                        <!-- Texto legal exterior -->
                        <p style="color: rgba(255,255,255,0.5); font-size: 11px; margin: 30px 0 0; text-align: center; max-width: 450px;">
                            Este es un mensaje autom&#225;tico. Por favor, no respondas a este correo.
                        </p>
                    </td>
                </tr>
            </table>
        </body>
    </html>
    """

    msg.attach(MIMEText(body, 'html'))

    # Enviar email
    try:
        print(f"Intentando enviar email de verificación a: {email}")

        if email_config['smtp_port'] == 465:
            server = smtplib.SMTP_SSL(email_config['smtp_server'], email_config['smtp_port'])
        else:
            server = smtplib.SMTP(email_config['smtp_server'], email_config['smtp_port'])
            server.starttls()

        server.login(email_config['email_from'], email_config['email_password'])
        server.send_message(msg)
        print(f"Email de verificación enviado a {email}")
        server.quit()
    except smtplib.SMTPAuthenticationError as e:
        print(f"Error de autenticación SMTP: {e}")
        raise Exception(f"Error de autenticación SMTP: {e}")
    except smtplib.SMTPException as e:
        print(f"Error SMTP: {e}")
        raise Exception(f"Error SMTP: {e}")
    except Exception as e:
        print(f"Error general al enviar email: {e}")
        raise


def enviar_email_bienvenida(email, nombre):
    """Envía el email de bienvenida tras verificar la cuenta"""
    email_config = EmailConfigModel.get_active_config()

    if not email_config:
        raise Exception("No hay configuración de email activa")

    # Construir URL del login
    base_url = get_base_url()
    login_url = f"{base_url}/login"

    msg = MIMEMultipart()
    msg['From'] = f"Sistema <{email_config['email_from']}>"
    msg['To'] = email
    msg['Subject'] = "Cuenta activada!"
    msg['Date'] = formatdate(localtime=True)
    msg['Message-ID'] = f"<{secrets.token_urlsafe(16)}@app.local>"
    msg['Reply-To'] = email_config['email_from']

    body = f"""
    <!DOCTYPE html>
    <html lang="es">
        <head>
            <meta charset="UTF-8">
            <meta name="viewport" content="width=device-width, initial-scale=1.0">
        </head>
        <body style="margin: 0; padding: 0; font-family: 'Segoe UI', Tahoma, Geneva, Verdana, sans-serif; background: linear-gradient(180deg, #0f172a 0%, #1e293b 100%); min-height: 100vh;">
            <table role="presentation" width="100%" cellspacing="0" cellpadding="0" style="padding: 40px 20px;">
                <tr>
                    <td align="center">
                        <!-- Tarjeta principal -->
                        <table role="presentation" width="600" cellspacing="0" cellpadding="0" style="max-width: 600px; background-color: #ffffff; border-radius: 24px; overflow: hidden; box-shadow: 0 25px 50px rgba(0,0,0,0.3);">
                            <!-- Header con celebracion -->
                            <tr>
                                <td style="background: linear-gradient(135deg, #10B981 0%, #34D399 50%, #059669 100%); padding: 60px 40px; text-align: center;">
                                    <div style="width: 100px; height: 100px; background: rgba(255,255,255,0.25); border-radius: 50%; margin: 0 auto 25px; display: inline-block; line-height: 100px; border: 3px solid rgba(255,255,255,0.4);">
                                        <span style="font-size: 55px; color: #ffffff;">&#10003;</span>
                                    </div>
                                    <h1 style="color: #ffffff; margin: 0; font-size: 32px; font-weight: 700;">&#127881; Cuenta Activada!</h1>
                                    <p style="color: rgba(255,255,255,0.95); margin: 15px 0 0; font-size: 17px; font-weight: 300;">Tu verificaci&#243;n se ha completado con &#233;xito</p>
                                </td>
                            </tr>
                            <!-- Contenido principal -->
                            <tr>
                                <td style="padding: 50px 45px;">
                                    <p style="color: #1a1a2e; font-size: 20px; margin: 0 0 25px; line-height: 1.5;">
                                        Hola <strong style="color: #10B981;">{nombre}</strong>
                                    </p>
                                    <p style="color: #4a4a68; font-size: 16px; margin: 0 0 35px; line-height: 1.8;">
                                        Tu cuenta ha sido verificada y activada correctamente.
                                        Ya puedes acceder al sistema con tus credenciales.
                                    </p>
                                    <!-- Boton CTA -->
                                    <table role="presentation" width="100%" cellspacing="0" cellpadding="0">
                                        <tr>
                                            <td align="center" style="padding: 15px 0 40px;">
                                                <a href="{login_url}" style="display: inline-block; background-color: #10B981; color: #ffffff; padding: 20px 60px; text-decoration: none; border-radius: 50px; font-size: 17px; font-weight: 600;">
                                                    &#128640; &nbsp; Acceder al Sistema
                                                </a>
                                            </td>
                                        </tr>
                                    </table>
                                </td>
                            </tr>
                            <!-- Footer -->
                            <tr>
                                <td style="background: linear-gradient(180deg, #f8f9fc 0%, #eef1f5 100%); padding: 35px 40px; border-top: 1px solid #e5e7eb;">
                                    <table role="presentation" width="100%" cellspacing="0" cellpadding="0">
                                        <tr>
                                            <td align="center">
                                                <div style="height: 1px; background: linear-gradient(90deg, transparent, #d1d5db, transparent); margin: 0 0 15px;"></div>
                                                <p style="color: #b0b0b0; font-size: 11px; margin: 0;">
                                                    &copy; {datetime.now().year} Sistema de Gesti&#243;n &bull; Todos los derechos reservados
                                                </p>
                                            </td>
                                        </tr>
                                    </table>
                                </td>
                            </tr>
                        </table>
                        <!-- Texto legal exterior -->
                        <p style="color: rgba(255,255,255,0.5); font-size: 11px; margin: 30px 0 0; text-align: center; max-width: 450px;">
                            Este es un mensaje autom&#225;tico. Por favor, no respondas a este correo.
                        </p>
                    </td>
                </tr>
            </table>
        </body>
    </html>
    """

    msg.attach(MIMEText(body, 'html'))

    # Enviar email
    try:
        print(f"Enviando email de bienvenida a: {email}")

        if email_config['smtp_port'] == 465:
            server = smtplib.SMTP_SSL(email_config['smtp_server'], email_config['smtp_port'])
        else:
            server = smtplib.SMTP(email_config['smtp_server'], email_config['smtp_port'])
            server.starttls()

        server.login(email_config['email_from'], email_config['email_password'])
        server.send_message(msg)
        print(f"Email de bienvenida enviado a {email}")
        server.quit()
    except Exception as e:
        print(f"Error al enviar email de bienvenida: {e}")
        raise


def enviar_email_reset_password(email, nombre, username, token):
    """Envía el email de recuperación de contraseña"""
    email_config = EmailConfigModel.get_active_config()

    if not email_config:
        raise Exception("No hay configuración de email activa")

    # Construir URL de reset
    base_url = get_base_url()
    reset_url = f"{base_url}/reset-password?token={token}"

    msg = MIMEMultipart()
    msg['From'] = f"Sistema <{email_config['email_from']}>"
    msg['To'] = email
    msg['Subject'] = "Restablecer contraseña"
    msg['Date'] = formatdate(localtime=True)
    msg['Message-ID'] = f"<{secrets.token_urlsafe(16)}@app.local>"
    msg['Reply-To'] = email_config['email_from']
    msg['X-Priority'] = '1'

    body = f"""
    <!DOCTYPE html>
    <html lang="es">
        <head>
            <meta charset="UTF-8">
            <meta name="viewport" content="width=device-width, initial-scale=1.0">
        </head>
        <body style="margin: 0; padding: 0; font-family: 'Segoe UI', Tahoma, Geneva, Verdana, sans-serif; background: linear-gradient(180deg, #1a1a2e 0%, #16213e 100%); min-height: 100vh;">
            <table role="presentation" width="100%" cellspacing="0" cellpadding="0" style="padding: 40px 20px;">
                <tr>
                    <td align="center">
                        <!-- Tarjeta principal -->
                        <table role="presentation" width="600" cellspacing="0" cellpadding="0" style="max-width: 600px; background-color: #ffffff; border-radius: 24px; overflow: hidden; box-shadow: 0 25px 50px rgba(0,0,0,0.3);">
                            <!-- Header -->
                            <tr>
                                <td style="background: linear-gradient(135deg, #FF9800 0%, #FFB74D 50%, #E65100 100%); padding: 60px 40px; text-align: center;">
                                    <div style="width: 100px; height: 100px; background: rgba(255,255,255,0.2); border-radius: 50%; margin: 0 auto 25px; display: inline-block; line-height: 100px; border: 2px solid rgba(255,255,255,0.3);">
                                        <span style="font-size: 50px; color: #ffffff;">&#128274;</span>
                                    </div>
                                    <h1 style="color: #ffffff; margin: 0; font-size: 32px; font-weight: 700;">Restablecer Contrase&#241;a</h1>
                                    <p style="color: rgba(255,255,255,0.95); margin: 15px 0 0; font-size: 17px; font-weight: 300;">Hemos recibido tu solicitud</p>
                                </td>
                            </tr>
                            <!-- Contenido principal -->
                            <tr>
                                <td style="padding: 50px 45px;">
                                    <p style="color: #1a1a2e; font-size: 20px; margin: 0 0 25px; line-height: 1.5;">
                                        Hola <strong style="color: #FF9800;">{nombre}</strong>
                                    </p>
                                    <div style="background: #f0f4ff; border-radius: 10px; padding: 15px 20px; margin: 0 0 25px; border: 1px solid #d0d9f0;">
                                        <p style="color: #4a4a68; font-size: 14px; margin: 0;">
                                            &#128100; Tu nombre de usuario es: <strong style="color: #1a1a2e; font-size: 16px;">{username}</strong>
                                        </p>
                                    </div>
                                    <p style="color: #4a4a68; font-size: 16px; margin: 0 0 35px; line-height: 1.8;">
                                        Haz clic en el bot&#243;n de abajo para crear una nueva contrase&#241;a.
                                    </p>
                                    <!-- Boton CTA -->
                                    <table role="presentation" width="100%" cellspacing="0" cellpadding="0">
                                        <tr>
                                            <td align="center" style="padding: 15px 0 40px;">
                                                <a href="{reset_url}" style="display: inline-block; background-color: #FF9800; color: #ffffff; padding: 20px 60px; text-decoration: none; border-radius: 50px; font-size: 17px; font-weight: 600;">
                                                    &#128274; &nbsp; Restablecer contrase&#241;a
                                                </a>
                                            </td>
                                        </tr>
                                    </table>
                                    <!-- Separador -->
                                    <div style="height: 1px; background: linear-gradient(90deg, transparent, #e5e7eb, transparent); margin: 10px 0 30px;"></div>
                                    <!-- Info adicional -->
                                    <div style="background: linear-gradient(135deg, #f8f9fc 0%, #eef1f5 100%); border-radius: 16px; padding: 25px 30px; border: 1px solid #e5e7eb;">
                                        <p style="color: #6b7280; font-size: 14px; margin: 0 0 15px; line-height: 1.6;">
                                            <strong style="color: #4a4a68;">&#128279; Link alternativo</strong><br>
                                            Si el bot&#243;n no funciona, copia y pega este enlace:
                                        </p>
                                        <p style="color: #FF9800; font-size: 12px; margin: 0; word-break: break-all; background-color: #ffffff; padding: 15px; border-radius: 10px; border: 1px dashed #FF9800; font-family: monospace;">
                                            {reset_url}
                                        </p>
                                    </div>
                                    <!-- Aviso de expiracion -->
                                    <div style="margin-top: 30px; padding: 20px 25px; border-radius: 12px; background: linear-gradient(135deg, #fff8e1 0%, #ffecb3 100%); border-left: 5px solid #FF9800;">
                                        <p style="color: #e65100; font-size: 14px; margin: 0; font-weight: 500;">
                                            &#9200; <strong>Importante:</strong> Este enlace expira en <strong>1 hora</strong>. Si no solicitaste este cambio, ignora este mensaje.
                                        </p>
                                    </div>
                                </td>
                            </tr>
                            <!-- Footer -->
                            <tr>
                                <td style="background: linear-gradient(180deg, #f8f9fc 0%, #eef1f5 100%); padding: 35px 40px; border-top: 1px solid #e5e7eb;">
                                    <table role="presentation" width="100%" cellspacing="0" cellpadding="0">
                                        <tr>
                                            <td align="center">
                                                <p style="color: #9ca3af; font-size: 13px; margin: 0 0 15px;">
                                                    &#128274; Si no solicitaste restablecer tu contrase&#241;a, ignora este mensaje.
                                                </p>
                                                <div style="height: 1px; background: linear-gradient(90deg, transparent, #d1d5db, transparent); margin: 15px 0;"></div>
                                                <p style="color: #b0b0b0; font-size: 11px; margin: 0;">
                                                    &copy; {datetime.now().year} Sistema de Gesti&#243;n &bull; Todos los derechos reservados
                                                </p>
                                            </td>
                                        </tr>
                                    </table>
                                </td>
                            </tr>
                        </table>
                        <!-- Texto legal exterior -->
                        <p style="color: rgba(255,255,255,0.5); font-size: 11px; margin: 30px 0 0; text-align: center; max-width: 450px;">
                            Este es un mensaje autom&#225;tico. Por favor, no respondas a este correo.
                        </p>
                    </td>
                </tr>
            </table>
        </body>
    </html>
    """

    msg.attach(MIMEText(body, 'html'))

    # Enviar email
    try:
        print(f"Enviando email de recuperación a: {email}")

        if email_config['smtp_port'] == 465:
            server = smtplib.SMTP_SSL(email_config['smtp_server'], email_config['smtp_port'])
        else:
            server = smtplib.SMTP(email_config['smtp_server'], email_config['smtp_port'])
            server.starttls()

        server.login(email_config['email_from'], email_config['email_password'])
        server.send_message(msg)
        print(f"Email de recuperación enviado a {email}")
        server.quit()
    except Exception as e:
        print(f"Error al enviar email de recuperación: {e}")
        raise


def enviar_email_confirmacion_reset(email, nombre):
    """Envía email de confirmación tras cambiar contraseña exitosamente"""
    email_config = EmailConfigModel.get_active_config()

    if not email_config:
        raise Exception("No hay configuración de email activa")

    base_url = get_base_url()
    login_url = f"{base_url}/login"

    msg = MIMEMultipart()
    msg['From'] = f"Sistema <{email_config['email_from']}>"
    msg['To'] = email
    msg['Subject'] = "Contraseña cambiada correctamente"
    msg['Date'] = formatdate(localtime=True)
    msg['Message-ID'] = f"<{secrets.token_urlsafe(16)}@app.local>"
    msg['Reply-To'] = email_config['email_from']

    body = f"""
    <!DOCTYPE html>
    <html lang="es">
        <head>
            <meta charset="UTF-8">
            <meta name="viewport" content="width=device-width, initial-scale=1.0">
        </head>
        <body style="margin: 0; padding: 0; font-family: 'Segoe UI', Tahoma, Geneva, Verdana, sans-serif; background: linear-gradient(180deg, #1a1a2e 0%, #16213e 100%); min-height: 100vh;">
            <table role="presentation" width="100%" cellspacing="0" cellpadding="0" style="padding: 40px 20px;">
                <tr>
                    <td align="center">
                        <!-- Tarjeta principal -->
                        <table role="presentation" width="600" cellspacing="0" cellpadding="0" style="max-width: 600px; background-color: #ffffff; border-radius: 24px; overflow: hidden; box-shadow: 0 25px 50px rgba(0,0,0,0.3);">
                            <!-- Header -->
                            <tr>
                                <td style="background: linear-gradient(135deg, #4CAF50 0%, #81C784 50%, #2E7D32 100%); padding: 60px 40px; text-align: center;">
                                    <div style="width: 100px; height: 100px; background: rgba(255,255,255,0.2); border-radius: 50%; margin: 0 auto 25px; display: inline-block; line-height: 100px; border: 2px solid rgba(255,255,255,0.3);">
                                        <span style="font-size: 50px; color: #ffffff;">&#9989;</span>
                                    </div>
                                    <h1 style="color: #ffffff; margin: 0; font-size: 28px; font-weight: 700;">Contrase&#241;a actualizada</h1>
                                    <p style="color: rgba(255,255,255,0.95); margin: 15px 0 0; font-size: 17px; font-weight: 300;">Tu cambio se ha realizado correctamente</p>
                                </td>
                            </tr>
                            <!-- Contenido -->
                            <tr>
                                <td style="padding: 50px 45px;">
                                    <p style="color: #1a1a2e; font-size: 20px; margin: 0 0 25px; line-height: 1.5;">
                                        Hola <strong style="color: #4CAF50;">{nombre}</strong>
                                    </p>
                                    <p style="color: #4a4a68; font-size: 16px; margin: 0 0 35px; line-height: 1.8;">
                                        Tu contrase&#241;a ha sido cambiada correctamente. Ya puedes iniciar sesi&#243;n con tu nueva contrase&#241;a.
                                    </p>
                                    <!-- Boton login -->
                                    <table role="presentation" width="100%" cellspacing="0" cellpadding="0">
                                        <tr>
                                            <td align="center" style="padding: 15px 0 40px;">
                                                <a href="{login_url}" style="display: inline-block; background-color: #4CAF50; color: #ffffff; padding: 20px 60px; text-decoration: none; border-radius: 50px; font-size: 17px; font-weight: 600;">
                                                    &#128274; &nbsp; Iniciar sesi&#243;n
                                                </a>
                                            </td>
                                        </tr>
                                    </table>
                                    <!-- Separador -->
                                    <div style="height: 1px; background: linear-gradient(90deg, transparent, #e5e7eb, transparent); margin: 10px 0 30px;"></div>
                                    <!-- Aviso de seguridad -->
                                    <div style="margin-top: 10px; padding: 20px 25px; border-radius: 12px; background: linear-gradient(135deg, #fff3e0 0%, #ffe0b2 100%); border-left: 5px solid #FF9800;">
                                        <p style="color: #e65100; font-size: 14px; margin: 0; font-weight: 500;">
                                            &#9888;&#65039; <strong>&#191;No fuiste t&#250;?</strong> Si no realizaste este cambio, contacta con el administrador del sistema inmediatamente.
                                        </p>
                                    </div>
                                </td>
                            </tr>
                            <!-- Footer -->
                            <tr>
                                <td style="background: linear-gradient(180deg, #f8f9fc 0%, #eef1f5 100%); padding: 35px 40px; border-top: 1px solid #e5e7eb;">
                                    <table role="presentation" width="100%" cellspacing="0" cellpadding="0">
                                        <tr>
                                            <td align="center">
                                                <div style="height: 1px; background: linear-gradient(90deg, transparent, #d1d5db, transparent); margin: 0 0 15px;"></div>
                                                <p style="color: #b0b0b0; font-size: 11px; margin: 0;">
                                                    &copy; {datetime.now().year} Sistema de Gesti&#243;n &bull; Todos los derechos reservados
                                                </p>
                                            </td>
                                        </tr>
                                    </table>
                                </td>
                            </tr>
                        </table>
                        <!-- Texto legal exterior -->
                        <p style="color: rgba(255,255,255,0.5); font-size: 11px; margin: 30px 0 0; text-align: center; max-width: 450px;">
                            Este es un mensaje autom&#225;tico. Por favor, no respondas a este correo.
                        </p>
                    </td>
                </tr>
            </table>
        </body>
    </html>
    """

    msg.attach(MIMEText(body, 'html'))

    try:
        print(f"Enviando email de confirmación de cambio a: {email}")

        if email_config['smtp_port'] == 465:
            server = smtplib.SMTP_SSL(email_config['smtp_server'], email_config['smtp_port'])
        else:
            server = smtplib.SMTP(email_config['smtp_server'], email_config['smtp_port'])
            server.starttls()

        server.login(email_config['email_from'], email_config['email_password'])
        server.send_message(msg)
        print(f"Email de confirmación enviado a {email}")
        server.quit()
    except Exception as e:
        print(f"Error al enviar email de confirmación: {e}")
        raise

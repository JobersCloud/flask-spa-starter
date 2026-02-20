# ============================================
# ARCHIVO: routes/parametros_routes.py
# Endpoints para gestión de parámetros del sistema
# ============================================
from flask import Blueprint, request, jsonify
from flask_login import login_required
from utils.auth import csrf_required
from models.parametros_model import ParametrosModel
from utils.auth import administrador_required

parametros_bp = Blueprint('parametros', __name__)


# ============================================
# ENDPOINTS PUBLICOS (sin autenticación)
# ============================================

@parametros_bp.route('/registro-habilitado', methods=['GET'])
def registro_habilitado():
    """
    Verificar si el registro público de usuarios está habilitado
    ---
    tags:
      - Parámetros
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


# ============================================
# ENDPOINTS PROTEGIDOS (requieren admin)
# ============================================

@parametros_bp.route('', methods=['GET'])
@login_required
@administrador_required
def get_all_parametros():
    """
    Obtiene todos los parámetros del sistema
    ---
    tags:
      - Parámetros
    security:
      - session: []
    responses:
      200:
        description: Lista de parámetros
        schema:
          type: object
          properties:
            parametros:
              type: array
              items:
                type: object
                properties:
                  clave:
                    type: string
                  valor:
                    type: string
                  descripcion:
                    type: string
                  fecha_modificacion:
                    type: string
    """
    parametros = ParametrosModel.get_all()
    return jsonify({'parametros': parametros})


@parametros_bp.route('/<clave>', methods=['GET'])
@login_required
@administrador_required
def get_parametro(clave):
    """
    Obtiene un parámetro específico
    ---
    tags:
      - Parámetros
    security:
      - session: []
    parameters:
      - name: clave
        in: path
        type: string
        required: true
    responses:
      200:
        description: Parámetro encontrado
      404:
        description: Parámetro no encontrado
    """
    valor = ParametrosModel.get(clave)
    if valor is None:
        return jsonify({'error': 'Parámetro no encontrado'}), 404

    return jsonify({
        'clave': clave,
        'valor': valor
    })


@parametros_bp.route('/<clave>', methods=['PUT'])
@login_required
@csrf_required
@administrador_required
def update_parametro(clave):
    """
    Actualiza el valor de un parámetro
    ---
    tags:
      - Parámetros
    security:
      - session: []
    parameters:
      - name: clave
        in: path
        type: string
        required: true
      - name: body
        in: body
        required: true
        schema:
          type: object
          properties:
            valor:
              type: string
              description: Nuevo valor del parámetro
    responses:
      200:
        description: Parámetro actualizado
      400:
        description: Valor no proporcionado
      404:
        description: Parámetro no encontrado
    """
    data = request.get_json()

    if 'valor' not in data:
        return jsonify({'error': 'El campo valor es requerido'}), 400

    nuevo_valor = data['valor']

    # Verificar que el parámetro existe
    valor_actual = ParametrosModel.get(clave)
    if valor_actual is None:
        return jsonify({'error': 'Parámetro no encontrado'}), 404

    success = ParametrosModel.set(clave, nuevo_valor)

    if success:
        return jsonify({
            'message': 'Parámetro actualizado correctamente',
            'clave': clave,
            'valor': nuevo_valor
        })
    else:
        return jsonify({'error': 'Error al actualizar el parámetro'}), 500

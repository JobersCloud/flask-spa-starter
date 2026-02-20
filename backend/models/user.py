# models/user.py
from flask_login import UserMixin

# Constantes de roles
ROLES = {
    'usuario': 1,
    'administrador': 2,
    'superusuario': 3
}

class User(UserMixin):
    def __init__(self, id, username, email=None, full_name=None, rol='usuario', debe_cambiar_password=False):
        self.id = id
        self.username = username
        self.email = email
        self.full_name = full_name
        self.rol = rol
        self.debe_cambiar_password = debe_cambiar_password

    def get_id(self):
        return str(self.id)

    def is_usuario(self):
        return self.rol in ['usuario', 'administrador', 'superusuario']

    def is_administrador(self):
        return self.rol in ['administrador', 'superusuario']

    def is_superusuario(self):
        return self.rol == 'superusuario'

    def has_role(self, rol_requerido):
        nivel_usuario = ROLES.get(self.rol, 0)
        nivel_requerido = ROLES.get(rol_requerido, 0)
        return nivel_usuario >= nivel_requerido

    def to_dict(self):
        return {
            'id': self.id,
            'username': self.username,
            'email': self.email,
            'full_name': self.full_name,
            'rol': self.rol
        }

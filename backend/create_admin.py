# create_admin.py - Script para crear usuario administrador
from database.users_db import create_user

print("=" * 60)
print("CREAR USUARIO ADMINISTRADOR")
print("=" * 60)

username = input("Usuario: ")
password = input("Contraseña: ")
full_name = input("Nombre completo: ")
email = input("Email (opcional): ")

success = create_user(
    username=username,
    password=password,
    email=email if email else None,
    full_name=full_name if full_name else None
)

if success:
    print(f"\nUsuario '{username}' creado exitosamente!")
else:
    print("\nError al crear usuario")

# database/users_db.py
from werkzeug.security import generate_password_hash, check_password_hash
from config.database import Database


def verify_user(username, password):
    """Verificar credenciales de usuario."""
    conn = None
    try:
        conn = Database.get_connection()
        cursor = conn.cursor()

        cursor.execute("""
            SELECT id, username, password_hash, email, full_name, active, rol,
                   debe_cambiar_password
            FROM users
            WHERE username = ? AND active = 1
        """, (username,))

        row = cursor.fetchone()
        if not row:
            return None

        user = {
            'id': row[0],
            'username': row[1],
            'password_hash': row[2],
            'email': row[3],
            'full_name': row[4],
            'active': row[5],
            'rol': row[6] or 'usuario',
            'debe_cambiar_password': bool(row[7]) if row[7] is not None else False
        }

        if not check_password_hash(user['password_hash'], password):
            return None

        # Obtener fecha_ultimo_cambio_password (puede no existir la columna)
        try:
            cursor.execute("SELECT fecha_ultimo_cambio_password FROM users WHERE id = ?", (user['id'],))
            pwd_row = cursor.fetchone()
            user['fecha_ultimo_cambio_password'] = pwd_row[0] if pwd_row else None
        except Exception:
            user['fecha_ultimo_cambio_password'] = None

        return user
    except Exception as e:
        print(f"[ERROR] verify_user: {e}")
        return None
    finally:
        if conn:
            conn.close()


def get_user_by_id(user_id):
    """Obtener usuario por ID."""
    conn = None
    try:
        conn = Database.get_connection()
        cursor = conn.cursor()

        cursor.execute("""
            SELECT id, username, email, full_name, active, rol, debe_cambiar_password
            FROM users
            WHERE id = ? AND active = 1
        """, (user_id,))

        row = cursor.fetchone()
        if not row:
            return None

        return {
            'id': row[0],
            'username': row[1],
            'email': row[2],
            'full_name': row[3],
            'active': row[4],
            'rol': row[5] or 'usuario',
            'debe_cambiar_password': bool(row[6]) if row[6] is not None else False
        }
    except Exception as e:
        print(f"[ERROR] get_user_by_id: {e}")
        return None
    finally:
        if conn:
            conn.close()


def get_user_by_username(username):
    """Obtener usuario por nombre de usuario."""
    conn = None
    try:
        conn = Database.get_connection()
        cursor = conn.cursor()

        cursor.execute("""
            SELECT id, username, email, full_name
            FROM users
            WHERE username = ? AND active = 1
        """, (username,))

        row = cursor.fetchone()
        if row:
            return {
                'id': row[0],
                'username': row[1],
                'email': row[2],
                'full_name': row[3]
            }
        return None
    except Exception as e:
        print(f"[ERROR] get_user_by_username: {e}")
        return None
    finally:
        if conn:
            conn.close()


def get_all_users():
    """Obtener todos los usuarios."""
    conn = None
    try:
        conn = Database.get_connection()
        cursor = conn.cursor()

        cursor.execute("""
            SELECT id, username, email, full_name, pais, rol, active,
                   email_verificado, created_at, updated_at
            FROM users
            ORDER BY created_at DESC
        """)

        users = []
        for row in cursor.fetchall():
            users.append({
                'id': row[0],
                'username': row[1],
                'email': row[2],
                'full_name': row[3],
                'pais': row[4],
                'rol': row[5] or 'usuario',
                'active': row[6],
                'email_verificado': row[7],
                'created_at': row[8].isoformat() if row[8] else None,
                'updated_at': row[9].isoformat() if row[9] else None
            })

        return users
    except Exception as e:
        print(f"[ERROR] get_all_users: {e}")
        return []
    finally:
        if conn:
            conn.close()


def create_user_admin(data):
    """Crear usuario manualmente por admin (sin verificación de email)."""
    conn = None
    try:
        conn = Database.get_connection()
        cursor = conn.cursor()

        password_hash = generate_password_hash(data['password'])
        debe_cambiar = 1 if data.get('debe_cambiar_password', False) else 0

        cursor.execute("""
            INSERT INTO users (username, password_hash, email, full_name, pais,
                              active, email_verificado, debe_cambiar_password, rol)
            OUTPUT INSERTED.id
            VALUES (?, ?, ?, ?, ?, 1, 1, ?, ?)
        """, (
            data['username'],
            password_hash,
            data.get('email'),
            data.get('full_name'),
            data.get('pais'),
            debe_cambiar,
            data.get('rol', 'usuario')
        ))

        user_id = cursor.fetchone()[0]
        conn.commit()
        return int(user_id)
    except Exception as e:
        print(f"[ERROR] create_user_admin: {e}")
        if '2627' in str(e):
            raise ValueError(f"El usuario '{data['username']}' ya existe")
        raise
    finally:
        if conn:
            conn.close()


def update_user(user_id, data):
    """Actualizar datos de un usuario."""
    conn = None
    try:
        conn = Database.get_connection()
        cursor = conn.cursor()

        updates = []
        params = []

        for field in ['full_name', 'email', 'pais']:
            if field in data:
                updates.append(f"{field} = ?")
                params.append(data[field])

        if 'active' in data:
            updates.append("active = ?")
            params.append(1 if data['active'] else 0)

        if 'password' in data and data['password']:
            updates.append("password_hash = ?")
            params.append(generate_password_hash(data['password']))

        if 'rol' in data:
            updates.append("rol = ?")
            params.append(data['rol'])

        if not updates:
            return False

        params.append(user_id)
        query = f"UPDATE users SET {', '.join(updates)} WHERE id = ?"

        cursor.execute(query, params)
        rows_affected = cursor.rowcount
        conn.commit()

        return rows_affected > 0
    except Exception as e:
        print(f"[ERROR] update_user: {e}")
        return False
    finally:
        if conn:
            conn.close()


def update_user_rol(user_id, rol):
    """Actualizar el rol de un usuario."""
    if rol not in ['usuario', 'administrador', 'superusuario']:
        raise ValueError(f"Rol inválido: {rol}")

    conn = None
    try:
        conn = Database.get_connection()
        cursor = conn.cursor()

        cursor.execute("UPDATE users SET rol = ? WHERE id = ?", (rol, user_id))
        rows_affected = cursor.rowcount
        conn.commit()

        return rows_affected > 0
    except Exception as e:
        print(f"[ERROR] update_user_rol: {e}")
        return False
    finally:
        if conn:
            conn.close()


def deactivate_user(user_id):
    """Desactivar un usuario."""
    conn = None
    try:
        conn = Database.get_connection()
        cursor = conn.cursor()

        cursor.execute("UPDATE users SET active = 0 WHERE id = ?", (user_id,))
        rows_affected = cursor.rowcount
        conn.commit()

        return rows_affected > 0
    except Exception as e:
        print(f"[ERROR] deactivate_user: {e}")
        return False
    finally:
        if conn:
            conn.close()


def activate_user(user_id):
    """Activar un usuario."""
    conn = None
    try:
        conn = Database.get_connection()
        cursor = conn.cursor()

        cursor.execute("UPDATE users SET active = 1 WHERE id = ?", (user_id,))
        rows_affected = cursor.rowcount
        conn.commit()

        return rows_affected > 0
    except Exception as e:
        print(f"[ERROR] activate_user: {e}")
        return False
    finally:
        if conn:
            conn.close()


def set_email_verified(user_id, verified):
    """Cambiar el estado de verificación de email."""
    conn = None
    try:
        conn = Database.get_connection()
        cursor = conn.cursor()

        cursor.execute(
            "UPDATE users SET email_verificado = ? WHERE id = ?",
            (1 if verified else 0, user_id)
        )
        rows_affected = cursor.rowcount
        conn.commit()

        return rows_affected > 0
    except Exception as e:
        print(f"[ERROR] set_email_verified: {e}")
        return False
    finally:
        if conn:
            conn.close()


def change_password(user_id, new_password):
    """Cambiar contraseña de un usuario y resetear flag debe_cambiar_password."""
    conn = None
    try:
        conn = Database.get_connection()
        cursor = conn.cursor()

        password_hash = generate_password_hash(new_password)

        cursor.execute("""
            UPDATE users
            SET password_hash = ?, debe_cambiar_password = 0
            WHERE id = ?
        """, (password_hash, user_id))

        try:
            cursor.execute("""
                UPDATE users SET fecha_ultimo_cambio_password = GETDATE() WHERE id = ?
            """, (user_id,))
        except Exception:
            pass

        rows_affected = cursor.rowcount
        conn.commit()

        return rows_affected > 0
    except Exception as e:
        print(f"[ERROR] change_password: {e}")
        return False
    finally:
        if conn:
            conn.close()


def create_user(username, password, email=None, full_name=None):
    """Crear un nuevo usuario básico."""
    conn = None
    try:
        conn = Database.get_connection()
        cursor = conn.cursor()

        password_hash = generate_password_hash(password)

        cursor.execute("""
            INSERT INTO users (username, password_hash, email, full_name)
            VALUES (?, ?, ?, ?)
        """, (username, password_hash, email, full_name))

        conn.commit()
        print(f"[OK] Usuario '{username}' creado exitosamente")
        return True
    except Exception as e:
        if '2627' in str(e):
            print(f"[ERROR] El usuario '{username}' ya existe")
        else:
            print(f"[ERROR] Error al crear usuario: {e}")
        return False
    finally:
        if conn:
            conn.close()

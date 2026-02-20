# models/email_config_model.py
from config.database import Database

class EmailConfigModel:
    @staticmethod
    def get_active_config():
        """Obtiene la configuración de email activa"""
        try:
            conn = Database.get_connection()
            cursor = conn.cursor()

            cursor.execute("""
                SELECT id, nombre_configuracion, smtp_server, smtp_port,
                       email_from, email_password, email_to
                FROM email_config
                WHERE activo = 1
            """)

            row = cursor.fetchone()
            conn.close()

            if row:
                return {
                    'id': row[0],
                    'nombre_configuracion': row[1],
                    'smtp_server': row[2],
                    'smtp_port': row[3],
                    'email_from': row[4],
                    'email_password': row[5],
                    'email_to': row[6]
                }
            return None
        except Exception as e:
            print(f"Error al obtener configuración de email: {e}")
            return None

    @staticmethod
    def get_config_by_id(config_id):
        """Obtiene una configuración de email por ID (incluye contraseña)"""
        try:
            conn = Database.get_connection()
            cursor = conn.cursor()

            cursor.execute("""
                SELECT id, nombre_configuracion, smtp_server, smtp_port,
                       email_from, email_password, email_to, activo
                FROM email_config
                WHERE id = ?
            """, (config_id,))

            row = cursor.fetchone()
            conn.close()

            if row:
                return {
                    'id': row[0],
                    'nombre_configuracion': row[1],
                    'smtp_server': row[2],
                    'smtp_port': row[3],
                    'email_from': row[4],
                    'email_password': row[5],
                    'email_to': row[6],
                    'activo': bool(row[7])
                }
            return None
        except Exception as e:
            print(f"Error al obtener configuración por ID: {e}")
            return None

    @staticmethod
    def get_all_configs():
        """Obtiene todas las configuraciones de email"""
        try:
            conn = Database.get_connection()
            cursor = conn.cursor()

            cursor.execute("""
                SELECT id, nombre_configuracion, smtp_server, smtp_port,
                       email_from, email_to, activo, fecha_creacion, fecha_modificacion
                FROM email_config
                ORDER BY id
            """)

            configs = []
            for row in cursor.fetchall():
                configs.append({
                    'id': row[0],
                    'nombre_configuracion': row[1],
                    'smtp_server': row[2],
                    'smtp_port': row[3],
                    'email_from': row[4],
                    'email_to': row[5],
                    'activo': bool(row[6]),
                    'fecha_creacion': row[7].strftime('%Y-%m-%d %H:%M:%S') if row[7] else None,
                    'fecha_modificacion': row[8].strftime('%Y-%m-%d %H:%M:%S') if row[8] else None
                })

            conn.close()
            return configs
        except Exception as e:
            print(f"Error al obtener configuraciones: {e}")
            return []

    @staticmethod
    def update_config(id, nombre_configuracion, smtp_server, smtp_port, email_from, email_password, email_to):
        """Actualiza una configuración de email"""
        try:
            conn = Database.get_connection()
            cursor = conn.cursor()

            if email_password and email_password.strip() and email_password != '********':
                cursor.execute("""
                    UPDATE email_config
                    SET nombre_configuracion = ?, smtp_server = ?, smtp_port = ?,
                        email_from = ?, email_password = ?, email_to = ?,
                        fecha_modificacion = GETDATE()
                    WHERE id = ?
                """, (nombre_configuracion, smtp_server, smtp_port, email_from, email_password, email_to, id))
            else:
                cursor.execute("""
                    UPDATE email_config
                    SET nombre_configuracion = ?, smtp_server = ?, smtp_port = ?,
                        email_from = ?, email_to = ?,
                        fecha_modificacion = GETDATE()
                    WHERE id = ?
                """, (nombre_configuracion, smtp_server, smtp_port, email_from, email_to, id))

            conn.commit()
            conn.close()
            return True
        except Exception as e:
            print(f"Error al actualizar configuración: {e}")
            return False

    @staticmethod
    def create_config(nombre_configuracion, smtp_server, smtp_port, email_from, email_password, email_to):
        """Crea una nueva configuración de email"""
        try:
            conn = Database.get_connection()
            cursor = conn.cursor()

            cursor.execute("""
                INSERT INTO email_config
                    (nombre_configuracion, smtp_server, smtp_port, email_from, email_password, email_to, activo, fecha_creacion)
                OUTPUT INSERTED.id
                VALUES (?, ?, ?, ?, ?, ?, 0, GETDATE())
            """, (nombre_configuracion, smtp_server, smtp_port, email_from, email_password, email_to))

            row = cursor.fetchone()
            new_id = row[0] if row else None

            conn.commit()
            conn.close()
            return new_id
        except Exception as e:
            print(f"Error al crear configuración: {e}")
            return None

    @staticmethod
    def set_active(id):
        """Establece una configuración como activa (desactiva las demás)"""
        try:
            conn = Database.get_connection()
            cursor = conn.cursor()

            cursor.execute("UPDATE email_config SET activo = 0")
            cursor.execute("UPDATE email_config SET activo = 1 WHERE id = ?", (id,))

            conn.commit()
            conn.close()
            return True
        except Exception as e:
            print(f"Error al activar configuración: {e}")
            return False

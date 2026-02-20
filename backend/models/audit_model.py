"""
Modelo de Auditoria para registrar acciones de usuarios
"""
import json
from config.database import Database


class AuditAction:
    """Constantes para tipos de acciones auditables"""
    # Autenticacion
    LOGIN = 'LOGIN'
    LOGIN_FAILED = 'LOGIN_FAILED'
    LOGOUT = 'LOGOUT'
    PASSWORD_CHANGE = 'PASSWORD_CHANGE'
    PASSWORD_RESET_REQUEST = 'PASSWORD_RESET_REQUEST'

    # Sesiones
    SESSION_KILL = 'SESSION_KILL'
    SESSION_KILL_ALL = 'SESSION_KILL_ALL'

    # Usuarios
    USER_CREATE = 'USER_CREATE'
    USER_ACTIVATE = 'USER_ACTIVATE'
    USER_DEACTIVATE = 'USER_DEACTIVATE'
    USER_ROLE_CHANGE = 'USER_ROLE_CHANGE'
    USER_DELETE = 'USER_DELETE'

    # Registro público
    USER_REGISTER = 'USER_REGISTER'
    USER_EMAIL_VERIFY = 'USER_EMAIL_VERIFY'
    USER_RESEND_VERIFICATION = 'USER_RESEND_VERIFICATION'

    # API Keys
    API_KEY_CREATE = 'API_KEY_CREATE'
    API_KEY_DELETE = 'API_KEY_DELETE'

    # Configuracion
    CONFIG_CHANGE = 'CONFIG_CHANGE'
    EMAIL_CONFIG_CHANGE = 'EMAIL_CONFIG_CHANGE'

    @classmethod
    def get_all_actions(cls):
        """Retorna lista de todas las acciones disponibles"""
        return [
            cls.LOGIN, cls.LOGIN_FAILED, cls.LOGOUT, cls.PASSWORD_CHANGE, cls.PASSWORD_RESET_REQUEST,
            cls.SESSION_KILL, cls.SESSION_KILL_ALL,
            cls.USER_CREATE, cls.USER_ACTIVATE, cls.USER_DEACTIVATE, cls.USER_ROLE_CHANGE,
            cls.USER_REGISTER, cls.USER_EMAIL_VERIFY, cls.USER_RESEND_VERIFICATION,
            cls.API_KEY_CREATE, cls.API_KEY_DELETE,
            cls.CONFIG_CHANGE, cls.EMAIL_CONFIG_CHANGE
        ]


class AuditResult:
    """Constantes para resultados de acciones"""
    SUCCESS = 'SUCCESS'
    FAILED = 'FAILED'
    BLOCKED = 'BLOCKED'


class AuditModel:
    """Modelo para gestionar logs de auditoria"""

    @staticmethod
    def log(accion, user_id=None, username=None,
            recurso=None, recurso_id=None,
            ip_address=None, user_agent=None, detalles=None,
            resultado='SUCCESS'):
        """
        Registrar evento de auditoria.

        Args:
            accion: Tipo de accion (usar constantes AuditAction)
            user_id: ID del usuario que realiza la accion
            username: Nombre de usuario
            recurso: Tipo de recurso afectado (ej: 'user', 'config')
            recurso_id: ID del recurso afectado
            ip_address: Direccion IP del cliente
            user_agent: User-Agent del navegador/cliente
            detalles: Diccionario con detalles adicionales (se convierte a JSON)
            resultado: Resultado de la accion (usar constantes AuditResult)

        Returns:
            int: ID del registro creado, o None si falla
        """
        try:
            conn = Database.get_connection()
        except Exception as e:
            print(f"Error en audit log (conexión): {e}")
            return None

        cursor = conn.cursor()
        try:
            detalles_json = json.dumps(detalles) if detalles else None

            # Truncar campos para evitar error de longitud
            username = str(username)[:100] if username else None
            accion = str(accion)[:50] if accion else None
            recurso = str(recurso)[:100] if recurso else None
            recurso_id = str(recurso_id)[:100] if recurso_id else None
            ip_address = str(ip_address)[:45] if ip_address else None
            user_agent = str(user_agent)[:1000] if user_agent else None
            resultado = str(resultado)[:20] if resultado else 'SUCCESS'

            cursor.execute("""
                INSERT INTO audit_log
                (user_id, username, accion,
                 recurso, recurso_id, ip_address, user_agent, detalles, resultado)
                VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)
            """, (user_id, username, accion,
                  recurso, recurso_id, ip_address, user_agent, detalles_json, resultado))

            conn.commit()

            cursor.execute("SELECT @@IDENTITY")
            row = cursor.fetchone()
            log_id = int(row[0]) if row and row[0] is not None else None

            return log_id
        except Exception as e:
            print(f"Error en audit log (INSERT): {e}")
            return None
        finally:
            cursor.close()
            conn.close()

    @staticmethod
    def get_logs(user_id=None, username=None, accion=None,
                 fecha_desde=None, fecha_hasta=None,
                 resultado=None, limit=50, offset=0):
        """Obtener logs de auditoria con filtros multiples."""
        conn = Database.get_connection()
        cursor = conn.cursor()
        try:
            where_conditions = ["1=1"]
            params = []

            if user_id:
                where_conditions.append("a.user_id = ?")
                params.append(user_id)

            if username:
                where_conditions.append("(a.username LIKE ? OR u.email LIKE ?)")
                params.append(f"%{username}%")
                params.append(f"%{username}%")

            if accion:
                where_conditions.append("a.accion = ?")
                params.append(accion)

            if fecha_desde:
                where_conditions.append("a.fecha >= ?")
                params.append(f"{fecha_desde} 00:00:00")

            if fecha_hasta:
                where_conditions.append("a.fecha <= ?")
                params.append(f"{fecha_hasta} 23:59:59")

            if resultado:
                where_conditions.append("a.resultado = ?")
                params.append(resultado)

            where_clause = " AND ".join(where_conditions)

            query = f"""
                SELECT * FROM (
                    SELECT
                        a.id, a.fecha, a.user_id, a.username,
                        a.accion, a.recurso, a.recurso_id, a.ip_address, a.user_agent,
                        a.detalles, a.resultado,
                        u.email AS user_email,
                        ROW_NUMBER() OVER (ORDER BY a.fecha DESC) AS row_num
                    FROM audit_log a
                    LEFT JOIN users u ON a.user_id = u.id
                    WHERE {where_clause}
                ) AS numbered
                WHERE row_num > ? AND row_num <= ?
                ORDER BY row_num
            """
            params.append(offset)
            params.append(offset + limit)

            cursor.execute(query, params)
            columns = [column[0] for column in cursor.description]
            logs = []

            for row in cursor.fetchall():
                log = dict(zip(columns, row))
                log.pop('row_num', None)
                if log.get('fecha'):
                    log['fecha'] = log['fecha'].isoformat()
                if log.get('detalles'):
                    try:
                        log['detalles'] = json.loads(log['detalles'])
                    except (json.JSONDecodeError, TypeError):
                        pass
                logs.append(log)

            return logs
        except Exception as e:
            print(f"Error getting audit logs: {e}")
            return []
        finally:
            cursor.close()
            conn.close()

    @staticmethod
    def count_logs(user_id=None, username=None, accion=None,
                   fecha_desde=None, fecha_hasta=None, resultado=None):
        """Contar logs para paginacion."""
        conn = Database.get_connection()
        cursor = conn.cursor()
        try:
            query = "SELECT COUNT(*) FROM audit_log WHERE 1=1"
            params = []

            if user_id:
                query += " AND user_id = ?"
                params.append(user_id)

            if username:
                query += " AND username LIKE ?"
                params.append(f"%{username}%")

            if accion:
                query += " AND accion = ?"
                params.append(accion)

            if fecha_desde:
                query += " AND fecha >= ?"
                params.append(f"{fecha_desde} 00:00:00")

            if fecha_hasta:
                query += " AND fecha <= ?"
                params.append(f"{fecha_hasta} 23:59:59")

            if resultado:
                query += " AND resultado = ?"
                params.append(resultado)

            cursor.execute(query, params)
            return cursor.fetchone()[0]
        except Exception as e:
            print(f"Error counting audit logs: {e}")
            return 0
        finally:
            cursor.close()
            conn.close()

    @staticmethod
    def get_actions_summary(dias=30):
        """Obtener resumen de acciones por tipo."""
        conn = Database.get_connection()
        cursor = conn.cursor()
        try:
            cursor.execute("""
                SELECT accion, COUNT(*) as count
                FROM audit_log
                WHERE fecha >= DATEADD(DAY, ?, GETDATE())
                GROUP BY accion ORDER BY count DESC
            """, (-dias,))
            return [{'accion': row[0], 'count': row[1]} for row in cursor.fetchall()]
        except Exception as e:
            print(f"Error getting actions summary: {e}")
            return []
        finally:
            cursor.close()
            conn.close()

    @staticmethod
    def get_results_summary(dias=30):
        """Obtener resumen de resultados (SUCCESS/FAILED/BLOCKED)."""
        conn = Database.get_connection()
        cursor = conn.cursor()
        try:
            cursor.execute("""
                SELECT resultado, COUNT(*) as count
                FROM audit_log
                WHERE fecha >= DATEADD(DAY, ?, GETDATE())
                GROUP BY resultado
            """, (-dias,))
            return [{'resultado': row[0], 'count': row[1]} for row in cursor.fetchall()]
        except Exception as e:
            print(f"Error getting results summary: {e}")
            return []
        finally:
            cursor.close()
            conn.close()

    @staticmethod
    def cleanup_old_logs(days=90):
        """Eliminar logs antiguos."""
        conn = Database.get_connection()
        cursor = conn.cursor()
        try:
            cursor.execute("""
                DELETE FROM audit_log
                WHERE fecha < DATEADD(DAY, ?, GETDATE())
            """, (-days,))
            deleted = cursor.rowcount
            conn.commit()
            return deleted
        except Exception as e:
            print(f"Error cleaning up audit logs: {e}")
            return 0
        finally:
            cursor.close()
            conn.close()

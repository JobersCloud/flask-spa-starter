# models/parametros_model.py
from config.database import Database

class ParametrosModel:
    @staticmethod
    def get(clave):
        """Obtiene el valor de un parámetro por su clave"""
        conn = Database.get_connection()
        cursor = conn.cursor()

        cursor.execute("SELECT valor FROM parametros WHERE clave = ?", (clave,))
        row = cursor.fetchone()
        cursor.close()
        conn.close()

        return row[0] if row else None

    @staticmethod
    def get_bool(clave):
        """Obtiene un parámetro como booleano (1=True, 0=False)"""
        valor = ParametrosModel.get(clave)
        return valor == '1' if valor else False

    @staticmethod
    def set(clave, valor):
        """Actualiza el valor de un parámetro"""
        conn = Database.get_connection()
        cursor = conn.cursor()

        cursor.execute("""
            UPDATE parametros
            SET valor = ?, fecha_modificacion = GETDATE()
            WHERE clave = ?
        """, (valor, clave))

        affected = cursor.rowcount
        conn.commit()
        cursor.close()
        conn.close()

        return affected > 0

    @staticmethod
    def get_all():
        """Obtiene todos los parámetros"""
        conn = Database.get_connection()
        cursor = conn.cursor()

        cursor.execute("""
            SELECT clave, valor, descripcion, fecha_modificacion
            FROM parametros
            ORDER BY clave
        """)

        parametros = []
        for row in cursor.fetchall():
            parametros.append({
                'clave': row[0],
                'valor': row[1],
                'descripcion': row[2],
                'fecha_modificacion': row[3].isoformat() if row[3] else None
            })

        cursor.close()
        conn.close()

        return parametros

    @staticmethod
    def permitir_registro():
        """Verifica si el registro público está permitido"""
        return ParametrosModel.get_bool('PERMITIR_REGISTRO')

    @staticmethod
    def create_if_not_exists(clave, valor, descripcion):
        """Crea un parámetro si no existe"""
        conn = Database.get_connection()
        cursor = conn.cursor()

        cursor.execute("SELECT 1 FROM parametros WHERE clave = ?", (clave,))

        if not cursor.fetchone():
            cursor.execute("""
                INSERT INTO parametros (clave, valor, descripcion, fecha_modificacion)
                VALUES (?, ?, ?, GETDATE())
            """, (clave, valor, descripcion))
            conn.commit()
            cursor.close()
            conn.close()
            return True

        cursor.close()
        conn.close()
        return False

# ============================================
# ARCHIVO: config/database.py
# Conexión single-DB via variables de entorno
# ============================================

import pyodbc
import os
from pathlib import Path

# Cargar variables de entorno desde .env si existe
try:
    from dotenv import load_dotenv
    env_path = Path(__file__).parent.parent / '.env'
    if env_path.exists():
        load_dotenv(env_path)
except ImportError:
    pass


class Database:
    """Conexión a base de datos SQL Server (single-DB)."""

    DEFAULT_DRIVER = os.environ.get('DB_DRIVER', '{ODBC Driver 18 for SQL Server}')

    @staticmethod
    def get_connection():
        """
        Crea y retorna una conexión a la BD.

        Returns:
            pyodbc.Connection

        Raises:
            ConnectionError: Si faltan variables de entorno
        """
        server = os.environ.get('DB_SERVER', 'localhost')
        database = os.environ.get('DB_NAME', 'AppDB')
        user = os.environ.get('DB_USER', 'sa')
        password = os.environ.get('DB_PASSWORD', '')

        port = os.environ.get('DB_PORT', '1433')
        if port and port != '1433':
            server = f"{server},{port}"

        conn_str = (
            f"DRIVER={Database.DEFAULT_DRIVER};"
            f"SERVER={server};"
            f"DATABASE={database};"
            f"UID={user};"
            f"PWD={password};"
            f"TrustServerCertificate=yes;"
            f"Encrypt=yes;"
            f"Connection Timeout=10;"
        )

        return pyodbc.connect(conn_str, timeout=10)

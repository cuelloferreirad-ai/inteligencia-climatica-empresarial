"""Conexión reutilizable a PostgreSQL mediante variables de entorno."""

import os
from pathlib import Path

import psycopg
from dotenv import load_dotenv


RUTA_ENV = Path(__file__).resolve().parent.parent / ".env"


def obtener_conexion(base_datos=None):
    """Abre una conexión; usarla con `with` para cerrarla correctamente."""
    load_dotenv(RUTA_ENV)
    nombres = (
        "POSTGRES_HOST", "POSTGRES_PORT", "POSTGRES_DB",
        "POSTGRES_USER", "POSTGRES_PASSWORD",
    )
    faltantes = [nombre for nombre in nombres if not os.getenv(nombre)]
    if faltantes:
        raise ValueError("Faltan variables de PostgreSQL: " + ", ".join(faltantes))

    try:
        return psycopg.connect(
            host=os.environ["POSTGRES_HOST"],
            port=os.environ["POSTGRES_PORT"],
            dbname=base_datos or os.environ["POSTGRES_DB"],
            user=os.environ["POSTGRES_USER"],
            password=os.environ["POSTGRES_PASSWORD"],
            connect_timeout=10,
        )
    except psycopg.OperationalError as error:
        codigo = f" (SQLSTATE {error.sqlstate})" if error.sqlstate else ""
        raise ConnectionError(
            "No se pudo conectar a PostgreSQL" + codigo
            + "; compruebe el servicio, puerto, base de datos y credenciales."
        ) from None

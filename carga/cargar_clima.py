"""Carga respuestas originales de Open-Meteo en el esquema raw."""

from datetime import datetime

import psycopg
from psycopg.types.json import Jsonb

from extraccion.extraer_clima import extraer_clima
from .conexion_postgres import obtener_conexion


INSERTAR_PRONOSTICO = """
    INSERT INTO raw.pronosticos_clima (id_ubicacion, fecha_extraccion, datos)
    VALUES (%s, %s, %s)
    ON CONFLICT (id_ubicacion, fecha_extraccion) DO NOTHING
"""


def cargar_pronosticos(extracciones, errores_extraccion=None):
    """Carga un lote y devuelve un resumen reutilizable de sus resultados."""
    errores_extraccion = errores_extraccion or []
    resultado = {
        "insertados": 0,
        "omitidos": 0,
        "fallidos": 0,
        "errores_carga": [],
        "errores_extraccion": errores_extraccion,
        "extraccion_parcial": bool(errores_extraccion),
    }
    if not extracciones:
        return resultado

    with obtener_conexion() as conexion:
        for extraccion in extracciones:
            ubicacion_id = extraccion.get("ubicacion_id", "desconocida")
            try:
                fecha = datetime.fromisoformat(extraccion["fecha_extraccion_utc"])
                if fecha.tzinfo is None:
                    raise ValueError("La fecha de extracción no tiene zona horaria")
                with conexion.transaction():
                    with conexion.cursor() as cursor:
                        cursor.execute(
                            INSERTAR_PRONOSTICO,
                            (ubicacion_id, fecha, Jsonb(extraccion["respuesta_api"])),
                        )
                        insertado = cursor.rowcount
            except (psycopg.Error, KeyError, TypeError, ValueError) as error:
                resultado["fallidos"] += 1
                resultado["errores_carga"].append({
                    "ubicacion_id": ubicacion_id,
                    "error": str(error),
                })
                continue
            if insertado:
                resultado["insertados"] += 1
            else:
                resultado["omitidos"] += 1

    return resultado


def ejecutar_proceso(fecha_lote_utc=None):
    """Ejecuta extracción y carga sin acoplar la lógica de ambas fases."""
    extracciones, errores_extraccion = extraer_clima(fecha_lote_utc=fecha_lote_utc)
    resultado = cargar_pronosticos(extracciones, errores_extraccion)
    print(
        f"Carga: {resultado['insertados']} insertados, "
        f"{resultado['omitidos']} omitidos, {resultado['fallidos']} fallidos"
    )
    if resultado["extraccion_parcial"]:
        print("La extracción fue parcial; consulte errores_extraccion.")
    for error in resultado["errores_carga"]:
        print(f"ERROR de carga en {error['ubicacion_id']}: {error['error']}")
    return resultado


if __name__ == "__main__":
    try:
        resumen = ejecutar_proceso()
    except (ConnectionError, ValueError) as error:
        print(f"ERROR: {error}")
        raise SystemExit(1) from None
    if resumen["extraccion_parcial"] or resumen["fallidos"]:
        raise SystemExit(1)

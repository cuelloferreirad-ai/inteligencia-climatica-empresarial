"""Extrae pronósticos horarios para las ubicaciones configuradas."""

import json
from datetime import datetime, timezone
from pathlib import Path

import requests

from .cliente_open_meteo import consultar_pronostico


RUTA_CONFIGURACION = Path(__file__).resolve().parent.parent / "configuracion" / "clima.json"


def leer_configuracion(ruta=RUTA_CONFIGURACION):
    """Lee la configuración de ciudades y parámetros de la API."""
    with open(ruta, encoding="utf-8") as archivo:
        return json.load(archivo)


def validar_respuesta(datos, variables, horas_esperadas):
    """Comprueba los campos principales y la longitud de cada serie horaria."""
    if not isinstance(datos, dict):
        raise ValueError("La respuesta no es un objeto JSON")
    for campo in ("latitude", "longitude", "timezone", "hourly"):
        if campo not in datos:
            raise ValueError(f"Falta el campo principal '{campo}'")
    if not isinstance(datos["hourly"], dict):
        raise ValueError("El campo 'hourly' no es un objeto")

    for campo in ("time", *variables):
        serie = datos["hourly"].get(campo)
        if not isinstance(serie, list):
            raise ValueError(f"Falta la lista horaria '{campo}'")
        if len(serie) != horas_esperadas:
            raise ValueError(
                f"La lista '{campo}' contiene {len(serie)} horas; "
                f"se esperaban {horas_esperadas}"
            )
    return len(datos["hourly"]["time"])


def extraer_clima(ruta_configuracion=RUTA_CONFIGURACION, fecha_lote_utc=None):
    """Devuelve (extracciones, errores), conservando cada respuesta sin modificar."""
    configuracion = leer_configuracion(ruta_configuracion)
    url = configuracion["url_base"].rstrip("/") + configuracion["endpoint"]
    variables = configuracion["variables_horarias"]
    parametros_comunes = configuracion["parametros"]
    horas_esperadas = parametros_comunes["forecast_days"] * 24
    extracciones = []
    errores = []

    for ubicacion in configuracion["ubicaciones"]:
        parametros = {
            **parametros_comunes,
            "latitude": ubicacion["latitude"],
            "longitude": ubicacion["longitude"],
            "hourly": ",".join(variables),
        }
        try:
            respuesta_api = consultar_pronostico(url, parametros)
            horas = validar_respuesta(respuesta_api, variables, horas_esperadas)
        except (requests.RequestException, ValueError) as error:
            errores.append({"ubicacion_id": ubicacion["id"], "error": str(error)})
            continue

        extracciones.append({
            "ubicacion_id": ubicacion["id"],
            "fecha_extraccion_utc": fecha_lote_utc or datetime.now(timezone.utc).isoformat(),
            "respuesta_api": respuesta_api,
        })
        print(f"{ubicacion['nombre']}: {horas} horas obtenidas")

    for error in errores:
        print(f"ERROR en {error['ubicacion_id']}: {error['error']}")
    print(f"Resumen: {len(extracciones)} ubicaciones correctas, {len(errores)} fallidas")
    return extracciones, errores


if __name__ == "__main__":
    _, errores = extraer_clima()
    if errores:
        raise SystemExit(1)

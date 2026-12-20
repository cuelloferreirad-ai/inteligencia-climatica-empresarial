"""Solicitud HTTP reutilizable para consultar respuestas JSON."""

import requests


def obtener_json(url, parametros):
    """Realiza una solicitud GET con timeout y comprueba el estado HTTP."""
    respuesta = requests.get(url, params=parametros, timeout=30)
    respuesta.raise_for_status()
    return respuesta.json()

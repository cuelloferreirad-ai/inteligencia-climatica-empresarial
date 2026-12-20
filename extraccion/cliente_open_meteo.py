"""Cliente HTTP sencillo para la API de Open-Meteo."""

from api import obtener_json


def consultar_pronostico(url, parametros):
    """Consulta el pronóstico y devuelve la respuesta JSON original."""
    return obtener_json(url, parametros)

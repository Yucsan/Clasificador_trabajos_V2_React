"""Convierte un anuncio del BOE en el registro que lee la web: reglas + IA."""

from __future__ import annotations

from datetime import date

from clasificador.clasificador import ClasificacionInvalida, Clasificador
from clasificador.reglas import enlaces, fin_de_plazo, numeros_de_plazas, organismo, plazo

MAX_INTENTOS_PENDIENTE = 3  # días seguidos que se reintenta un anuncio que la IA no pudo clasificar


def datos_por_reglas(anuncio: dict) -> dict:
    """Todo lo que no necesita IA."""
    registro = {"id": anuncio["id"], "fecha": anuncio["fecha"], "titulo": anuncio["titulo"]}
    registro |= organismo(anuncio["titulo"])
    registro |= enlaces(anuncio["id"])
    p = plazo(anuncio["texto"])
    if p:
        dias, tipo = p
        registro |= {
            "plazo_dias": dias,
            "plazo_tipo": tipo,
            "fin_plazo_estimado": fin_de_plazo(date.fromisoformat(anuncio["fecha"]), dias, tipo).isoformat(),
        }
    else:
        registro |= {"plazo_dias": None, "plazo_tipo": None, "fin_plazo_estimado": None}
    return registro


def procesar(anuncio: dict, clasificador: Clasificador, intentos_previos: int = 0) -> dict:
    """Registro completo. Si la IA falla, el anuncio se guarda igual (sin plazas) para no perderlo."""
    registro = datos_por_reglas(anuncio)
    try:
        r = clasificador.clasificar(anuncio["texto"], anuncio["titulo"])
    except ClasificacionInvalida as e:
        return registro | {
            "clasificado": False,
            "tipo_anuncio": None,
            "plazas": [],
            "error": "; ".join(e.errores)[:500],
            "intentos": intentos_previos + 1,
        }
    plazas = [p.model_dump() for p in r.anuncio.plazas]
    for p, n in zip(plazas, numeros_de_plazas(anuncio["texto"], [p["nombre"] for p in plazas]), strict=True):
        p["numero"] = n
    return registro | {"clasificado": True, "tipo_anuncio": r.anuncio.tipo_anuncio, "plazas": plazas}


def pendiente(registro: dict) -> bool:
    """¿Hay que volver a intentar clasificarlo?"""
    return not registro.get("clasificado") and registro.get("intentos", 0) < MAX_INTENTOS_PENDIENTE

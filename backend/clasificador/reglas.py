"""Datos que se sacan con reglas (sin IA): son fijos en el formato del BOE, así que no fallan ni tardan."""

from __future__ import annotations

import re
from datetime import date, timedelta

from clasificador.esquema import normalizar

_UNIDADES = {
    "un": 1, "una": 1, "uno": 1, "dos": 2, "tres": 3, "cuatro": 4, "cinco": 5, "seis": 6, "siete": 7,
    "ocho": 8, "nueve": 9, "diez": 10, "once": 11, "doce": 12, "trece": 13, "catorce": 14, "quince": 15,
    "dieciseis": 16, "diecisiete": 17, "dieciocho": 18, "diecinueve": 19, "veinte": 20, "veintiuno": 21,
    "veintiuna": 21, "veintidos": 22, "veintitres": 23, "veinticuatro": 24, "veinticinco": 25,
    "veintiseis": 26, "veintisiete": 27, "veintiocho": 28, "veintinueve": 29,
}  # fmt: skip
_DECENAS = {"treinta": 30, "cuarenta": 40, "cincuenta": 50, "sesenta": 60, "setenta": 70, "ochenta": 80,
            "noventa": 90}  # fmt: skip

PROVINCIAS_ANDALUCIA = ("Almería", "Cádiz", "Córdoba", "Granada", "Huelva", "Jaén", "Málaga", "Sevilla")


def numero_en_letras(texto: str) -> int | None:
    """'Cuarenta y tres' -> 43. Devuelve None si no lo reconoce."""
    t = normalizar(texto)
    if t.isdigit():
        return int(t)
    if t in _UNIDADES:
        return _UNIDADES[t]
    m = re.fullmatch(r"(\w+)(?: y (\w+))?", t)
    if m and m.group(1) in _DECENAS:
        resto = _UNIDADES.get(m.group(2) or "", 0)
        if m.group(2) and not resto:
            return None
        return _DECENAS[m.group(1)] + resto
    return None


def numeros_de_plazas(texto: str, nombres: list[str]) -> list[int]:
    """Para cada plaza (en orden), busca 'Dos plazas de <nombre>' en el texto. Si no lo encuentra, 1.

    Un anuncio puede repetir nombre ('Tres plazas de Administrativo/a ... turno libre. Tres plazas de
    Administrativo/a ... promoción interna'): la segunda vez que sale un nombre se usa la segunda aparición.
    """
    t = normalizar(texto)
    vistos: dict[str, int] = {}
    salida = []
    for nombre in nombres:
        n = normalizar(nombre)
        patron = r"((?:\w+ y )?\w+) (?:plazas?|puestos?) de " + re.escape(n)
        coincidencias = list(re.finditer(patron, t))
        k = vistos.get(n, 0)
        vistos[n] = k + 1
        if k >= len(coincidencias):
            salida.append(1)
            continue
        g = coincidencias[k].group(1)
        salida.append(numero_en_letras(g) or numero_en_letras(g.split()[-1]) or 1)
    return salida


def organismo(titulo: str) -> dict[str, str | None]:
    """'..., del Ayuntamiento de Alcalá de Guadaíra (Sevilla), referente...' -> organismo, municipio y provincia."""
    provincias = "|".join(PROVINCIAS_ANDALUCIA)
    m = re.search(r", del? (?:la )?(.+?) \((" + provincias + r")\)", titulo)
    if not m:
        return {"organismo": None, "municipio": None, "provincia": None}
    nombre, provincia = m.group(1).strip(), m.group(2)
    municipio = None
    for prefijo in ("Ayuntamiento de ", "Entidad Local Autónoma de "):
        if nombre.startswith(prefijo):
            municipio = nombre[len(prefijo) :]
    return {"organismo": nombre, "municipio": municipio, "provincia": provincia}


_PLAZO = re.compile(
    r"plazo de presentaci[oó]n de (?:solicitudes|instancias) ser[aá] de (\w+|\d+) d[ií]as (h[aá]biles|naturales)", re.I
)  # noqa: E501
_PLAZO_NUEVO = re.compile(
    r"plazo de presentaci[oó]n de instancias[^.]*?de (\w+|\d+) d[ií]as (h[aá]biles|naturales)", re.I
)  # noqa: E501


def plazo(texto: str) -> tuple[int, str] | None:
    """(20, 'hábiles') o None si el anuncio no da plazo."""
    m = _PLAZO.search(texto) or _PLAZO_NUEVO.search(texto)
    if not m:
        return None
    dias = numero_en_letras(m.group(1))
    if dias is None:
        return None
    return dias, "hábiles" if normalizar(m.group(2)).startswith("habil") else "naturales"


# Festivos nacionales comunes (no incluye autonómicos ni locales: por eso la fecha es aproximada).
_FESTIVOS_FIJOS = {(1, 1), (1, 6), (5, 1), (8, 15), (10, 12), (11, 1), (12, 6), (12, 8), (12, 25)}


def fin_de_plazo(publicacion: date, dias: int, tipo: str) -> date:
    """Fecha estimada del último día. El plazo empieza el día siguiente a la publicación en el BOE.

    Hábiles: sin sábados, domingos ni festivos nacionales fijos (Ley 39/2015). Naturales: todos los días; si el
    último cae en inhábil, pasa al siguiente hábil. Es una estimación: no cuenta festivos autonómicos ni locales.
    """

    def habil(d: date) -> bool:
        return d.weekday() < 5 and (d.month, d.day) not in _FESTIVOS_FIJOS

    d = publicacion
    if tipo == "naturales":
        d += timedelta(days=dias)
    else:
        contados = 0
        while contados < dias:
            d += timedelta(days=1)
            contados += habil(d)
    while not habil(d):
        d += timedelta(days=1)
    return d


def enlaces(ident: str) -> dict[str, str]:
    return {"url_html": f"https://www.boe.es/diario_boe/txt.php?id={ident}"}

"""Descarga de anuncios de la API de datos abiertos del BOE (https://www.boe.es/datosabiertos/)."""

from __future__ import annotations

import re
import time
import xml.etree.ElementTree as ET
from datetime import date

import httpx

from clasificador.reglas import PROVINCIAS_ANDALUCIA

SUMARIO = "https://www.boe.es/datosabiertos/api/boe/sumario/{fecha}"
XML_DOC = "https://www.boe.es/diario_boe/xml.php?id={id}"
PATRON_PROVINCIA = re.compile(r"\((" + "|".join(PROVINCIAS_ANDALUCIA) + r")\)")
PAUSA = 0.3  # segundos entre peticiones, para no cargar el servidor del BOE


def _lista(x):
    if isinstance(x, list):
        return x
    return [x] if x else []


def cliente() -> httpx.Client:
    return httpx.Client(timeout=30, headers={"User-Agent": "clasificador-trabajos-v2"})


def anuncios_del_dia(c: httpx.Client, dia: date) -> list[dict]:
    """Anuncios de la sección II.B (oposiciones y concursos), Administración Local, de Andalucía."""
    r = c.get(SUMARIO.format(fecha=dia.strftime("%Y%m%d")), headers={"Accept": "application/json"})
    if r.status_code == 404:
        return []  # día sin BOE
    r.raise_for_status()
    sumario = r.json().get("data", {}).get("sumario", {})
    salida = []
    for diario in _lista(sumario.get("diario")):
        for seccion in _lista(diario.get("seccion")):
            if seccion.get("codigo") != "2B":
                continue
            for dep in _lista(seccion.get("departamento")):
                if "LOCAL" not in (dep.get("nombre") or "").upper():
                    continue
                items = _lista(dep.get("item")) + [
                    i for e in _lista(dep.get("epigrafe")) for i in _lista(e.get("item"))
                ]
                for it in items:
                    if PATRON_PROVINCIA.search(it.get("titulo", "")):
                        salida.append({"id": it["identificador"], "fecha": dia.isoformat(), "titulo": it["titulo"]})
    return salida


def texto_del_anuncio(c: httpx.Client, ident: str) -> str:
    time.sleep(PAUSA)
    r = c.get(XML_DOC.format(id=ident))
    r.raise_for_status()
    nodo = ET.fromstring(r.content).find("texto")
    if nodo is None:
        return ""
    parrafos = ["".join(p.itertext()).strip() for p in nodo.iter("p")]
    return "\n".join(p for p in parrafos if p)

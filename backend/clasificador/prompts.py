"""Versiones del prompt (salida: lista de plazas).

p1 parte del prompt v3 de la v1, el mejor medido allí (62 % de acierto con Qwen2.5 3B). Sin ejemplos:
en la v1, añadir ejemplos y reglas (v4) empeoró el acierto en datos reales del 62 % al 46 %.
"""

from __future__ import annotations

P1 = """Eres un asistente que extrae las plazas de los anuncios de oposiciones de ayuntamientos del BOE.

Devuelve un JSON con:
- tipo_anuncio:
  - convocatoria: anuncia que se han publicado las bases de una convocatoria y abre plazo.
  - modificacion: rectifica, corrige, amplía o deja sin efecto un anuncio anterior.
  - otro: el texto no es un anuncio de empleo público.
- plazas: una entrada por cada plaza o puesto que aparezca en el anuncio, en el mismo orden.
  Si el anuncio no nombra ninguna plaza, la lista va vacía.

Cada plaza tiene:
- nombre: copia LITERALMENTE del anuncio el nombre de la plaza (las palabras que van justo después de
  "plaza de", "plazas de" o "puesto de"). No inventes ni traduzcas el nombre.
- categoria:
  - peon_limpieza_subalterno: peón, limpiador/a, lavandero/a, conserje, ordenanza (sin oficio).
  - oficios_mantenimiento: oficiales y ayudantes de oficio: albañil, electricista, jardinero, fontanero,
    pintor, mantenimiento, conductor, maquinista.
  - administrativo: administrativo/a, auxiliar administrativo/a, jefatura de negociado.
  - policia_bomberos: policía local (cualquier rango), bombero/a y mandos de bomberos.
  - informatica: técnico/a informático/a, sistemas, programación.
  - tecnico: titulados no informáticos: TAG, arquitecto, ingeniero, jurídico, economista, técnico de
    empleo, directores y jefaturas de servicio.
  - social_educacion: trabajador/a social, educador/a, monitor/a, ayuda a domicilio, bienestar social.
  - otra: cualquier otra plaza (sepulturero, encargado de cementerio, auxiliar de biblioteca...).
- sistema: oposicion | concurso_oposicion | concurso | libre_designacion | no_consta.
- acceso: libre ("turno libre") | promocion_interna | movilidad | no_consta.
- personal: funcionario (plazas de una "escala") | laboral ("plantilla de personal laboral") | no_consta.

Responde SOLO con el objeto JSON."""

PROMPTS: dict[str, str] = {"p1": P1}


def mensaje_usuario(texto: str, titulo: str = "") -> str:
    cabecera = f"Título: {titulo}\n" if titulo else ""
    return f"{cabecera}Anuncio:\n{texto}"

"""Esquema de salida del LLM (una lista de plazas por anuncio) y guardrails.

El número de plazas no lo decide la IA: lo saca `reglas.numero_de_plazas` (en las pruebas la IA ponía casi
siempre 1).

Lección de la v1: una categoría `varias` escondía plazas útiles ("Arquitecto + Peón" salía como `varias`).
Ahora cada plaza va por separado con sus propios datos.
"""

from __future__ import annotations

import re
import unicodedata
from typing import Literal

from pydantic import BaseModel, ConfigDict, Field, ValidationInfo, field_validator, model_validator

TipoAnuncio = Literal["convocatoria", "modificacion", "otro"]
Categoria = Literal[
    "peon_limpieza_subalterno",
    "oficios_mantenimiento",
    "administrativo",
    "policia_bomberos",
    "informatica",
    "tecnico",
    "social_educacion",
    "otra",
]
Sistema = Literal["oposicion", "concurso_oposicion", "concurso", "libre_designacion", "no_consta"]
Acceso = Literal["libre", "promocion_interna", "movilidad", "no_consta"]
Personal = Literal["funcionario", "laboral", "no_consta"]

CAMPOS_PLAZA = ("categoria", "sistema", "acceso", "personal")
MAX_PLAZAS = 30
_PREFIJO = re.compile(r"^(?:\w+ )?(?:plazas?|puestos?) de ", re.IGNORECASE)


def normalizar(texto: str) -> str:
    """Minúsculas, sin tildes y con espacios simples: para comparar citas con el texto original."""
    sin_tildes = unicodedata.normalize("NFKD", texto).encode("ascii", "ignore").decode()
    return re.sub(r"\s+", " ", sin_tildes).strip().lower()


class Plaza(BaseModel):
    model_config = ConfigDict(extra="forbid")

    nombre: str = Field(min_length=2, max_length=200, description="Denominación copiada literalmente del anuncio")
    categoria: Categoria
    sistema: Sistema
    acceso: Acceso
    personal: Personal

    @field_validator("nombre")
    @classmethod
    def nombre_debe_aparecer_en_el_texto(cls, valor: str, info: ValidationInfo) -> str:
        """Guardrail anti-alucinación: la plaza citada tiene que estar en el anuncio.

        Reparación: la IA a veces copia "plaza de Policía Local" en vez de "Policía Local" (invalidó el 5 % de
        los anuncios en la primera evaluación). Si el nombre no aparece tal cual pero sí sin ese prefijo, se
        acepta sin el prefijo. Nunca se acepta un nombre que no esté en el texto.
        """
        valor = valor.strip()
        texto = (info.context or {}).get("texto")
        if texto is None:
            return valor
        t = normalizar(texto)
        if normalizar(valor) in t:
            return valor
        sin_prefijo = _PREFIJO.sub("", valor)
        if sin_prefijo != valor and len(sin_prefijo) >= 2 and normalizar(sin_prefijo) in t:
            return sin_prefijo
        raise ValueError(f"la plaza '{valor}' no aparece en el texto del anuncio")

    def etiquetas(self) -> dict[str, str]:
        return {c: getattr(self, c) for c in CAMPOS_PLAZA}

    @property
    def abierta(self) -> bool:
        """Regla de negocio: cualquier persona de fuera puede presentarse."""
        return self.acceso == "libre"


class Anuncio(BaseModel):
    """Lo que el LLM debe devolver para cada anuncio."""

    model_config = ConfigDict(extra="forbid")

    tipo_anuncio: TipoAnuncio
    plazas: list[Plaza] = Field(default_factory=list, max_length=MAX_PLAZAS)

    @model_validator(mode="after")
    def coherencia(self) -> Anuncio:
        if self.tipo_anuncio == "convocatoria" and not self.plazas:
            raise ValueError("una convocatoria tiene que tener al menos una plaza")
        if self.tipo_anuncio == "otro" and self.plazas:
            raise ValueError("un texto que no es de empleo no puede tener plazas")
        return self


def puedo_presentarme(anuncio: Anuncio) -> bool:
    """Convocatoria con al menos una plaza en turno libre."""
    return anuncio.tipo_anuncio == "convocatoria" and any(p.abierta for p in anuncio.plazas)

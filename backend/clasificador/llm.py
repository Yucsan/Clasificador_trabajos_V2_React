"""Clientes de LLM. `OllamaLLM` habla con Ollama local; `LLMFalso` se usa en tests y en CI (sin GPU)."""

from __future__ import annotations

import json
from collections.abc import Callable
from typing import Protocol

import httpx

from clasificador.esquema import Anuncio


class LLM(Protocol):
    nombre: str

    def completar(self, sistema: str, usuario: str) -> str:
        """Devuelve el texto crudo que genera el modelo (se espera JSON)."""
        ...


class OllamaLLM:
    def __init__(self, modelo: str, url: str = "http://localhost:11434", timeout: float = 300.0) -> None:
        self.nombre = modelo
        self._cliente = httpx.Client(base_url=url, timeout=timeout)

    def completar(self, sistema: str, usuario: str) -> str:
        r = self._cliente.post(
            "/api/chat",
            json={
                "model": self.nombre,
                "messages": [{"role": "system", "content": sistema}, {"role": "user", "content": usuario}],
                # Salida estructurada: Ollama restringe la generación al JSON Schema de Pydantic.
                "format": Anuncio.model_json_schema(),
                "stream": False,
                # num_predict corta respuestas desbocadas (30 plazas caben de sobra en 3000 tokens).
                "options": {"temperature": 0, "num_ctx": 8192, "num_predict": 3000},
            },
        )
        r.raise_for_status()
        return r.json()["message"]["content"]


class LLMFalso:
    """LLM simulado: devuelve respuestas predefinidas (o calculadas) sin tocar la red."""

    def __init__(self, respuestas: list[str] | Callable[[str, str], str], nombre: str = "falso") -> None:
        self.nombre = nombre
        self._respuestas = respuestas
        self.llamadas = 0

    def completar(self, sistema: str, usuario: str) -> str:
        self.llamadas += 1
        if callable(self._respuestas):
            return self._respuestas(sistema, usuario)
        return self._respuestas[min(self.llamadas, len(self._respuestas)) - 1]


def plaza(**campos: object) -> dict:
    base = {
        "nombre": "Auxiliar Administrativo/a",
        "categoria": "administrativo",
        "sistema": "oposicion",
        "acceso": "libre",
        "personal": "funcionario",
    }
    base.update(campos)
    return base


def respuesta_json(tipo_anuncio: str = "convocatoria", plazas: list[dict] | None = None) -> str:
    """Respuesta del LLM falso con el formato esperado (para tests)."""
    return json.dumps(
        {"tipo_anuncio": tipo_anuncio, "plazas": [plaza()] if plazas is None else plazas}, ensure_ascii=False
    )

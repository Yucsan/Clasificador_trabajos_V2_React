"""Proceso diario: descarga los anuncios nuevos del BOE, los clasifica y actualiza los datos de la web.

    python backend/scripts/actualizar.py                 # desde el último día guardado hasta hoy
    python backend/scripts/actualizar.py --dias 90       # carga inicial
    python backend/scripts/actualizar.py --limite 5      # prueba rápida

Salida: data/web/convocatorias.json (lista de anuncios) y data/web/meta.json (fecha de actualización, modelo...).
Los textos completos se guardan en data/web/textos.jsonl para poder reclasificar sin volver a descargar.
"""

from __future__ import annotations

import argparse
import json
import os
import sys
import time
from datetime import UTC, date, datetime, timedelta
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from clasificador.boe import anuncios_del_dia, cliente, texto_del_anuncio  # noqa: E402
from clasificador.clasificador import Clasificador  # noqa: E402
from clasificador.llm import OllamaLLM  # noqa: E402
from clasificador.pipeline import pendiente, procesar  # noqa: E402

MODELO = os.getenv("OLLAMA_MODEL", "hf.co/Qwen/Qwen2.5-3B-Instruct-GGUF:Q4_K_M")
PROMPT = os.getenv("PROMPT_VERSION", "p1")


def cargar_json(ruta: Path, defecto):
    return json.loads(ruta.read_text(encoding="utf-8")) if ruta.exists() else defecto


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--dias", type=int, default=0, help="días hacia atrás (0 = desde el último guardado)")
    ap.add_argument("--hasta", type=date.fromisoformat, default=date.today())
    ap.add_argument("--limite", type=int, default=0, help="máximo de anuncios nuevos (pruebas)")
    ap.add_argument("--salida", type=Path, default=Path("data/web"))
    ap.add_argument("--url", default=os.getenv("OLLAMA_URL", "http://localhost:11434"))
    args = ap.parse_args()

    args.salida.mkdir(parents=True, exist_ok=True)
    ruta_textos = args.salida / "textos.jsonl"
    registros: dict[str, dict] = {r["id"]: r for r in cargar_json(args.salida / "convocatorias.json", [])}
    textos: dict[str, dict] = {}
    if ruta_textos.exists():
        for linea in ruta_textos.read_text(encoding="utf-8").splitlines():
            a = json.loads(linea)
            textos[a["id"]] = a

    if args.dias:
        desde = args.hasta - timedelta(days=args.dias)
    elif registros:
        desde = date.fromisoformat(max(r["fecha"] for r in registros.values()))  # se repite el último día
    else:
        desde = args.hasta - timedelta(days=7)

    # 1. Descargar lo nuevo
    nuevos = []
    with cliente() as c:
        dia = desde
        while dia <= args.hasta:
            if dia.weekday() != 6:  # no hay BOE en domingo
                for a in anuncios_del_dia(c, dia):
                    if a["id"] not in textos and (not args.limite or len(nuevos) < args.limite):
                        a["texto"] = texto_del_anuncio(c, a["id"])
                        textos[a["id"]] = a
                        nuevos.append(a["id"])
            dia += timedelta(days=1)
    with ruta_textos.open("w", encoding="utf-8") as f:
        for a in sorted(textos.values(), key=lambda x: (x["fecha"], x["id"])):
            f.write(json.dumps(a, ensure_ascii=False) + "\n")

    # 2. Clasificar lo nuevo y lo que quedó pendiente (guardando cada 10 para no perder trabajo si algo falla)
    por_hacer = nuevos + [i for i, r in registros.items() if pendiente(r) and i not in nuevos]
    print(f"Anuncios nuevos: {len(nuevos)}. A clasificar: {len(por_hacer)}", flush=True)
    clasificador = Clasificador(OllamaLLM(MODELO, args.url), prompt=PROMPT)
    inicio = time.perf_counter()
    try:
        for k, ident in enumerate(por_hacer, 1):
            previos = registros.get(ident, {}).get("intentos", 0)
            registros[ident] = procesar(textos[ident], clasificador, previos)
            r = registros[ident]
            estado = f"{len(r['plazas'])} plazas" if r["clasificado"] else f"SIN CLASIFICAR ({r['error'][:80]})"
            print(f"  {k}/{len(por_hacer)} {ident} {r.get('municipio') or r.get('organismo')}: {estado}", flush=True)
            if k % 10 == 0:
                guardar(args.salida, registros, round(time.perf_counter() - inicio))
    finally:
        meta = guardar(args.salida, registros, round(time.perf_counter() - inicio))
    print(json.dumps(meta, ensure_ascii=False))


def guardar(salida: Path, registros: dict[str, dict], segundos: int) -> dict:
    """Escribe convocatorias.json y meta.json (solo anuncios ya clasificados o pendientes, nunca a medias)."""
    ordenados = sorted(registros.values(), key=lambda r: (r["fecha"], r["id"]), reverse=True)
    (salida / "convocatorias.json").write_text(json.dumps(ordenados, ensure_ascii=False, indent=1), encoding="utf-8")
    meta = {
        "actualizado": datetime.now(UTC).isoformat(timespec="seconds"),
        "modelo": MODELO,
        "prompt": PROMPT,
        "anuncios": len(ordenados),
        "plazas": sum(len(r["plazas"]) for r in ordenados),
        "sin_clasificar": sum(not r["clasificado"] for r in ordenados),
        "desde": min((r["fecha"] for r in ordenados), default=None),
        "segundos_clasificando": segundos,
    }
    (salida / "meta.json").write_text(json.dumps(meta, ensure_ascii=False, indent=1), encoding="utf-8")
    return meta


if __name__ == "__main__":
    main()

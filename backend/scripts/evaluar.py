"""Evaluación offline por plaza: compara configuraciones (modelo:prompt) con el conjunto etiquetado.

    python backend/scripts/evaluar.py --config "hf.co/Qwen/Qwen2.5-3B-Instruct-GGUF:Q4_K_M:p1"

Cada ejecución añade una fila a experimentos/experimentos.csv y guarda las predicciones en
experimentos/predicciones/ (ignoradas por git) para revisar los fallos.
"""

from __future__ import annotations

import argparse
import csv
import json
import os
import platform
import subprocess
import sys
import time
from datetime import datetime
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from clasificador.clasificador import ClasificacionInvalida, Clasificador  # noqa: E402
from clasificador.evaluacion import resumir  # noqa: E402
from clasificador.llm import OllamaLLM  # noqa: E402

COLUMNAS = [
    "fecha", "commit", "maquina", "modelo", "prompt", "n_anuncios", "n_plazas", "anuncio_perfecto",
    "acc_tipo_anuncio", "recall_plazas", "precision_plazas", "acc_categoria", "acc_sistema", "acc_acceso",
    "acc_personal", "f1_macro_categoria", "precision_plaza_abierta", "recall_plaza_abierta",
    "f1_plaza_abierta", "precision_puedo_presentarme", "recall_puedo_presentarme", "tasa_invalidas",
    "reintentos", "latencia_media_s", "duracion_total_s",
]  # fmt: skip


def commit_actual() -> str:
    try:
        return subprocess.check_output(
            ["git", "rev-parse", "--short", "HEAD"], text=True, stderr=subprocess.DEVNULL
        ).strip()
    except (OSError, subprocess.CalledProcessError):
        return "sin-git"


def maquina() -> str:
    """Dónde se midió la latencia: no es lo mismo el portátil que GitHub Actions."""
    if os.getenv("GITHUB_ACTIONS"):
        return "github-actions"
    return platform.node() or "local"


def evaluar(config: str, ejemplos: list[dict], url: str, salida: Path) -> dict:
    modelo, _, prompt = config.rpartition(":")
    clasificador = Clasificador(OllamaLLM(modelo, url), prompt=prompt)
    verdades, predicciones, latencias, reintentos = [], [], [], 0
    nombre = f"{datetime.now():%Y%m%d_%H%M%S}_{modelo.replace(':', '-').replace('/', '_')}_{prompt}"
    (salida / "predicciones").mkdir(parents=True, exist_ok=True)
    inicio = time.perf_counter()
    with (salida / "predicciones" / f"{nombre}.jsonl").open("w", encoding="utf-8") as f:
        for i, ej in enumerate(ejemplos, 1):
            t0 = time.perf_counter()
            try:
                r = clasificador.clasificar(ej["texto"], ej["titulo"])
                pred, error = r.anuncio.model_dump(), None
                reintentos += r.intentos - 1
            except ClasificacionInvalida as e:
                pred, error = None, e.errores
            latencias.append((time.perf_counter() - t0) * 1000)
            verdades.append(ej["etiquetas"])
            predicciones.append(pred)
            fila = {"id": ej["id"], "verdad": ej["etiquetas"], "prediccion": pred, "error": error}
            f.write(json.dumps(fila, ensure_ascii=False) + "\n")
            n_pred = len(pred["plazas"]) if pred else "-"
            estado = "INVALIDA" if pred is None else f"{n_pred}/{len(ej['etiquetas']['plazas'])} plazas"
            print(f"  [{prompt}] {i}/{len(ejemplos)} {estado} {latencias[-1] / 1000:.1f}s", flush=True)
    res = resumir(verdades, predicciones, latencias, reintentos)
    res.update(
        {
            "fecha": datetime.now().isoformat(timespec="seconds"),
            "commit": commit_actual(),
            "maquina": maquina(),
            "modelo": modelo,
            "prompt": prompt,
            "duracion_total_s": time.perf_counter() - inicio,
        }
    )
    return res


def guardar(res: dict, csv_path: Path) -> None:
    nuevo = not csv_path.exists()
    with csv_path.open("a", newline="", encoding="utf-8") as f:
        w = csv.DictWriter(f, fieldnames=COLUMNAS)
        if nuevo:
            w.writeheader()
        w.writerow({k: (round(v, 4) if isinstance(v, float) else v) for k, v in res.items() if k in COLUMNAS})


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--config", action="append", required=True, help="modelo:prompt")
    ap.add_argument("--datos", type=Path, default=Path("data/validacion_plazas.jsonl"))
    ap.add_argument("--limite", type=int, default=0)
    ap.add_argument("--url", default=os.getenv("OLLAMA_URL", "http://localhost:11434"))
    ap.add_argument("--salida", type=Path, default=Path("experimentos"))
    args = ap.parse_args()

    ejemplos = [json.loads(linea) for linea in args.datos.read_text(encoding="utf-8").splitlines() if linea]
    if args.limite:
        ejemplos = ejemplos[: args.limite]
    for config in args.config:
        print(f"Evaluando {config} con {len(ejemplos)} anuncios...", flush=True)
        res = evaluar(config, ejemplos, args.url, args.salida)
        guardar(res, args.salida / "experimentos.csv")
        claves = ("anuncio_perfecto", "recall_plazas", "acc_categoria", "acc_acceso", "recall_plaza_abierta",
                  "precision_plaza_abierta", "tasa_invalidas", "latencia_media_s")  # fmt: skip
        print(json.dumps({k: round(res[k], 3) for k in claves}, ensure_ascii=False))


if __name__ == "__main__":
    main()

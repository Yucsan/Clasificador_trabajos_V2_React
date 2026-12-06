# Convocatorias de empleo público en Andalucía (V2, React)

[![CI](https://github.com/Yucsan/Clasificador_trabajos_V2_React/actions/workflows/ci.yml/badge.svg)](https://github.com/Yucsan/Clasificador_trabajos_V2_React/actions/workflows/ci.yml)
[![Actualizar convocatorias](https://github.com/Yucsan/Clasificador_trabajos_V2_React/actions/workflows/actualizar.yml/badge.svg)](https://github.com/Yucsan/Clasificador_trabajos_V2_React/actions/workflows/actualizar.yml)

> **EN:** A free web app listing public-sector job openings from Andalusian local governments. Every day a
> GitHub Actions job downloads new announcements from the Spanish Official Gazette (BOE) open-data API,
> extracts each position with a local LLM (Ollama + Qwen2.5 3B on the runner's CPU: no GPU, no paid API),
> validates it with Pydantic guardrails, adds rule-based fields (municipality, deadline) and commits the
> data. A React + TypeScript front end filters it by province, job type, open/internal access and deadline.

Una web gratuita para buscar plazas de empleo público de ayuntamientos y entidades locales de Andalucía
**plaza por plaza**, con filtros de provincia, municipio, tipo de plaza, turno libre y plazo abierto.

Es la segunda versión de [clasificador-convocatorias](https://github.com/Yucsan/clasificador-convocatorias)
(V1), donde se compararon modelos y prompts con métricas. La V2 aplica lo aprendido allí y lo convierte en
un producto.

## Cómo funciona

```
Cada día, de lunes a sábado (GitHub Actions, gratis en repos públicos)
  1. API de datos abiertos del BOE ─► anuncios nuevos de Administración Local de Andalucía
  2. Reglas (sin IA)  ─► organismo, municipio, provincia, plazo y fin de plazo estimado, enlace
  3. LLM local        ─► lista de plazas: nombre, categoría, sistema, turno, tipo de personal
     Ollama + Qwen2.5 3B en la CPU de la máquina de GitHub, salida restringida a JSON Schema
  4. Guardrails       ─► Pydantic: valores cerrados, sin campos inventados, el nombre de cada plaza
                         tiene que aparecer en el anuncio; si falla, 1 reintento; si no, "sin clasificar"
  5. Reglas           ─► número de plazas ("Cuarenta y tres plazas de…")
  6. commit de data/web/*.json
          │
          ▼
Web estática React + TypeScript (Vite): filtra en el navegador, sin servidor
```

**Qué hace la IA y qué hacen las reglas.** Lo que el BOE escribe siempre igual (organismo, plazo, número de
plazas) se saca con reglas: no fallan, no tardan y se prueban con tests. La IA se usa solo donde hace falta
entender el texto: separar las plazas y clasificarlas. En las primeras pruebas la IA ponía casi siempre
"1 plaza"; las reglas aciertan el número en las 114 plazas del conjunto de validación.

## Novedades respecto a la V1

| V1 | V2 |
|---|---|
| Una etiqueta por anuncio; si había varias plazas, `varias` | **Una fila por plaza**: "Arquitecto + Peón" ya no esconde la plaza de peón |
| API que clasifica bajo demanda (~10 s) | **Todo clasificado de antemano** cada día: la web filtra al instante |
| Sin interfaz | **Web React** con filtros, plazos y enlace al anuncio oficial |
| Solo evaluación | **Proceso diario automático** en GitHub Actions, sin servidor ni GPU |

## Resultados

RESULTADOS_AQUI

## Estructura

| Carpeta | Contenido |
|---|---|
| `backend/clasificador/` | esquema y guardrails, prompts, cliente Ollama, reglas del BOE, proceso de cada anuncio |
| `backend/scripts/actualizar.py` | proceso diario (descarga, reglas, IA, guardado) |
| `backend/scripts/evaluar.py` | evaluación por plaza contra el conjunto etiquetado |
| `data/validacion_plazas.jsonl` | 80 anuncios del BOE etiquetados a mano, plaza por plaza (114 plazas) |
| `data/web/` | datos que lee la web (los actualiza el proceso diario) |
| `experimentos/experimentos.csv` | una fila por evaluación: fecha, commit, máquina, modelo, prompt y métricas |
| `web/` | React + TypeScript + Vite; tests con Vitest y Testing Library |
| `.github/workflows/` | `ci.yml` (lint, tests y build en cada push) y `actualizar.yml` (proceso diario) |

## Uso en local

```bash
# Backend (Python 3.12+ y Ollama)
ollama pull hf.co/Qwen/Qwen2.5-3B-Instruct-GGUF:Q4_K_M
python -m venv .venv && .venv/Scripts/pip install -r backend/requirements-dev.txt   # Linux/Mac: .venv/bin/pip
python backend/scripts/actualizar.py --dias 7          # descarga y clasifica la última semana
pytest && ruff check .

# Web (Node 22)
cd web && npm install
npm run dev                                            # http://localhost:5173
npm test
```

## Limitaciones

- Solo el **BOE**: recoge todas las convocatorias de plazas de entidades locales (el plazo empieza a contar
  desde su publicación en el BOE), pero no las **bolsas de empleo temporales**, que suelen salir solo en el
  boletín de cada provincia (BOP), ni las oposiciones de la Junta (BOJA).
- El **fin de plazo es una estimación**: descuenta fines de semana y festivos nacionales, no los autonómicos ni
  los locales.
- **80 anuncios de validación** (114 plazas): sirven para comparar versiones, no para dar una cifra muy precisa.
  Algunas categorías tienen muy pocos ejemplos (informática: 2 plazas; peón y limpieza: 3).
- La IA puede equivocarse: la web lo avisa y enlaza siempre al anuncio oficial.

Datos: Agencia Estatal Boletín Oficial del Estado ([datos abiertos](https://www.boe.es/datosabiertos/)).
Proyecto independiente, sin relación con el BOE ni con las administraciones convocantes.

"""Métricas por plaza. Las plazas de la IA se emparejan con las etiquetadas por su nombre."""

from __future__ import annotations

from statistics import mean

from clasificador.esquema import CAMPOS_PLAZA, normalizar


def precision_recall_f1(vp: int, fp: int, fn: int) -> tuple[float, float, float]:
    precision = vp / (vp + fp) if vp + fp else 0.0
    recall = vp / (vp + fn) if vp + fn else 0.0
    f1 = 2 * precision * recall / (precision + recall) if precision + recall else 0.0
    return precision, recall, f1


def emparejar(verdad: list[dict], prediccion: list[dict]) -> list[tuple[dict, dict | None]]:
    """Para cada plaza etiquetada, la plaza predicha que le corresponde (o None).

    Primero por nombre idéntico (normalizado); si no, por nombre contenido en el otro. Cada plaza predicha
    se usa una sola vez y se respeta el orden, porque un anuncio puede repetir nombre con turnos distintos.
    """
    libres = list(range(len(prediccion)))
    pares: list[tuple[dict, dict | None]] = []
    for criterio in ("igual", "contiene"):
        for v in verdad:
            if any(par[0] is v for par in pares):
                continue
            nv = normalizar(v["nombre"])
            for i in libres:
                np_ = normalizar(prediccion[i]["nombre"])
                if (criterio == "igual" and nv == np_) or (criterio == "contiene" and (nv in np_ or np_ in nv)):
                    pares.append((v, prediccion[i]))
                    libres.remove(i)
                    break
    emparejadas = {id(v) for v, _ in pares}
    pares += [(v, None) for v in verdad if id(v) not in emparejadas]
    return pares


def _abierta(p: dict) -> bool:
    return p["acceso"] == "libre"


def _puedo(anuncio: dict | None) -> bool:
    return bool(anuncio) and anuncio["tipo_anuncio"] == "convocatoria" and any(map(_abierta, anuncio["plazas"]))


def resumir(
    verdades: list[dict], predicciones: list[dict | None], latencias_ms: list[float], reintentos: int
) -> dict[str, float]:
    """`predicciones[i]` es None si el LLM no dio una respuesta válida: cuenta como fallo en todo."""
    n = len(verdades)
    tipo_ok = encontradas = total_verdad = total_pred = 0
    aciertos = dict.fromkeys(CAMPOS_PLAZA, 0)
    anuncios_perfectos = 0
    vp_abierta = fp_abierta = fn_abierta = 0
    vp_puedo = fp_puedo = fn_puedo = 0
    por_categoria: dict[str, list[int]] = {}

    for v, p in zip(verdades, predicciones, strict=True):
        pred_plazas = p["plazas"] if p else []
        total_verdad += len(v["plazas"])
        total_pred += len(pred_plazas)
        tipo_bien = p is not None and p["tipo_anuncio"] == v["tipo_anuncio"]
        tipo_ok += tipo_bien
        pares = emparejar(v["plazas"], pred_plazas)
        perfecto = tipo_bien and len(pred_plazas) == len(v["plazas"])
        usadas = set()
        for pv, pp in pares:
            cat = por_categoria.setdefault(pv["categoria"], [0, 0, 0])  # vp, fp, fn
            if pp is None:
                perfecto = False
                fn_abierta += _abierta(pv)
                cat[2] += 1
                continue
            usadas.add(id(pp))
            encontradas += 1
            for campo in aciertos:
                aciertos[campo] += pp[campo] == pv[campo]
            perfecto = perfecto and all(pp[c] == pv[c] for c in CAMPOS_PLAZA)
            vp_abierta += _abierta(pv) and _abierta(pp)
            fp_abierta += _abierta(pp) and not _abierta(pv)
            fn_abierta += _abierta(pv) and not _abierta(pp)
            if pp["categoria"] == pv["categoria"]:
                cat[0] += 1
            else:
                cat[2] += 1
                por_categoria.setdefault(pp["categoria"], [0, 0, 0])[1] += 1
        for pp in pred_plazas:
            if id(pp) not in usadas:  # plaza inventada o mal partida
                fp_abierta += _abierta(pp)
                por_categoria.setdefault(pp["categoria"], [0, 0, 0])[1] += 1
        anuncios_perfectos += perfecto
        vp_puedo += _puedo(v) and _puedo(p)
        fp_puedo += _puedo(p) and not _puedo(v)
        fn_puedo += _puedo(v) and not _puedo(p)

    res: dict[str, float] = {"n_anuncios": n, "n_plazas": total_verdad}
    res["anuncio_perfecto"] = anuncios_perfectos / n
    res["acc_tipo_anuncio"] = tipo_ok / n
    res["recall_plazas"] = encontradas / total_verdad if total_verdad else 0.0
    res["precision_plazas"] = encontradas / total_pred if total_pred else 0.0
    for campo, ok in aciertos.items():
        # Sobre todas las plazas etiquetadas: una plaza no encontrada cuenta como fallo.
        res[f"acc_{campo}"] = ok / total_verdad if total_verdad else 0.0
    f1s = [precision_recall_f1(*vals)[2] for c, vals in por_categoria.items() if vals[0] + vals[2] > 0]
    res["f1_macro_categoria"] = mean(f1s) if f1s else 0.0
    pr, rc, f1 = precision_recall_f1(vp_abierta, fp_abierta, fn_abierta)
    res.update({"precision_plaza_abierta": pr, "recall_plaza_abierta": rc, "f1_plaza_abierta": f1})
    pr, rc, _ = precision_recall_f1(vp_puedo, fp_puedo, fn_puedo)
    res.update({"precision_puedo_presentarme": pr, "recall_puedo_presentarme": rc})
    res["tasa_invalidas"] = sum(p is None for p in predicciones) / n
    res["reintentos"] = reintentos
    res["latencia_media_s"] = mean(latencias_ms) / 1000 if latencias_ms else 0.0
    return res

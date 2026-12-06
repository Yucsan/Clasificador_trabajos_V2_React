import json
from datetime import date
from pathlib import Path

import pytest
from clasificador.clasificador import ClasificacionInvalida, Clasificador
from clasificador.esquema import Anuncio, puedo_presentarme
from clasificador.evaluacion import emparejar, resumir
from clasificador.llm import LLMFalso, plaza, respuesta_json
from clasificador.reglas import fin_de_plazo, numero_en_letras, numeros_de_plazas, organismo, plazo

DATOS = Path(__file__).resolve().parents[2] / "data"
TEXTO = (
    "se han publicado las bases que han de regir la convocatoria para proveer:\n"
    "Una plaza de Arquitecto/a, perteneciente a la escala de Administración Especial, por el sistema de "
    "oposición, en turno libre.\n"
    "Dos plazas de Peón de Limpieza de la plantilla de personal laboral fijo, por el sistema de "
    "concurso-oposición, en turno libre.\n"
    "El plazo de presentación de solicitudes será de veinte días hábiles a contar desde el siguiente."
)

# --- guardrails ---


def test_lista_de_plazas_valida():
    crudo = respuesta_json(plazas=[plaza(nombre="Arquitecto/a", categoria="tecnico"), plaza(nombre="Peón de Limpieza")])
    r = Clasificador(LLMFalso([crudo])).clasificar(TEXTO)
    assert [p.nombre for p in r.anuncio.plazas] == ["Arquitecto/a", "Peón de Limpieza"]


def test_plaza_inventada_se_rechaza_y_se_reintenta():
    llm = LLMFalso(
        [respuesta_json(plazas=[plaza(nombre="Astronauta")]), respuesta_json(plazas=[plaza(nombre="Arquitecto/a")])]
    )
    r = Clasificador(llm).clasificar(TEXTO)
    assert r.intentos == 2


def test_convocatoria_sin_plazas_se_rechaza():
    with pytest.raises(ClasificacionInvalida):
        Clasificador(LLMFalso([respuesta_json(plazas=[])]), max_intentos=1).clasificar(TEXTO)


def test_texto_que_no_es_de_empleo_no_puede_tener_plazas():
    with pytest.raises(ClasificacionInvalida):
        Clasificador(LLMFalso([respuesta_json("otro", [plaza(nombre="Arquitecto/a")])]), max_intentos=1).clasificar(
            TEXTO
        )


def test_campo_inventado_se_rechaza():
    crudo = json.dumps({"tipo_anuncio": "convocatoria", "plazas": [plaza(nombre="Arquitecto/a", sueldo=2000)]})
    with pytest.raises(ClasificacionInvalida):
        Clasificador(LLMFalso([crudo]), max_intentos=1).clasificar(TEXTO)


def test_puedo_presentarme_si_alguna_plaza_es_libre():
    a = Anuncio.model_validate(
        {"tipo_anuncio": "convocatoria", "plazas": [plaza(acceso="promocion_interna"), plaza(acceso="libre")]}
    )
    assert puedo_presentarme(a)
    b = Anuncio.model_validate({"tipo_anuncio": "convocatoria", "plazas": [plaza(acceso="promocion_interna")]})
    assert not puedo_presentarme(b)


# --- reglas ---


@pytest.mark.parametrize(
    ("texto", "n"), [("Una", 1), ("Dos", 2), ("Cuarenta y tres", 43), ("Setenta y nueve", 79), ("veinte", 20)]
)
def test_numero_en_letras(texto, n):
    assert numero_en_letras(texto) == n


def test_numeros_de_plazas_con_nombre_repetido():
    t = "Tres plazas de Policía Local, en turno libre. Nueve plazas de Policía Local, en turno de movilidad."
    assert numeros_de_plazas(t, ["Policía Local", "Policía Local"]) == [3, 9]


def test_organismo():
    o = organismo("Resolución de 5 de octubre de 2026, del Ayuntamiento de Alcalá de Guadaíra (Sevilla), referente a")
    assert o == {
        "organismo": "Ayuntamiento de Alcalá de Guadaíra",
        "municipio": "Alcalá de Guadaíra",
        "provincia": "Sevilla",
    }


def test_plazo_y_fin_de_plazo():
    assert plazo(TEXTO) == (20, "hábiles")
    # 2 dic 2026 + 20 hábiles: salta fines de semana, 8 y 25 de diciembre y 1 de enero
    assert fin_de_plazo(date(2026, 12, 2), 20, "hábiles") == date(2027, 1, 4)
    # naturales: si el último día es domingo, pasa al lunes
    assert fin_de_plazo(date(2026, 11, 7), 15, "naturales") == date(2026, 11, 23)


# --- evaluación ---


def test_emparejar_respeta_orden_con_nombres_repetidos():
    v = [plaza(nombre="Policía Local", acceso="libre"), plaza(nombre="Policía Local", acceso="movilidad")]
    p = [plaza(nombre="Policía Local", acceso="libre"), plaza(nombre="Policía Local", acceso="movilidad")]
    assert [(a["acceso"], b["acceso"]) for a, b in emparejar(v, p)] == [("libre", "libre"), ("movilidad", "movilidad")]


def test_resumir_plaza_no_encontrada_cuenta_como_fallo():
    verdad = {"tipo_anuncio": "convocatoria", "plazas": [plaza(nombre="A"), plaza(nombre="B", categoria="tecnico")]}
    pred = {"tipo_anuncio": "convocatoria", "plazas": [plaza(nombre="A")]}
    res = resumir([verdad, verdad], [pred, None], [1000, 3000], reintentos=0)
    assert res["recall_plazas"] == 0.25
    assert res["precision_plazas"] == 1.0
    assert res["anuncio_perfecto"] == 0
    assert res["tasa_invalidas"] == 0.5
    assert res["latencia_media_s"] == 2.0


# --- datos ---


def test_conjunto_de_validacion_cumple_el_esquema_y_las_reglas():
    filas = [
        json.loads(linea) for linea in (DATOS / "validacion_plazas.jsonl").read_text(encoding="utf-8").splitlines()
    ]
    assert len(filas) == 80
    for f in filas:
        e = f["etiquetas"]
        plazas_llm = [{k: v for k, v in p.items() if k != "numero"} for p in e["plazas"]]
        Anuncio.model_validate({"tipo_anuncio": e["tipo_anuncio"], "plazas": plazas_llm}, context={"texto": f["texto"]})
        assert numeros_de_plazas(f["texto"], [p["nombre"] for p in e["plazas"]]) == [p["numero"] for p in e["plazas"]]


# --- pipeline ---

ANUNCIO = {
    "id": "BOE-A-2026-00001",
    "fecha": "2026-12-02",
    "titulo": "Resolución de 25 de noviembre de 2026, del Ayuntamiento de Utrera (Sevilla), referente a la",
    "texto": TEXTO,
}


def test_procesar_une_reglas_e_ia():
    from clasificador.pipeline import procesar

    crudo = respuesta_json(plazas=[plaza(nombre="Arquitecto/a", categoria="tecnico"), plaza(nombre="Peón de Limpieza")])
    r = procesar(ANUNCIO, Clasificador(LLMFalso([crudo])))
    assert r["clasificado"] is True
    assert r["municipio"] == "Utrera" and r["provincia"] == "Sevilla"
    assert r["fin_plazo_estimado"] == "2027-01-04"
    assert [p["numero"] for p in r["plazas"]] == [1, 2]
    assert r["url_html"].endswith("BOE-A-2026-00001")


def test_procesar_si_la_ia_falla_guarda_el_anuncio_pendiente():
    from clasificador.pipeline import pendiente, procesar

    r = procesar(ANUNCIO, Clasificador(LLMFalso(["basura"]), max_intentos=1))
    assert r["clasificado"] is False and r["plazas"] == [] and r["intentos"] == 1
    assert r["municipio"] == "Utrera"  # las reglas no dependen de la IA
    assert pendiente(r)
    assert not pendiente(r | {"intentos": 3})


def test_procesar_si_la_ia_tarda_demasiado_no_rompe_el_proceso():
    import httpx
    from clasificador.pipeline import pendiente, procesar

    def lento(sistema, usuario):
        raise httpx.ReadTimeout("timed out")

    r = procesar(ANUNCIO, Clasificador(LLMFalso(lento)), intentos_previos=1)
    assert r["clasificado"] is False and r["intentos"] == 2 and "tardó" in r["error"]
    assert pendiente(r)


@pytest.mark.parametrize("crudo", ["plaza de Peón de Limpieza", "Puesto de Peón de Limpieza", "Peón de Limpieza"])
def test_se_quita_el_prefijo_plaza_de(crudo):
    r = Clasificador(LLMFalso([respuesta_json(plazas=[plaza(nombre=crudo)])])).clasificar(TEXTO)
    assert r.anuncio.plazas[0].nombre == "Peón de Limpieza"


def test_quitar_el_prefijo_no_salva_un_nombre_inventado():
    with pytest.raises(ClasificacionInvalida):
        Clasificador(
            LLMFalso([respuesta_json(plazas=[plaza(nombre="plaza de Astronauta")])]), max_intentos=1
        ).clasificar(TEXTO)

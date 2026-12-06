import { useEffect, useMemo, useState } from "react";
import { Formulario } from "./componentes/Formulario";
import { TarjetaPlaza, TextoPlazo } from "./componentes/TarjetaPlaza";
import {
  type Anuncio,
  aplanar,
  type Filtros,
  filtrar,
  filtrosAUrl,
  filtrosDeUrl,
  type Meta,
  sinClasificar,
} from "./filtros";

const POR_PAGINA = 30;

interface Props {
  /** Para tests: datos ya cargados y fecha fija. */
  datosIniciales?: { anuncios: Anuncio[]; meta: Meta | null };
  hoy?: Date;
}

export default function App({ datosIniciales, hoy: hoyProp }: Props) {
  // Fecha fija durante la visita (si no, cada render crearía un Date nuevo y recalcularía todo).
  const [hoy] = useState(() => hoyProp ?? new Date());
  const [anuncios, setAnuncios] = useState<Anuncio[] | null>(datosIniciales?.anuncios ?? null);
  const [meta, setMeta] = useState<Meta | null>(datosIniciales?.meta ?? null);
  const [error, setError] = useState<string | null>(null);
  const [filtros, setFiltros] = useState<Filtros>(() => filtrosDeUrl(window.location.search));
  const [visibles, setVisibles] = useState(POR_PAGINA);

  useEffect(() => {
    if (datosIniciales) return;
    const base = import.meta.env.BASE_URL;
    Promise.all([
      fetch(`${base}datos/convocatorias.json`).then((r) => {
        if (!r.ok) throw new Error(`HTTP ${r.status}`);
        return r.json() as Promise<Anuncio[]>;
      }),
      fetch(`${base}datos/meta.json`)
        .then((r) => (r.ok ? (r.json() as Promise<Meta>) : null))
        .catch(() => null),
    ])
      .then(([a, m]) => {
        setAnuncios(a);
        setMeta(m);
      })
      .catch((e: Error) => setError(e.message));
  }, [datosIniciales]);

  useEffect(() => {
    window.history.replaceState(null, "", `${window.location.pathname}${filtrosAUrl(filtros)}`);
    setVisibles(POR_PAGINA);
  }, [filtros]);

  const filas = useMemo(() => (anuncios ? aplanar(anuncios) : []), [anuncios]);
  const resultado = useMemo(() => filtrar(filas, filtros, hoy), [filas, filtros, hoy]);
  const pendientes = useMemo(() => (anuncios ? sinClasificar(anuncios, filtros, hoy) : []), [anuncios, filtros, hoy]);
  const nAnuncios = new Set(resultado.map((r) => r.anuncio.id)).size;

  return (
    <>
      <header className="cabecera">
        <h1>Convocatorias de empleo público en Andalucía</h1>
        <p>
          Plazas de ayuntamientos y otras entidades locales de Andalucía publicadas en el <abbr>BOE</abbr>,
          separadas plaza por plaza y actualizadas cada día.
        </p>
        {meta && (
          <p className="meta">
            Actualizado el {new Date(meta.actualizado).toLocaleDateString("es-ES")} · {meta.plazas} plazas en{" "}
            {meta.anuncios} anuncios
          </p>
        )}
      </header>

      <aside className="aviso" role="note">
        <strong>Aviso:</strong> la clasificación la hace una inteligencia artificial y puede contener errores. El
        fin de plazo es una estimación (no cuenta festivos autonómicos ni locales). Antes de presentarte,
        comprueba siempre el anuncio oficial.
      </aside>

      <main>
        <Formulario filtros={filtros} onChange={setFiltros} />

        {error && <p className="estado error">No se han podido cargar los datos ({error}).</p>}
        {!anuncios && !error && <p className="estado">Cargando convocatorias…</p>}

        {anuncios && (
          <section aria-live="polite" aria-label="Resultados">
            <h2 className="recuento">
              {resultado.length === 1 ? "1 plaza" : `${resultado.length} plazas`} en{" "}
              {nAnuncios === 1 ? "1 anuncio" : `${nAnuncios} anuncios`}
            </h2>
            {resultado.length === 0 && (
              <p className="estado">Ninguna plaza cumple los filtros. Prueba a quitar alguno.</p>
            )}
            <div className="lista">
              {resultado.slice(0, visibles).map((fila) => (
                <TarjetaPlaza key={fila.clave} fila={fila} hoy={hoy} />
              ))}
            </div>
            {visibles < resultado.length && (
              <button type="button" className="mas" onClick={() => setVisibles((v) => v + POR_PAGINA)}>
                Ver más ({resultado.length - visibles} restantes)
              </button>
            )}

            {pendientes.length > 0 && (
              <details className="pendientes">
                <summary>
                  {pendientes.length === 1
                    ? "1 anuncio que la IA no pudo clasificar"
                    : `${pendientes.length} anuncios que la IA no pudo clasificar`}{" "}
                  (revísalos a mano)
                </summary>
                <ul>
                  {pendientes.map((a) => (
                    <li key={a.id}>
                      <a href={a.url_html} target="_blank" rel="noopener noreferrer">
                        {a.organismo ?? a.titulo}
                      </a>{" "}
                      — <TextoPlazo fin={a.fin_plazo_estimado} hoy={hoy} frase={null} />
                    </li>
                  ))}
                </ul>
              </details>
            )}
          </section>
        )}
      </main>

      <footer className="pie">
        <p>
          Fuente de los datos: Agencia Estatal Boletín Oficial del Estado (
          <a href="https://www.boe.es/datosabiertos/">datos abiertos del BOE</a>). Proyecto independiente, sin
          relación con el BOE ni con las administraciones convocantes.
        </p>
        <p>
          Clasificación con {meta?.modelo.split("/").pop()?.split("-GGUF")[0] ?? "un modelo de lenguaje"} ejecutado
          en GitHub Actions ·{" "}
          <a href="https://github.com/Yucsan/Clasificador_trabajos_V2_React">código en GitHub</a>
        </p>
      </footer>
    </>
  );
}

import { ACCESOS, CATEGORIAS, diasRestantes, type FilaPlaza, PERSONAL, SISTEMAS } from "../filtros";

const fecha = (iso: string) => {
  const [a, m, d] = iso.split("-");
  return `${d}/${m}/${a}`;
};

export function TextoPlazo({ fin, hoy, frase }: { fin: string | null; hoy: Date; frase: string | null }) {
  const dias = diasRestantes(fin, hoy);
  if (dias === null || !fin) return <span className="plazo desconocido">Plazo no indicado en el anuncio</span>;
  if (dias < 0) return <span className="plazo cerrado">Plazo cerrado (aprox. el {fecha(fin)})</span>;
  const cuando = dias === 0 ? "hoy es el último día" : dias === 1 ? "queda 1 día" : `quedan ${dias} días`;
  return (
    <span className={`plazo ${dias <= 3 ? "urgente" : "abierto"}`} title={frase ?? undefined}>
      Plazo abierto: {cuando} (hasta aprox. el {fecha(fin)})
    </span>
  );
}

export function TarjetaPlaza({ fila, hoy }: { fila: FilaPlaza; hoy: Date }) {
  const a = fila.anuncio;
  const frase = a.plazo_dias ? `${a.plazo_dias} días ${a.plazo_tipo} desde el día siguiente a la publicación` : null;
  return (
    <article className="tarjeta">
      <header>
        <h3>
          {fila.nombre}
          {fila.numero > 1 && <span className="numero"> · {fila.numero} plazas</span>}
        </h3>
        <p className="organismo">
          {a.organismo ?? "Organismo no identificado"}
          {a.provincia && ` (${a.provincia})`}
        </p>
      </header>
      <ul className="etiquetas" aria-label="Características">
        <li className="cat">{CATEGORIAS[fila.categoria]}</li>
        <li className={fila.acceso === "libre" ? "libre" : ""}>{ACCESOS[fila.acceso]}</li>
        <li>{SISTEMAS[fila.sistema]}</li>
        <li>{PERSONAL[fila.personal]}</li>
      </ul>
      <p>
        <TextoPlazo fin={a.fin_plazo_estimado} hoy={hoy} frase={frase} />
      </p>
      <footer>
        <span className="publicado">Publicado en el BOE el {fecha(a.fecha)}</span>
        <a href={a.url_html} target="_blank" rel="noopener noreferrer">
          Ver anuncio oficial
        </a>
      </footer>
    </article>
  );
}

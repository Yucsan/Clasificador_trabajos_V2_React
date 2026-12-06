import { CATEGORIAS, type Categoria, type Filtros, FILTROS_INICIALES, PROVINCIAS } from "../filtros";

interface Props {
  filtros: Filtros;
  onChange: (f: Filtros) => void;
}

export function Formulario({ filtros, onChange }: Props) {
  const set = <K extends keyof Filtros>(clave: K, valor: Filtros[K]) => onChange({ ...filtros, [clave]: valor });

  const alternarCategoria = (c: Categoria) =>
    set(
      "categorias",
      filtros.categorias.includes(c) ? filtros.categorias.filter((x) => x !== c) : [...filtros.categorias, c],
    );

  return (
    <form className="filtros" role="search" aria-label="Filtrar plazas" onSubmit={(e) => e.preventDefault()}>
      <div className="fila">
        <label>
          Buscar plaza u organismo
          <input
            type="search"
            value={filtros.texto}
            placeholder="p. ej. limpieza, informático, Utrera"
            onChange={(e) => set("texto", e.target.value)}
          />
        </label>
      </div>

      <div className="fila dos">
        <label>
          Provincia
          <select value={filtros.provincia} onChange={(e) => set("provincia", e.target.value)}>
            <option value="">Todas</option>
            {PROVINCIAS.map((p) => (
              <option key={p}>{p}</option>
            ))}
          </select>
        </label>
        <label>
          Municipio
          <input
            type="text"
            value={filtros.municipio}
            placeholder="p. ej. Dos Hermanas"
            onChange={(e) => set("municipio", e.target.value)}
          />
        </label>
      </div>

      <fieldset>
        <legend>Tipo de plaza</legend>
        <div className="chips">
          {(Object.keys(CATEGORIAS) as Categoria[]).map((c) => (
            <label key={c} className={`chip ${filtros.categorias.includes(c) ? "activo" : ""}`}>
              <input type="checkbox" checked={filtros.categorias.includes(c)} onChange={() => alternarCategoria(c)} />
              {CATEGORIAS[c]}
            </label>
          ))}
        </div>
      </fieldset>

      <div className="fila dos">
        <label>
          Tipo de personal
          <select value={filtros.personal} onChange={(e) => set("personal", e.target.value)}>
            <option value="">Todos</option>
            <option value="funcionario">Funcionario/a</option>
            <option value="laboral">Laboral</option>
          </select>
        </label>
        <label>
          Ordenar por
          <select value={filtros.orden} onChange={(e) => set("orden", e.target.value as Filtros["orden"])}>
            <option value="plazo">Plazo que acaba antes</option>
            <option value="recientes">Publicadas más recientemente</option>
          </select>
        </label>
      </div>

      <div className="fila interruptores">
        <label className="check">
          <input type="checkbox" checked={filtros.soloLibre} onChange={(e) => set("soloLibre", e.target.checked)} />
          Solo turno libre <span className="ayuda">(abiertas a cualquier persona)</span>
        </label>
        <label className="check">
          <input
            type="checkbox"
            checked={filtros.soloAbiertas}
            onChange={(e) => set("soloAbiertas", e.target.checked)}
          />
          Solo con plazo abierto
        </label>
        <button type="button" className="limpiar" onClick={() => onChange(FILTROS_INICIALES)}>
          Quitar filtros
        </button>
      </div>
    </form>
  );
}

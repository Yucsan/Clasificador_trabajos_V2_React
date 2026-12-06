// Lógica pura (sin React) para poder probarla con tests: tipos, filtros, plazos y URL.

export type Categoria =
  | "peon_limpieza_subalterno"
  | "oficios_mantenimiento"
  | "administrativo"
  | "policia_bomberos"
  | "informatica"
  | "tecnico"
  | "social_educacion"
  | "otra";

export interface Plaza {
  nombre: string;
  numero: number;
  categoria: Categoria;
  sistema: "oposicion" | "concurso_oposicion" | "concurso" | "libre_designacion" | "no_consta";
  acceso: "libre" | "promocion_interna" | "movilidad" | "no_consta";
  personal: "funcionario" | "laboral" | "no_consta";
}

export interface Anuncio {
  id: string;
  fecha: string; // publicación en el BOE (AAAA-MM-DD)
  titulo: string;
  organismo: string | null;
  municipio: string | null;
  provincia: string | null;
  url_html: string;
  plazo_dias: number | null;
  plazo_tipo: "hábiles" | "naturales" | null;
  fin_plazo_estimado: string | null;
  clasificado: boolean;
  tipo_anuncio: "convocatoria" | "modificacion" | "otro" | null;
  plazas: Plaza[];
}

export interface Meta {
  actualizado: string;
  modelo: string;
  anuncios: number;
  plazas: number;
  sin_clasificar: number;
  desde: string | null;
}

export interface FilaPlaza extends Plaza {
  anuncio: Anuncio;
  clave: string;
}

export const CATEGORIAS: Record<Categoria, string> = {
  peon_limpieza_subalterno: "Peón, limpieza y conserjería",
  oficios_mantenimiento: "Oficios y mantenimiento",
  administrativo: "Administrativo",
  policia_bomberos: "Policía y bomberos",
  informatica: "Informática",
  tecnico: "Técnico (titulados)",
  social_educacion: "Social y educación",
  otra: "Otras",
};

export const ACCESOS: Record<Plaza["acceso"], string> = {
  libre: "Turno libre",
  promocion_interna: "Promoción interna",
  movilidad: "Movilidad",
  no_consta: "Turno no indicado",
};

export const SISTEMAS: Record<Plaza["sistema"], string> = {
  oposicion: "Oposición",
  concurso_oposicion: "Concurso-oposición",
  concurso: "Concurso",
  libre_designacion: "Libre designación",
  no_consta: "Sistema no indicado",
};

export const PERSONAL: Record<Plaza["personal"], string> = {
  funcionario: "Funcionario/a",
  laboral: "Laboral",
  no_consta: "No indicado",
};

export const PROVINCIAS = ["Almería", "Cádiz", "Córdoba", "Granada", "Huelva", "Jaén", "Málaga", "Sevilla"];

export interface Filtros {
  texto: string;
  provincia: string; // "" = todas
  municipio: string;
  categorias: Categoria[]; // vacío = todas
  soloLibre: boolean;
  soloAbiertas: boolean;
  personal: string; // "" = todos
  orden: "plazo" | "recientes";
}

export const FILTROS_INICIALES: Filtros = {
  texto: "",
  provincia: "",
  municipio: "",
  categorias: [],
  soloLibre: true,
  soloAbiertas: true,
  personal: "",
  orden: "plazo",
};

/** Días que quedan hasta el fin de plazo (0 = hoy es el último día; negativo = cerrado). */
export function diasRestantes(fin: string | null, hoy: Date): number | null {
  if (!fin) return null;
  const [a, m, d] = fin.split("-").map(Number);
  const finUTC = Date.UTC(a, m - 1, d);
  const hoyUTC = Date.UTC(hoy.getFullYear(), hoy.getMonth(), hoy.getDate());
  return Math.round((finUTC - hoyUTC) / 86_400_000);
}

const normalizar = (s: string) =>
  s
    .normalize("NFD")
    .replace(/\p{Diacritic}/gu, "")
    .toLowerCase()
    .trim();

/** Una fila por plaza, solo de convocatorias (las rectificaciones no abren plazas nuevas). */
export function aplanar(anuncios: Anuncio[]): FilaPlaza[] {
  return anuncios
    .filter((a) => a.clasificado && a.tipo_anuncio === "convocatoria")
    .flatMap((a) => a.plazas.map((p, i) => ({ ...p, anuncio: a, clave: `${a.id}-${i}` })));
}

export function filtrar(filas: FilaPlaza[], f: Filtros, hoy: Date): FilaPlaza[] {
  const texto = normalizar(f.texto);
  const municipio = normalizar(f.municipio);
  const resultado = filas.filter((p) => {
    const a = p.anuncio;
    if (f.provincia && a.provincia !== f.provincia) return false;
    if (municipio && !normalizar(a.municipio ?? a.organismo ?? "").includes(municipio)) return false;
    if (f.categorias.length && !f.categorias.includes(p.categoria)) return false;
    if (f.soloLibre && p.acceso !== "libre") return false;
    if (f.personal && p.personal !== f.personal) return false;
    if (f.soloAbiertas) {
      const dias = diasRestantes(a.fin_plazo_estimado, hoy);
      if (dias === null || dias < 0) return false;
    }
    if (texto && !normalizar(`${p.nombre} ${a.organismo ?? ""}`).includes(texto)) return false;
    return true;
  });
  return resultado.sort((x, y) => {
    if (f.orden === "plazo") {
      const fx = x.anuncio.fin_plazo_estimado ?? "9999";
      const fy = y.anuncio.fin_plazo_estimado ?? "9999";
      if (fx !== fy) return fx < fy ? -1 : 1;
    }
    return x.anuncio.fecha < y.anuncio.fecha ? 1 : x.anuncio.fecha > y.anuncio.fecha ? -1 : 0;
  });
}

/** Anuncios que la IA no pudo clasificar: se enseñan aparte para no perder ninguno. */
export function sinClasificar(anuncios: Anuncio[], f: Filtros, hoy: Date): Anuncio[] {
  return anuncios.filter((a) => {
    if (a.clasificado) return false;
    if (f.provincia && a.provincia !== f.provincia) return false;
    if (f.soloAbiertas) {
      const dias = diasRestantes(a.fin_plazo_estimado, hoy);
      if (dias === null || dias < 0) return false;
    }
    return true;
  });
}

// --- Filtros en la URL (para compartir una búsqueda) ---

export function filtrosAUrl(f: Filtros): string {
  const p = new URLSearchParams();
  if (f.texto) p.set("q", f.texto);
  if (f.provincia) p.set("provincia", f.provincia);
  if (f.municipio) p.set("municipio", f.municipio);
  if (f.categorias.length) p.set("cat", f.categorias.join(","));
  if (!f.soloLibre) p.set("libre", "0");
  if (!f.soloAbiertas) p.set("abiertas", "0");
  if (f.personal) p.set("personal", f.personal);
  if (f.orden !== "plazo") p.set("orden", f.orden);
  const s = p.toString();
  return s ? `?${s}` : "";
}

export function filtrosDeUrl(busqueda: string): Filtros {
  const p = new URLSearchParams(busqueda);
  const cats = (p.get("cat") ?? "").split(",").filter((c): c is Categoria => c in CATEGORIAS);
  return {
    texto: p.get("q") ?? "",
    provincia: PROVINCIAS.includes(p.get("provincia") ?? "") ? (p.get("provincia") as string) : "",
    municipio: p.get("municipio") ?? "",
    categorias: cats,
    soloLibre: p.get("libre") !== "0",
    soloAbiertas: p.get("abiertas") !== "0",
    personal: p.get("personal") === "funcionario" || p.get("personal") === "laboral" ? p.get("personal")! : "",
    orden: p.get("orden") === "recientes" ? "recientes" : "plazo",
  };
}

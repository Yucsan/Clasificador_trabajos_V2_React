import { render, screen, within } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { beforeEach, describe, expect, it } from "vitest";
import App from "./App";
import {
  type Anuncio,
  aplanar,
  diasRestantes,
  FILTROS_INICIALES,
  filtrar,
  filtrosAUrl,
  filtrosDeUrl,
  type Plaza,
} from "./filtros";

const HOY = new Date(2026, 11, 7); // 7 dic 2026

const plaza = (p: Partial<Plaza>): Plaza => ({
  nombre: "Administrativo/a",
  numero: 1,
  categoria: "administrativo",
  sistema: "oposicion",
  acceso: "libre",
  personal: "funcionario",
  ...p,
});

const anuncio = (a: Partial<Anuncio>): Anuncio => ({
  id: "BOE-A-2026-1",
  fecha: "2026-12-01",
  titulo: "Resolución…",
  organismo: "Ayuntamiento de Utrera",
  municipio: "Utrera",
  provincia: "Sevilla",
  url_html: "https://www.boe.es/diario_boe/txt.php?id=BOE-A-2026-1",
  plazo_dias: 20,
  plazo_tipo: "hábiles",
  fin_plazo_estimado: "2026-12-30",
  clasificado: true,
  tipo_anuncio: "convocatoria",
  plazas: [plaza({})],
  ...a,
});

const DATOS: Anuncio[] = [
  anuncio({
    id: "A",
    plazas: [
      plaza({ nombre: "Arquitecto/a", categoria: "tecnico" }),
      plaza({ nombre: "Peón de Limpieza", categoria: "peon_limpieza_subalterno", numero: 2, personal: "laboral" }),
    ],
  }),
  anuncio({
    id: "B",
    organismo: "Ayuntamiento de Motril",
    municipio: "Motril",
    provincia: "Granada",
    plazas: [plaza({ nombre: "Policía Local", categoria: "policia_bomberos", acceso: "promocion_interna" })],
  }),
  anuncio({ id: "C", fin_plazo_estimado: "2026-11-30", plazas: [plaza({ nombre: "Técnico/a Informático/a", categoria: "informatica" })] }),
  anuncio({ id: "D", tipo_anuncio: "modificacion", plazas: [plaza({ nombre: "Conserje" })] }),
  anuncio({ id: "E", clasificado: false, tipo_anuncio: null, plazas: [], organismo: "Ayuntamiento de Écija" }),
];

describe("lógica de filtros", () => {
  it("una fila por plaza y sin rectificaciones ni anuncios sin clasificar", () => {
    expect(aplanar(DATOS).map((f) => f.nombre)).toEqual([
      "Arquitecto/a",
      "Peón de Limpieza",
      "Policía Local",
      "Técnico/a Informático/a",
    ]);
  });

  it("por defecto solo turno libre y plazo abierto", () => {
    const r = filtrar(aplanar(DATOS), FILTROS_INICIALES, HOY);
    expect(r.map((f) => f.nombre)).toEqual(["Arquitecto/a", "Peón de Limpieza"]);
  });

  it("filtra por categoría, provincia, municipio sin tildes y texto", () => {
    const filas = aplanar(DATOS);
    const base = { ...FILTROS_INICIALES, soloLibre: false, soloAbiertas: false };
    expect(filtrar(filas, { ...base, categorias: ["peon_limpieza_subalterno"] }, HOY)).toHaveLength(1);
    expect(filtrar(filas, { ...base, provincia: "Granada" }, HOY)[0].nombre).toBe("Policía Local");
    expect(filtrar(filas, { ...base, municipio: "utréra" }, HOY)).toHaveLength(3);
    expect(filtrar(filas, { ...base, texto: "informatico" }, HOY)[0].nombre).toBe("Técnico/a Informático/a");
  });

  it("días restantes", () => {
    expect(diasRestantes("2026-12-07", HOY)).toBe(0);
    expect(diasRestantes("2026-12-30", HOY)).toBe(23);
    expect(diasRestantes("2026-11-30", HOY)).toBe(-7);
    expect(diasRestantes(null, HOY)).toBeNull();
  });

  it("los filtros van y vuelven de la URL", () => {
    const f = { ...FILTROS_INICIALES, provincia: "Sevilla", categorias: ["informatica" as const], soloLibre: false };
    expect(filtrosDeUrl(filtrosAUrl(f))).toEqual(f);
    expect(filtrosAUrl(FILTROS_INICIALES)).toBe("");
  });
});

describe("interfaz", () => {
  beforeEach(() => window.history.replaceState(null, "", "/"));

  it("muestra las plazas abiertas y el aviso", () => {
    render(<App datosIniciales={{ anuncios: DATOS, meta: null }} hoy={HOY} />);
    expect(screen.getByRole("heading", { name: "2 plazas en 1 anuncio" })).toBeInTheDocument();
    expect(screen.getByText(/puede contener errores/)).toBeInTheDocument();
    const peon = screen.getByRole("heading", { name: /Peón de Limpieza/ }).closest("article")!;
    expect(within(peon).getByText(/2 plazas/)).toBeInTheDocument();
    expect(within(peon).getByText(/quedan 23 días/)).toBeInTheDocument();
    expect(within(peon).getByRole("link", { name: "Ver anuncio oficial" })).toHaveAttribute(
      "href",
      "https://www.boe.es/diario_boe/txt.php?id=BOE-A-2026-1",
    );
  });

  it("filtrar por tipo de plaza actualiza resultados y URL", async () => {
    render(<App datosIniciales={{ anuncios: DATOS, meta: null }} hoy={HOY} />);
    await userEvent.click(screen.getByLabelText("Peón, limpieza y conserjería"));
    expect(screen.getByRole("heading", { name: "1 plaza en 1 anuncio" })).toBeInTheDocument();
    expect(window.location.search).toBe("?cat=peon_limpieza_subalterno");
  });

  it("enseña aparte los anuncios sin clasificar", () => {
    render(<App datosIniciales={{ anuncios: DATOS, meta: null }} hoy={HOY} />);
    expect(screen.getByText(/1 anuncio que la IA no pudo clasificar/)).toBeInTheDocument();
  });
});

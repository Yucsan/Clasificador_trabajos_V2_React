// Copia los datos que genera el proceso diario (data/web) a la carpeta pública de la web.
import { copyFileSync, existsSync, mkdirSync } from "node:fs";

const origen = new URL("../../data/web/", import.meta.url);
const destino = new URL("../public/datos/", import.meta.url);
mkdirSync(destino, { recursive: true });
for (const archivo of ["convocatorias.json", "meta.json"]) {
  if (existsSync(new URL(archivo, origen))) copyFileSync(new URL(archivo, origen), new URL(archivo, destino));
  else console.warn(`Aviso: no existe data/web/${archivo}`);
}

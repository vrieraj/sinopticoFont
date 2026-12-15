// sinopticoFont · utilidades comunes: cabecera, pie, tema, catálogo y formato.
const PAGINAS = [
  ["index.html", "Pronóstico"],
  ["patrones.html", "Patrones"],
  ["modelo.html", "Modelo"],
  ["api.html", "API"],
  ["colabora.html", "Colabora"],
];

function tema() {
  let t = null;
  try { t = localStorage.getItem("tema"); } catch (e) { /* sin almacenamiento */ }
  if (t) document.documentElement.dataset.theme = t;
}
tema();

function cabecera() {
  const actual = location.pathname.split("/").pop() || "index.html";
  const enlaces = PAGINAS.map(([href, txt]) =>
    `<a href="${href}"${href === actual ? ' aria-current="page"' : ""}>${txt}</a>`).join("");
  document.body.insertAdjacentHTML("afterbegin", `
    <header class="cabecera"><div class="dentro">
      <a class="marca" href="index.html">sinopticoFont <span>· patrones de Font</span></a>
      <nav aria-label="Secciones">${enlaces}</nav>
      <button class="tema" type="button" aria-label="Cambiar tema claro u oscuro">◐ Tema</button>
    </div></header>`);
  document.body.insertAdjacentHTML("beforeend", `
    <footer><div class="dentro">
      Clasificación de Font Tullot (1983, 2000) recuperada por AEMET (Nota Técnica 27, 2019). Pronóstico: ECMWF
      open data (© ECMWF, CC BY 4.0). Mapas: ERA5 (Copernicus C3S). Etiquetas: informes operativos de AEMET.
      <strong>AEMET no participa en este proyecto ni lo respalda.</strong> Datos propios CC BY 4.0 · código EUPL-1.2.
    </div></footer>`);
  document.querySelector(".tema").addEventListener("click", () => {
    const oscuro = document.documentElement.dataset.theme
      ? document.documentElement.dataset.theme === "dark"
      : matchMedia("(prefers-color-scheme: dark)").matches;
    const nuevo = oscuro ? "light" : "dark";
    document.documentElement.dataset.theme = nuevo;
    try { localStorage.setItem("tema", nuevo); } catch (e) { /* nada */ }
    document.dispatchEvent(new Event("cambio-tema"));
  });
}

async function json(ruta) {
  const r = await fetch(ruta, { cache: "no-cache" });
  if (!r.ok) throw new Error(`${ruta}: ${r.status}`);
  return r.json();
}

let _catalogo = null;
async function catalogo() {
  if (!_catalogo) {
    const c = await json("api/patrones.json");
    c.por = Object.fromEntries(c.patrones.map(p => [p.numero, p]));
    _catalogo = c;
  }
  return _catalogo;
}

function insignia(cat, n, peque = false) {
  const p = cat.por[n];
  const fam = cat.familias[p.familia].nombre;
  return `<span class="insignia${peque ? " peque" : ""} fam-${p.familia}" title="${n} · ${p.nombre} (familia ${p.familia}: ${fam})">${n}</span>`;
}

// Identificador anónimo del jugador, compartido por el juego y los votos del pronóstico (así cada voto lleva la
// fiabilidad que el jugador demuestra en los días de control del juego). Se guarda en el dispositivo.
const CLAVE_JUGADOR = "juego-sinopticofont";
const ES_LOCAL = ["localhost", "127.0.0.1", ""].includes(location.hostname);   // vista previa: no se envía nada
function nuevoId() {
  return crypto.randomUUID ? crypto.randomUUID() : Array.from(crypto.getRandomValues(new Uint8Array(16)),
    b => b.toString(16).padStart(2, "0")).join("");
}
function jugadorAnonimo() {
  let e = null;
  try { e = JSON.parse(localStorage.getItem(CLAVE_JUGADOR)); } catch (x) { /* nada */ }
  if (!e || !e.jugador) {
    e = { jugador: nuevoId() };
    try { localStorage.setItem(CLAVE_JUGADOR, JSON.stringify(e)); } catch (x) { /* nada */ }
  }
  return { jugador: e.jugador, alias: e.alias || null };
}

const pct = x => `${Math.round(100 * x)} %`;
const DIAS = ["dom", "lun", "mar", "mié", "jue", "vie", "sáb"];
function fechaCorta(iso) {
  const d = new Date(iso + "T12:00:00Z");
  return `${DIAS[d.getUTCDay()]} ${d.getUTCDate()}/${d.getUTCMonth() + 1}`;
}
function fechaLarga(iso) {
  return new Date(iso + "T12:00:00Z").toLocaleDateString("es-ES",
    { weekday: "long", day: "numeric", month: "long", year: "numeric", timeZone: "UTC" });
}
function leyendaFamilias(cat) {
  return `<div class="leyenda">${Object.entries(cat.familias).map(([k, f]) =>
    `<span class="fam-${k}"><i></i>${k} · ${f.nombre}</span>`).join("")}</div>`;
}

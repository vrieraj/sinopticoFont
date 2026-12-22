// sinopticoFont · juego «¿a qué patrón se parece más?».
// Dificultad tipo Elo (Pelánek 2016): habilidad del jugador θ y dificultad de cada pregunta d (por su nivel);
// P(acierto) = 1 / (1 + e^-(θ - d)). θ solo se actualiza con las preguntas de control (respuesta conocida).
// Se elige la pregunta cuya dificultad da ~70 % de acierto esperado. 1 de cada 4 es de control (las 3 primeras, sí).
cabecera();

const DIFICULTAD = { 1: -1.5, 2: -0.5, 3: 0.5, 4: 1.5 };
const K = 0.35, OBJETIVO = Math.log(0.7 / 0.3), EXPLORAR = 0.15, CADA_CONTROL = 4, CONTROLES_INICIALES = 3;
const VENTANA = 14;   // días nuevos en juego a la vez: los primeros sin responder, para juntar respuestas por día
const CLAVE = CLAVE_JUGADOR;
// En la vista previa local no se envían respuestas (no deben contar); la clasificación sí se lee.
const LOCAL = ES_LOCAL;
const ENVIAR = window.JUEGO?.endpoint && !LOCAL;
const DIRECCION = "https://vrieraj.github.io/sinopticoFont/juego.html";   // la pública, también en vista previa
const INVITACION = "¿A qué patrón se parece más? Un juego para etiquetar días con los patrones sinópticos de Font. " +
  "Sin registro, desde el móvil:";

let raros = [], cola = [], rechazados = [], propuesto = null;   // tras «otro»: patrones que quedan por proponer
let cat, items, estado, actual = null, t0 = 0, respondida = false;

function nuevoEstado() {
  return { jugador: nuevoId(), alias: "", theta: -0.5, puntos: 0, racha: 0, respondidas: [], control_n: 0, control_ok: 0,
           pendientes: [] };
}
function cargarEstado() {
  try { const e = JSON.parse(localStorage.getItem(CLAVE)); if (e && e.jugador) return { ...nuevoEstado(), ...e }; }
  catch (e) { /* nada */ }   // (el pronóstico puede haber creado solo {jugador}: se completa)
  return nuevoEstado();
}
function guardarEstado() { try { localStorage.setItem(CLAVE, JSON.stringify(estado)); } catch (e) { /* nada */ } }

const pAcierto = (theta, d) => 1 / (1 + Math.exp(-(theta - d)));

function elegir() {
  const hechas = new Set(estado.respondidas);
  const n = estado.respondidas.length;
  const tocaControl = n < CONTROLES_INICIALES || n % CADA_CONTROL === CADA_CONTROL - 1;
  const quedan = tipo => items.filter(i => i.tipo === tipo && !hechas.has(i.id));
  let candidatos = quedan(tocaControl ? "control" : "nueva");
  if (!candidatos.length) candidatos = quedan(tocaControl ? "nueva" : "control");
  if (!candidatos.length) return null;
  if (candidatos[0].tipo === "nueva")
    candidatos = candidatos.sort((x, y) => x.fecha.localeCompare(y.fecha)).slice(0, VENTANA);
  const meta = estado.theta - OBJETIVO;                    // dificultad con ~70 % de acierto esperado
  candidatos.sort((x, y) => Math.abs(DIFICULTAD[x.nivel] - meta) - Math.abs(DIFICULTAD[y.nivel] - meta));
  const cerca = candidatos.slice(0, candidatos[0].tipo === "nueva" ? 5 : 12);
  const it = { ...cerca[Math.floor(Math.random() * cerca.length)] };
  if (it.tipo === "nueva" && it.alternativas?.length && Math.random() < EXPLORAR) {   // a veces, otro patrón
    it.b = it.alternativas[Math.floor(Math.random() * Math.min(3, it.alternativas.length))];
    it.explorada = true;
  }
  it.lados = Math.random() < 0.5 ? [it.a, it.b] : [it.b, it.a];                    // izquierda / derecha al azar
  return it;
}

function fechaTexto(iso) {
  return new Date(iso + "T12:00:00Z").toLocaleDateString("es-ES", { day: "numeric", month: "long", year: "numeric", timeZone: "UTC" });
}

function pintarMarcador() {
  document.getElementById("puntos").textContent = estado.puntos;
  document.getElementById("racha").textContent = estado.racha;
  document.getElementById("respondidas").textContent = estado.respondidas.length;
  document.getElementById("fiabilidad").textContent = estado.control_n
    ? `${Math.round(100 * (estado.control_ok + 1) / (estado.control_n + 2))} %` : "—";
  document.getElementById("nivel").textContent = 1 + [0.5, 1.5, 2.5].filter(u => estado.theta > u).length;
}

function pintarOpcion(b, n, tecla) {
  const p = cat.por[n];
  b.disabled = false;
  b.className = "opcion";
  b.querySelector("img").src = `juego/mapas/ref/${String(n).padStart(2, "0")}.png`;
  b.querySelector("img").alt = `Patrón ${n}, ${p.nombre}: día de ejemplo de Font`;
  b.querySelector(".nombre").innerHTML = `${insignia(cat, n, true)}<span>${p.nombre}</span><kbd>${tecla}</kbd>`;
}

// «Otro»: los demás patrones, de uno en uno, en el orden del modelo (probabilidad corregida por frecuencia) y con el raro
// mejor colocado por delante. Si se descartan todos, la respuesta cuenta como «no lo sé».
function otro() {
  if (!actual || respondida) return;
  if (propuesto === null) {
    cola = (actual.orden || []).filter(n => !actual.lados.includes(n));
    const r = cola.find(n => raros.includes(n));
    if (r) cola = [r, ...cola.filter(n => n !== r)];
    actual.propuestas = cola.length;
  } else rechazados.push(propuesto);
  if (!cola.length) { propuesto = null; responder("nose", true); return; }
  propuesto = cola.shift();
  document.getElementById("enunciado").innerHTML =
    `¿Y a este se parece el mapa del <strong>${fechaTexto(actual.fecha)}</strong>? `;
  document.getElementById("respuesta").textContent =
    `¿Se parece a este? Púlsalo; si no, «otro». Propuesta ${actual.propuestas - cola.length} de ${actual.propuestas}.`;
  const [b0, b1] = document.querySelectorAll(".opcion");
  document.querySelector(".opciones").classList.add("una");
  b1.hidden = true;
  pintarOpcion(b0, propuesto, "←");
}

function mostrar() {
  actual = elegir();
  respondida = false;
  cola = []; rechazados = []; propuesto = null;
  document.querySelector(".opciones").classList.remove("una");
  const res = document.getElementById("respuesta");
  res.textContent = "";
  document.getElementById("siguiente").disabled = true;
  if (!actual) {
    document.getElementById("enunciado").textContent = "¡Has respondido todas las preguntas! Gracias: vuelve cuando haya días nuevos.";
    document.querySelector(".incognita").hidden = true;
    document.querySelector(".opciones").hidden = true;
    return;
  }
  document.getElementById("enunciado").innerHTML =
    `¿A cuál se parece más el mapa del <strong>${fechaTexto(actual.fecha)}</strong>?`;
  const img = document.getElementById("img-dia");
  img.src = `juego/mapas/dias/${actual.fecha}.png`;
  img.alt = `Mapa del ${fechaTexto(actual.fecha)}: altura de 500 hPa en color e isobaras`;
  document.querySelectorAll(".opcion").forEach((b, k) => { b.hidden = false; pintarOpcion(b, actual.lados[k], k ? "→" : "←"); });
  document.getElementById("otro").disabled = false;
  document.getElementById("nose").disabled = false;
  t0 = performance.now();
  pintarMarcador();
}

async function enviar() {
  const url = window.JUEGO?.endpoint;
  if (!ENVIAR || !estado.pendientes.length) return;
  const lote = estado.pendientes.slice(0, 50);
  try {
    const r = await fetch(url.replace(/\/$/, "") + "/respuestas", {
      method: "POST", headers: { "Content-Type": "application/json" },
      body: JSON.stringify({ jugador: estado.jugador, alias: estado.alias || null, respuestas: lote }),
    });
    if (r.ok) { estado.pendientes = estado.pendientes.slice(lote.length); guardarEstado(); clasificacion(); }
  } catch (e) { /* se reintenta en la siguiente respuesta */ }
}

function responder(eleccion, agotado = false) {   // eleccion: 0 | 1 (lado) | "nose"; agotado: descartó los 23
  if (!actual || respondida || (propuesto !== null && eleccion === 1)) return;
  respondida = true;
  const ms = Math.round(performance.now() - t0);
  const patron = typeof eleccion === "number" ? (propuesto ?? actual.lados[eleccion]) : null;
  const res = document.getElementById("respuesta");
  let correcto = null;
  const botones = [...document.querySelectorAll(".opcion")];
  botones.forEach(b => { b.disabled = true; });
  if (typeof eleccion === "number") botones[eleccion].classList.add("elegida");
  document.getElementById("otro").disabled = true;
  document.getElementById("nose").disabled = true;

  if (actual.tipo === "control") {
    const sol = actual.respuesta;
    const ladoSol = (propuesto !== null ? [propuesto] : agotado ? [] : actual.lados).indexOf(sol);
    if (ladoSol >= 0) botones[ladoSol].classList.add("bien");
    if (eleccion !== "nose") {
      correcto = patron === sol;
      estado.control_n += 1;
      if (correcto) estado.control_ok += 1;
      estado.theta += K * ((correcto ? 1 : 0) - pAcierto(estado.theta, DIFICULTAD[actual.nivel]));
      if (!correcto && typeof eleccion === "number") botones[eleccion].classList.add("mal");
      estado.racha = correcto ? estado.racha + 1 : 0;
      estado.puntos += correcto ? 10 : 0;          // misma regla que la clasificación (servicio)
    }
    const enlace = actual.enlace ? ` <a href="${actual.enlace}" rel="noopener" target="_blank">Informe de AEMET</a>.` : "";
    res.innerHTML = eleccion === "nose"
      ? `Era el <strong>${sol}</strong> (${cat.por[sol].nombre}).${enlace}`
      : correcto ? `<strong>¡Bien!</strong> AEMET lo etiquetó como ${sol} (${cat.por[sol].nombre}).${enlace}`
        : `AEMET lo etiquetó como <strong>${sol}</strong> (${cat.por[sol].nombre}).${enlace}`;
  } else {
    estado.puntos += eleccion === "nose" ? 0 : 3;
    res.textContent = eleccion === "nose"
      ? "Sin problema: mejor eso que adivinar."
      : "Anotado. Este día aún no tiene etiqueta de AEMET: cuando la publique, lo comprobaremos.";
  }
  if (agotado) res.insertAdjacentHTML("afterbegin",
    "<strong>Has descartado los 23 patrones: cuenta como «no lo sé» (0 puntos).</strong> ");
  estado.respondidas.push(actual.id);
  estado.pendientes.push({
    item: actual.id, fecha: actual.fecha, a: actual.a, b: actual.b, izquierda: actual.lados[0],
    eleccion: typeof eleccion === "number" ? (propuesto !== null ? "otro" : patron === actual.a ? "a" : "b") : eleccion,
    patron: propuesto !== null ? patron : null, rechazados: [...rechazados],
    ms, control: actual.tipo === "control", correcto, explorada: !!actual.explorada,
  });
  if (!ENVIAR) estado.pendientes = estado.pendientes.slice(-500);   // modo práctica: solo local
  guardarEstado();
  pintarMarcador();
  enviar();
  const sig = document.getElementById("siguiente");
  sig.disabled = false;
  sig.focus();
}

function empezar() {
  estado.alias = document.getElementById("alias").value.trim().slice(0, 40);
  guardarEstado();
  document.getElementById("intro").hidden = true;
  document.getElementById("partida").hidden = false;
  mostrar();
}

// ── compartir ──
function compartir() {
  const texto = `${INVITACION} ${DIRECCION}`;
  document.getElementById("whatsapp").href = "https://wa.me/?text=" + encodeURIComponent(texto);
  const hecho = document.getElementById("hecho");
  if (navigator.share) {
    const b = document.getElementById("compartir");
    b.hidden = false;
    b.addEventListener("click", () => navigator.share({ title: "Juego de patrones de Font", text: INVITACION, url: DIRECCION })
      .catch(() => { /* cancelado */ }));
  }
  document.getElementById("copiar").addEventListener("click", async () => {
    try { await navigator.clipboard.writeText(DIRECCION); hecho.textContent = "Enlace copiado."; }
    catch (e) { hecho.textContent = DIRECCION; }
  });
}

// ── clasificación (del servicio: los puntos se calculan allí con las respuestas guardadas) ──
const escapar = t => String(t).replace(/[&<>"']/g, c => ({ "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;", "'": "&#39;" })[c]);
async function clasificacion() {
  const caja = document.getElementById("clasif");
  const url = window.JUEGO?.endpoint;
  if (!url) {
    caja.innerHTML = `<p class="pequeno">La clasificación se activará cuando el servicio de respuestas esté en marcha. De
      momento el juego funciona en modo práctica.</p>`;
    return;
  }
  let d;
  try {
    const r = await fetch(`${url.replace(/\/$/, "")}/clasificacion?jugador=${encodeURIComponent(estado.jugador)}`);
    if (!r.ok) throw new Error(r.status);
    d = await r.json();
  } catch (e) {
    caja.innerHTML = `<p class="pequeno">No se pudo cargar la clasificación ahora mismo.</p>`;
    return;
  }
  if (d.tu && ENVIAR && !estado.pendientes.length) {   // manda el servicio: revalora cuando AEMET publica
    estado.puntos = d.tu.puntos;
    if (Number.isInteger(d.tu.controles)) { estado.control_n = d.tu.controles; estado.control_ok = d.tu.aciertos; }
    guardarEstado();
    pintarMarcador();
  }
  const nombre = j => j.alias ? escapar(j.alias) : `<span class="apagado">anónimo</span>`;
  const fila = j => `<tr${j.tu ? ' class="tu"' : ""}><td>${j.puesto}</td><td>${nombre(j)}${j.tu ? " (tú)" : ""}</td>
    <td>${j.puntos}</td><td>${j.respuestas}</td><td>${j.fiabilidad == null ? "—" : pct(j.fiabilidad)}</td></tr>`;
  const t = d.totales || {};
  const cuerpo = d.primeros.map(fila).join("") +
    (d.tu && !d.primeros.some(j => j.tu) ? `<tr class="salto"><td colspan="5">…</td></tr>${fila({ ...d.tu, tu: true })}` : "");
  caja.innerHTML = d.primeros.length
    ? `<table class="clasif"><thead><tr><th>#</th><th>Jugador</th><th>Puntos</th><th>Respuestas</th><th>Fiabilidad</th></tr></thead>
       <tbody>${cuerpo}</tbody></table>
       <p class="pequeno">${t.jugadores} ${t.jugadores === 1 ? "jugador" : "jugadores"} · ${t.respuestas} respuestas ·
       ${t.dias} días de 2026 con alguna respuesta.</p>`
    : `<p class="pequeno">Aún no hay nadie. ¡Sé el primero!</p>`;
}

// ── dónde falla el modelo (api/modelo.json, de patrones/evaluacion_web.py) ──
async function modelo() {
  let m;
  try { m = await json("api/modelo.json"); } catch (e) { return; }
  const pp = m.por_patron.filter(p => p.dias >= 15 && cat.por[p.patron]);
  const orden = [...pp].sort((x, y) => x.top1 - y.top1);
  const li = (p, conf) => {
    const c = conf && p.confundido_con?.[0];
    return `<li>${insignia(cat, p.patron)}<span class="nombre">${cat.por[p.patron].nombre}
      ${c ? `<small>lo confunde con el ${c.patron} (${cat.por[c.patron].nombre})</small>` : ""}</span>
      <span class="cifra" title="Acierto del modelo (primera opción)">${pct(p.top1)}</span></li>`;
  };
  document.getElementById("peores").innerHTML = orden.slice(0, 5).map(p => li(p, true)).join("");
  document.getElementById("mejores").innerHTML = orden.slice(-5).reverse().map(p => li(p, false)).join("");
}

(async () => {
  estado = cargarEstado();
  compartir();
  clasificacion();
  document.getElementById("alias").value = estado.alias || "";
  const modo = ENVIAR ? "Tus respuestas se envían de forma anónima para etiquetar días."
    : LOCAL ? "Vista previa local: tus respuestas aquí no se envían ni cuentan."
    : "Modo práctica: de momento las respuestas no se envían.";
  document.getElementById("aviso-modo").textContent = modo;
  document.getElementById("modo").textContent = ENVIAR ? "" : LOCAL ? "vista previa: no cuenta" : "modo práctica";
  try {
    [cat, items] = await Promise.all([catalogo(), json("api/juego/items.json").then(x => { raros = x.raros || []; return x.items; })]);
  } catch (e) {
    document.getElementById("intro").insertAdjacentHTML("beforeend", `<div class="error">No se pudieron cargar las preguntas (${e.message}).</div>`);
    return;
  }
  modelo();
  if (estado.respondidas.length) document.getElementById("empezar").textContent = "Seguir jugando";
  document.getElementById("empezar").addEventListener("click", empezar);
  if (new URLSearchParams(location.search).has("jugar")) empezar();   // enlace directo a la partida
  document.querySelectorAll(".opcion").forEach(b => b.addEventListener("click", () => responder(+b.dataset.lado)));
  document.getElementById("otro").addEventListener("click", otro);
  document.getElementById("nose").addEventListener("click", () => responder("nose"));
  document.getElementById("siguiente").addEventListener("click", mostrar);
  document.addEventListener("keydown", e => {
    if (document.getElementById("partida").hidden || e.target.tagName === "INPUT") return;
    if (!respondida && (e.key === "ArrowLeft" || e.key === "1")) responder(0);
    else if (!respondida && (e.key === "ArrowRight" || e.key === "2")) responder(1);
    else if (!respondida && e.key.toLowerCase() === "o") otro();
    else if (!respondida && e.key.toLowerCase() === "n") responder("nose");
    else if (respondida && e.key === "Enter") { e.preventDefault(); mostrar(); }
  });
})();

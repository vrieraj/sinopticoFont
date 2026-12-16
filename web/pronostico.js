// sinopticoFont · página del pronóstico (lee api/ultimo.json y api/patrones.json).
cabecera();

const UMBRALES = [0.02, 0.10, 0.20, 0.30, 0.45, 0.60];   // clases de color del mapa de calor (c1…c6)
const clase = p => { let k = 0; UMBRALES.forEach((u, i) => { if (p >= u) k = i + 1; }); return k; };

function hoyISO() { return new Date().toISOString().slice(0, 10); }

function tarjetaDia(cat, d, elegido) {
  const p = cat.por[d.mostrado];
  const cuerpo = d.estado === "indefinido"
    ? `<div class="prob">Indefinido</div>
       <div class="alternativas">${d.probables.map(x => `<span class="alt">${insignia(cat, x.patron, true)} ${pct(x.prob)}</span>`).join("")}</div>`
    : `<div class="fila" style="gap:.45rem">${insignia(cat, d.mostrado)}<span class="prob">${pct(d.prob_mostrado)}</span></div>
       <div class="nom">${p.nombre}</div>`;
  const duda = d.duda && d.estado !== "indefinido" ? ' <span class="etiqueta aviso" title="Los dos primeros están muy igualados o el más probable aún no es el mostrado">dudoso</span>' : "";
  return `<button type="button" class="dia ${d.tramo === "tendencia" ? "tendencia" : ""}" data-plazo="${d.plazo}"
            aria-pressed="${elegido ? "true" : "false"}"
            aria-label="${fechaLarga(d.fecha)}: ${d.estado === "indefinido" ? "indefinido" : "patrón " + d.mostrado + ", " + pct(d.prob_mostrado)}">
      <div class="cuando"><span>${fechaCorta(d.fecha)}</span><span>D+${d.plazo}</span></div>
      ${cuerpo}${duda}
      <div class="linea"><i style="width:${Math.round(100 * d.prob_mostrado)}%"></i></div>
    </button>`;
}

let MAPAS_OK = false;   // ¿hay mapas del pronóstico de esta misma pasada?

// ── votos («¿no opinas lo mismo que el modelo?»): anónimos, con el mismo identificador que el juego ──
let VOTANDO = null;     // fecha del día que se está votando (null = vista normal)
const CLAVE_VOTOS = "votos-sinopticofont";
function misVotos() { try { return JSON.parse(localStorage.getItem(CLAVE_VOTOS)) || {}; } catch (e) { return {}; } }
function guardarVoto(fecha, eleccion) {
  const v = misVotos(); v[fecha] = eleccion;
  try { localStorage.setItem(CLAVE_VOTOS, JSON.stringify(v)); } catch (e) { /* nada */ }
}
const textoVoto = (cat, e) => e === "otro" ? "ninguno encaja" : `el ${e} (${cat.por[e].nombre})`;
function textoReparto(cat, r) {
  if (!r || !r.total) return "";
  return `Votos para este día (${r.total}): ` + r.reparto.map(x =>
    `${x.eleccion === "otro" ? "ninguno" : x.eleccion} (${x.n})`).join(" · ");
}
async function enviarVoto(cat, pr, d, eleccion) {
  const estado = document.getElementById("voto-estado");
  guardarVoto(d.fecha, eleccion);
  const url = window.JUEGO?.endpoint;
  if (!url || ES_LOCAL) {
    estado.textContent = `Anotado: ${textoVoto(cat, eleccion)}. (Vista previa: el voto no se envía.)`;
    return;
  }
  estado.textContent = "Enviando…";
  try {
    const { jugador, alias } = jugadorAnonimo();
    const r = await fetch(url.replace(/\/$/, "") + "/votos", {
      method: "POST", headers: { "Content-Type": "application/json" },
      body: JSON.stringify({ jugador, alias, pasada: pr.pasada.slice(0, 10), fecha: d.fecha, plazo: d.plazo,
                             mostrado: d.mostrado, eleccion: String(eleccion) }),
    });
    if (!r.ok) throw new Error(r.status);
    estado.innerHTML = `<strong>Gracias.</strong> Has votado ${textoVoto(cat, eleccion)}. ${textoReparto(cat, await r.json())}`;
  } catch (e) {
    estado.textContent = "No se pudo enviar el voto ahora mismo; prueba más tarde.";
  }
}

function detalle(cat, pr, d, elegido = d.mostrado) {
  const p = cat.por[d.mostrado];
  const top = [...d.top3];
  if (!top.some(x => x.patron === d.mostrado)) top.unshift({ patron: d.mostrado, prob: d.prob_mostrado });
  const titulo = d.fecha === hoyISO() ? "Hoy" : d.plazo === 0 ? "Día de la pasada" : `Dentro de ${d.plazo} días`;
  const aviso = d.estado === "indefinido"
    ? ` <span class="etiqueta aviso" title="Ningún patrón destaca: el primero no llega al 25 % o hay otros a menos de 10 puntos">indefinido</span>`
    : d.duda ? ` <span class="etiqueta aviso" title="El segundo patrón está cerca">dudoso</span>` : "";
  const votando = VOTANDO === d.fecha;
  const mio = misVotos()[d.fecha];
  const opciones = top.slice(0, 3).map(x => x.patron);
  if (votando && !opciones.includes(elegido)) opciones.push(elegido);     // elegido en «Otro patrón…»
  const ej = cat.por[elegido];
  const mapa = MAPAS_OK
    ? `<div class="mapa"><img src="mapas/pronostico/d${String(d.plazo).padStart(2, "0")}.png" width="760" height="620"
         alt="Mapa del pronóstico del ECMWF para el ${fechaLarga(d.fecha)}: altura de 500 hPa en color e isobaras."></div>`
    : `<div class="sin-mapa">El mapa de esta pasada aún no está disponible.</div>`;
  document.getElementById("detalle").innerHTML = `
    <div>
      <p class="cuando-det"><strong>${titulo}</strong> · ${fechaLarga(d.fecha)} · ${d.tramo === "tendencia" ? "tendencia" : "pronóstico"} a D+${d.plazo}</p>
      ${mapa}
    </div>
    <div class="der">
      ${votando ? `
      <p class="cuando-det">Tu voto · patrón asignado por el modelo: ${d.mostrado}</p>
      <h2 class="voto-tit">Marca el patrón que te parece más acertado</h2>
      <p class="pequeno voto-sub">Compara el mapa del pronóstico con el ejemplo de Font de cada patrón. Es anónimo y
        ayuda a etiquetar días y a medir al modelo.</p>
      <div class="top3" role="radiogroup" aria-label="Patrones para votar: elige uno para ver su mapa de ejemplo">
        ${opciones.map(n => `
          <button type="button" class="op" role="radio" aria-checked="${n === elegido}" data-p="${n}">
            ${insignia(cat, n, true)}<span class="nombre">${cat.por[n].nombre}</span>
            ${n === d.mostrado ? '<span class="valor pequeno">modelo</span>' : "<span></span>"}
          </button>`).join("")}
      </div>
      <div class="voto-acciones">
        <select id="otro-patron" aria-label="Elegir otro patrón">
          <option value="">Otro patrón…</option>
          ${cat.patrones.filter(x => !opciones.includes(x.numero)).map(x =>
            `<option value="${x.numero}">${x.numero} · ${x.nombre}</option>`).join("")}
        </select>
        <button type="button" class="boton-voto principal" id="enviar-voto">Votar el ${elegido}</button>
        <button type="button" class="boton-voto" id="ninguno">Ninguno encaja</button>
        <button type="button" class="boton-voto" id="cancelar-voto">Volver</button>
      </div>
      <p class="pequeno voto-estado" id="voto-estado" aria-live="polite">${mio ? `Ya votaste ${textoVoto(cat, mio)}; puedes cambiarlo.` : ""}</p>`
      : `
      <p class="cuando-det">Patrón asignado${aviso}</p>
      <div class="titular">${insignia(cat, d.mostrado)}<div><h2>${p.nombre}</h2>
        <span class="pequeno">${p.codigo} · familia ${p.familia}: ${cat.familias[p.familia].nombre}</span></div></div>
      <div class="top3" role="radiogroup" aria-label="Los tres patrones más probables: elige uno para ver su mapa de ejemplo">
        ${top.slice(0, 3).map(x => `
          <button type="button" class="op" role="radio" aria-checked="${x.patron === elegido}" data-p="${x.patron}">
            ${insignia(cat, x.patron, true)}<span class="nombre">${cat.por[x.patron].nombre}</span>
            <span class="valor">${pct(x.prob)}</span>
            <span class="pista"><i style="width:${Math.round(100 * x.prob)}%"></i></span>
          </button>`).join("")}
      </div>
      <p class="discrepo"><button type="button" class="enlace" id="discrepo">¿No opinas lo mismo que el modelo?</button>
        ${mio ? `<span class="pequeno">Tu voto: ${textoVoto(cat, mio)}</span>` : ""}</p>`}
      <div class="comparar">
        <h3>El patrón ${elegido} según Font (ejemplo del ${ej.fecha_ejemplo.split("-").reverse().join("/")})</h3>
        <div class="mapa"><img src="juego/mapas/ref/${String(elegido).padStart(2, "0")}.png" width="720" height="552"
          onerror="this.onerror=null; this.src='${ej.mapa}'"
          alt="Día de ejemplo de Font del patrón ${elegido} (${ej.nombre}), redibujado con ERA5."></div>
      </div>
    </div>
    <div class="pie-det">
      <b>${pct(d.prob_mostrado)}</b> de probabilidad · lo ven <b>${pct(d.acuerdo_miembros)}</b> de los miembros ·
      a este plazo acertamos el <b>${pct(d.acierto_backtest.top1)}</b> de las veces (<b>${pct(d.acierto_backtest.top3)}</b> entre los tres primeros)
      <p class="pequeno">Izquierda: pronóstico del ECMWF, ${d.mapa
          ? `media de los ${d.mapa.miembros.length} de ${pr.miembros} escenarios que dan el patrón ${d.mapa.patron} (la de todos, a varios días vista, se suaviza tanto que parece otro patrón)`
          : `media de los ${pr.miembros} escenarios`}. Derecha: día de ejemplo de
        Font redibujado con ERA5. <a href="patrones.html#p${elegido}">Ver el patrón en el catálogo</a>.</p>
    </div>`;
  document.querySelectorAll("#detalle .op").forEach(b =>
    b.addEventListener("click", () => detalle(cat, pr, d, +b.dataset.p)));
  document.getElementById("discrepo")?.addEventListener("click", () => {
    VOTANDO = d.fecha;
    const m = misVotos()[d.fecha];
    detalle(cat, pr, d, m && m !== "otro" ? +m : elegido);
  });
  if (votando) {
    document.getElementById("otro-patron").addEventListener("change", e => { if (e.target.value) detalle(cat, pr, d, +e.target.value); });
    document.getElementById("enviar-voto").addEventListener("click", () => enviarVoto(cat, pr, d, elegido));
    document.getElementById("ninguno").addEventListener("click", () => enviarVoto(cat, pr, d, "otro"));
    document.getElementById("cancelar-voto").addEventListener("click", () => { VOTANDO = null; detalle(cat, pr, d); });
  }
}

function calor(cat, pr) {
  const n = pr.patrones.length;
  const filas = pr.patrones.map((num, i) => ({ num, v: pr.dias.map(d => d.probabilidades[i]) }))
    .filter(f => Math.max(...f.v) >= 0.05);
  const cab = pr.dias.map(d => `<th scope="col" class="${d.tramo === "tendencia" ? "tend" : ""}">${fechaCorta(d.fecha).replace(" ", "<br>")}</th>`).join("");
  const cuerpo = filas.map(f => `<tr><th scope="row">${insignia(cat, f.num, true)}</th>${f.v.map((v, t) => {
    const d = pr.dias[t];
    const c = clase(v);
    const texto = v >= 0.25 ? Math.round(100 * v) : "";
    return `<td class="c${c}${d.mostrado === f.num ? " mostrado" : ""}" tabindex="0"
              data-tip="${fechaCorta(d.fecha)} (D+${d.plazo}) · ${f.num} ${cat.por[f.num].nombre}: ${pct(v)}${d.mostrado === f.num ? " · mostrado" : ""}"
              aria-label="${fechaCorta(d.fecha)}, patrón ${f.num}: ${pct(v)}">${texto}</td>`;
  }).join("")}</tr>`).join("");
  const tabla = document.getElementById("calor");
  tabla.innerHTML = `<caption class="pequeno" style="caption-side:bottom;text-align:left;padding-top:.3rem">Filas: patrones; columnas: días; en cada casilla, la probabilidad (número si pasa del 25 %).</caption>
    <thead><tr><th></th>${cab}</tr></thead><tbody>${cuerpo}</tbody>`;
  document.getElementById("escala").innerHTML = "Probabilidad:" + ["2-10", "10-20", "20-30", "30-45", "45-60", "> 60"]
    .map((t, i) => ` <i style="background:var(--seq-${i + 1})"></i>${t} %`).join("");

  const tip = document.getElementById("tooltip");
  const mostrar = (e, el) => {
    tip.textContent = el.dataset.tip; tip.style.display = "block";
    const r = el.getBoundingClientRect();
    const x = Math.min(window.innerWidth - tip.offsetWidth - 8, Math.max(8, r.left + r.width / 2 - tip.offsetWidth / 2));
    const y = r.top - tip.offsetHeight - 8 < 8 ? r.bottom + 8 : r.top - tip.offsetHeight - 8;
    tip.style.left = x + "px"; tip.style.top = y + "px";
  };
  tabla.querySelectorAll("td").forEach(td => {
    td.addEventListener("mouseenter", e => mostrar(e, td));
    td.addEventListener("focus", e => mostrar(e, td));
    td.addEventListener("mouseleave", () => { tip.style.display = "none"; });
    td.addEventListener("blur", () => { tip.style.display = "none"; });
  });
}

function transiciones(cat, pr) {
  const ul = document.getElementById("transiciones");
  if (!pr.transiciones.length) { ul.innerHTML = "<li class='apagado'>Ninguno: el mismo patrón los 15 días.</li>"; return; }
  ul.innerHTML = pr.transiciones.map(t => {
    const conf = t.pasadas_comparadas === 0 ? '<span class="etiqueta">primera pasada</span>'
      : t.pasadas_que_coinciden === t.pasadas_comparadas ? `<span class="etiqueta bien">confirmado en ${t.pasadas_que_coinciden} de ${t.pasadas_comparadas} pasadas anteriores</span>`
      : t.pasadas_que_coinciden > 0 ? `<span class="etiqueta">visto en ${t.pasadas_que_coinciden} de ${t.pasadas_comparadas} pasadas anteriores</span>`
      : `<span class="etiqueta aviso">nuevo: no lo veían las pasadas anteriores</span>`;
    return `<li><b>${fechaCorta(t.fecha)}</b> <span class="apagado">D+${t.plazo}</span>
      ${insignia(cat, t.de, true)}<span class="flecha">→</span>${insignia(cat, t.a, true)}
      <span>${cat.por[t.a].nombre} (${pct(t.prob_a)})</span> ${conf}</li>`;
  }).join("");
}

(async () => {
  try {
    const [cat, pr] = await Promise.all([catalogo(), json("api/ultimo.json")]);
    const gen = new Date(pr.generado);
    document.getElementById("meta").innerHTML =
      `Pasada del ECMWF del ${fechaLarga(pr.pasada.slice(0, 10))} (00 UTC) · ${pr.miembros} miembros · calculado ${isNaN(gen) ? pr.generado : gen.toLocaleString("es-ES")} · modelo entrenado el ${pr.modelo.entrenado}`;
    try {
      const r = await fetch("mapas/pronostico/pasada.txt", { cache: "no-cache" });
      MAPAS_OK = r.ok && (await r.text()).trim() === pr.pasada.slice(0, 10);
    } catch (e) { MAPAS_OK = false; }
    const inicial = pr.dias.find(d => d.fecha === hoyISO()) || pr.dias[0];
    const pinta = elegido => {
      document.getElementById("tira-pronostico").innerHTML = pr.dias.filter(d => d.tramo !== "tendencia").map(d => tarjetaDia(cat, d, d === elegido)).join("");
      document.getElementById("tira-tendencia").innerHTML = pr.dias.filter(d => d.tramo === "tendencia").map(d => tarjetaDia(cat, d, d === elegido)).join("");
      detalle(cat, pr, elegido);
      document.querySelectorAll(".dia").forEach(b => b.addEventListener("click", () => pinta(pr.dias[+b.dataset.plazo])));
    };
    pinta(inicial);
    calor(cat, pr);
    transiciones(cat, pr);
  } catch (e) {
    document.getElementById("meta").innerHTML = `<div class="error">No se pudo cargar el pronóstico (${e.message}).</div>`;
  }
})();

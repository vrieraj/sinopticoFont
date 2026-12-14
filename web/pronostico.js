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

function detalle(cat, pr, d) {
  const p = cat.por[d.mostrado];
  const orden = pr.patrones.map((n, i) => [n, d.probabilidades[i]]).sort((a, b) => b[1] - a[1]).slice(0, 6);
  const max = orden[0][1];
  const titulo = d.fecha === hoyISO() ? "Hoy" : d.plazo === 0 ? "Día de la pasada" : `Dentro de ${d.plazo} días`;
  const estado = d.estado === "indefinido"
    ? `<p><span class="etiqueta aviso">Indefinido</span> Situaciones probables:
        ${d.probables.map(x => `${insignia(cat, x.patron, true)} ${cat.por[x.patron].nombre} (${pct(x.prob)})`).join(" · ")}</p>`
    : (d.duda ? `<p><span class="etiqueta aviso">Dudoso</span> el segundo patrón está cerca.</p>` : "");
  document.getElementById("detalle").innerHTML = `
    <div>
      <p class="pequeno" style="margin:0 0 .3rem">${titulo} · ${fechaLarga(d.fecha)} · ${d.tramo === "tendencia" ? "tendencia" : "pronóstico"} a D+${d.plazo}</p>
      <div class="titular">${insignia(cat, d.mostrado)}<div><h2>${p.nombre}</h2>
        <span class="pequeno">Código ${p.codigo} · familia ${p.familia}: ${cat.familias[p.familia].nombre}</span></div></div>
      ${estado}
      <div class="datos">
        <div><b>${pct(d.prob_mostrado)}</b><span>probabilidad del patrón mostrado</span></div>
        <div><b>${pct(d.acuerdo_miembros)}</b><span>miembros del ECMWF que lo ven</span></div>
        <div><b>${pct(d.acierto_backtest.top1)} / ${pct(d.acierto_backtest.top3)}</b><span>acierto histórico a este plazo (exacto / entre 3)</span></div>
      </div>
      <p class="pequeno">${p.resumen}</p>
      <h3 style="margin-top:1rem">Patrones más probables</h3>
      <div class="barras" role="list">
        ${orden.map(([n, v]) => `
          <div class="nombre" role="listitem">${insignia(cat, n, true)}<span>${cat.por[n].nombre}</span></div>
          <div class="pista"><div class="barra" style="width:${(100 * v / max).toFixed(1)}%"></div></div>
          <div class="valor">${pct(v)}</div>`).join("")}
      </div>
    </div>
    <figure style="margin:0">
      <div class="mapa"><img src="${p.mapa}" alt="Mapa del día de ejemplo de Font del patrón ${d.mostrado} (${p.nombre}), redibujado con ERA5: altura de 500 hPa en color e isobaras." width="760" height="620"></div>
      <figcaption class="pequeno" style="margin-top:.4rem">Ejemplo de Font del patrón ${d.mostrado}
        (${p.fecha_ejemplo.split("-").reverse().join("/")}), redibujado con ERA5. No es el mapa previsto: es el
        «retrato» del patrón. <a href="patrones.html#p${d.mostrado}">Ver el catálogo</a>.</figcaption>
    </figure>`;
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

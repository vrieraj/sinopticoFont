// sinopticoFont · servicio del juego (Cloudflare Worker + D1): guarda las respuestas y las entrega a la Action.
//
// Sin cuentas: cada jugador es un identificador anónimo (UUID) que genera su navegador, con un alias opcional.
//   POST /respuestas   {jugador, alias?, respuestas: [{item, fecha, a, b, izquierda, eleccion, ms, control, correcto}]}
//   POST /votos        {jugador, alias?, pasada, fecha, plazo, mostrado, eleccion: "1".."23" | "otro"}
//   GET  /votos?fecha=AAAA-MM-DD → reparto de votos de ese día (el último de cada jugador)
//   GET  /exportar     (cabecera Authorization: Bearer <EXPORT_TOKEN>) → todas las respuestas, para la Action
//   GET  /estado       → {respuestas, jugadores}: para comprobar que funciona
//   GET  /clasificacion[?jugador=<uuid>] → los 20 primeros (alias, puntos, respuestas, fiabilidad) + tu puesto
//        Puntos calculados aquí con las respuestas guardadas (no los manda el navegador): 10 por acierto en las de
//        control y 3 por respuesta («a», «b» u «otro») en los días por etiquetar.
// Variables: ORIGENES (orígenes permitidos, separados por comas), EXPORT_TOKEN (secreto: `wrangler secret put`).

const MAX_LOTE = 50;
const ELECCIONES = new Set(["a", "b", "otro", "nose"]);

function cors(req, env) {
  const origen = req.headers.get("Origin") || "";
  const permitidos = (env.ORIGENES || "").split(",").map(s => s.trim()).filter(Boolean);
  const ok = permitidos.includes(origen);
  return {
    "Access-Control-Allow-Origin": ok ? origen : permitidos[0] || "",
    "Access-Control-Allow-Methods": "GET, POST, OPTIONS",
    "Access-Control-Allow-Headers": "Content-Type",
    "Vary": "Origin",
  };
}

function json(datos, estado, cabeceras) {
  return new Response(JSON.stringify(datos), { status: estado, headers: { "Content-Type": "application/json", ...cabeceras } });
}

const texto = (x, n) => (typeof x === "string" ? x.slice(0, n) : null);
const entero = x => (Number.isInteger(x) ? x : null);

async function recibir(req, env, c) {
  let cuerpo;
  try { cuerpo = await req.json(); } catch { return json({ error: "JSON no válido" }, 400, c); }
  const jugador = texto(cuerpo.jugador, 64);
  if (!jugador || !/^[0-9a-f-]{16,64}$/i.test(jugador)) return json({ error: "jugador no válido" }, 400, c);
  const lista = Array.isArray(cuerpo.respuestas) ? cuerpo.respuestas.slice(0, MAX_LOTE) : [];
  const alias = texto(cuerpo.alias, 40);
  const ahora = new Date().toISOString();
  const sentencias = [];
  for (const r of lista) {
    const item = texto(r.item, 20), fecha = texto(r.fecha, 10);
    if (!item || !fecha || !/^\d{4}-\d{2}-\d{2}$/.test(fecha) || !ELECCIONES.has(r.eleccion)) continue;
    sentencias.push(env.DB.prepare(
      `INSERT INTO respuestas (jugador, alias, item, fecha, a, b, izquierda, eleccion, ms, control, correcto, recibido)
       VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)`).bind(
      jugador, alias, item, fecha, entero(r.a), entero(r.b), entero(r.izquierda), r.eleccion,
      entero(r.ms), r.control ? 1 : 0, r.correcto === true ? 1 : r.correcto === false ? 0 : null, ahora));
  }
  if (sentencias.length) await env.DB.batch(sentencias);
  return json({ guardadas: sentencias.length }, 200, c);
}

const FECHA = /^\d{4}-\d{2}-\d{2}$/;

async function votar(req, env, c) {
  let v;
  try { v = await req.json(); } catch { return json({ error: "JSON no válido" }, 400, c); }
  const jugador = texto(v.jugador, 64);
  const e = String(v.eleccion ?? "");
  const n = Number(e);
  if (!jugador || !/^[0-9a-f-]{16,64}$/i.test(jugador) || !FECHA.test(v.pasada || "") || !FECHA.test(v.fecha || "")
      || !Number.isInteger(v.plazo) || v.plazo < 0 || v.plazo > 20
      || !(e === "otro" || (Number.isInteger(n) && n >= 1 && n <= 23)))
    return json({ error: "voto no válido" }, 400, c);
  await env.DB.prepare(`INSERT INTO votos (jugador, alias, pasada, fecha, plazo, mostrado, eleccion, recibido)
                        VALUES (?, ?, ?, ?, ?, ?, ?, ?)`)
    .bind(jugador, texto(v.alias, 40), v.pasada, v.fecha, v.plazo, entero(v.mostrado), e, new Date().toISOString()).run();
  return reparto(v.fecha, env, c);
}

async function reparto(fecha, env, c) {
  if (!FECHA.test(fecha || "")) return json({ error: "fecha no válida" }, 400, c);
  const { results } = await env.DB.prepare(
    `SELECT eleccion, COUNT(*) AS n FROM votos v
     WHERE fecha = ? AND id = (SELECT MAX(id) FROM votos w WHERE w.jugador = v.jugador AND w.fecha = v.fecha)
     GROUP BY eleccion ORDER BY n DESC`).bind(fecha).all();
  return json({ fecha, total: results.reduce((a, r) => a + r.n, 0), reparto: results }, 200, { ...c, "Cache-Control": "no-store" });
}

const TOP = 20;
const POR_JUGADOR = `
  SELECT jugador,
         (SELECT alias FROM respuestas r2 WHERE r2.jugador = r.jugador AND alias IS NOT NULL AND alias != ''
          ORDER BY id DESC LIMIT 1) AS alias,
         COUNT(*) AS respuestas,
         SUM(control = 1 AND correcto IS NOT NULL) AS controles,
         SUM(control = 1 AND correcto = 1) AS aciertos,
         SUM(CASE WHEN control = 1 AND correcto = 1 THEN 10
                  WHEN control = 0 AND eleccion != 'nose' THEN 3 ELSE 0 END) AS puntos
  FROM respuestas r GROUP BY jugador`;

async function clasificacion(url, env, c) {
  const { results } = await env.DB.prepare(`${POR_JUGADOR} ORDER BY puntos DESC, respuestas DESC`).all();
  const fila = (j, i) => ({
    puesto: i + 1, alias: j.alias || null, puntos: j.puntos, respuestas: j.respuestas,
    fiabilidad: j.controles >= 5 ? Math.round(100 * j.aciertos / j.controles) / 100 : null,
  });
  const yo = url.searchParams.get("jugador");
  const i = yo ? results.findIndex(j => j.jugador === yo) : -1;
  const totales = await env.DB.prepare(
    "SELECT COUNT(*) AS respuestas, COUNT(DISTINCT jugador) AS jugadores, " +
    "COUNT(DISTINCT CASE WHEN control = 0 THEN fecha END) AS dias FROM respuestas").first();
  return json({
    totales,
    primeros: results.slice(0, TOP).map((j, k) => ({ ...fila(j, k), tu: k === i })),
    tu: i >= 0 ? fila(results[i], i) : null,
  }, 200, { ...c, "Cache-Control": "no-store" });
}

export default {
  async fetch(req, env) {
    const c = cors(req, env);
    const url = new URL(req.url);
    if (req.method === "OPTIONS") return new Response(null, { status: 204, headers: c });
    if (req.method === "POST" && url.pathname === "/respuestas") return recibir(req, env, c);
    if (req.method === "GET" && url.pathname === "/estado") {
      const r = await env.DB.prepare("SELECT COUNT(*) AS respuestas, COUNT(DISTINCT jugador) AS jugadores FROM respuestas").first();
      return json(r, 200, c);
    }
    if (req.method === "POST" && url.pathname === "/votos") return votar(req, env, c);
    if (req.method === "GET" && url.pathname === "/votos") return reparto(url.searchParams.get("fecha"), env, c);
    if (req.method === "GET" && url.pathname === "/clasificacion") return clasificacion(url, env, c);
    if (req.method === "GET" && url.pathname === "/exportar") {
      if (!env.EXPORT_TOKEN || req.headers.get("Authorization") !== `Bearer ${env.EXPORT_TOKEN}`)
        return json({ error: "no autorizado" }, 401, c);
      const { results } = await env.DB.prepare("SELECT * FROM respuestas ORDER BY id").all();
      const votos = await env.DB.prepare("SELECT * FROM votos ORDER BY id").all();
      return json({ respuestas: results, votos: votos.results }, 200, c);
    }
    return json({ error: "no encontrado" }, 404, c);
  },
};

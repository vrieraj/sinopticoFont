// sinopticoFont · servicio del juego (Cloudflare Worker + D1): guarda las respuestas y las entrega a la Action.
//
// Sin cuentas: cada jugador es un identificador anónimo (UUID) que genera su navegador, con un alias opcional.
//   POST /respuestas   {jugador, alias?, respuestas: [{item, fecha, a, b, izquierda, eleccion, ms, control, correcto}]}
//   GET  /exportar     (cabecera Authorization: Bearer <EXPORT_TOKEN>) → todas las respuestas, para la Action
//   GET  /estado       → {respuestas, jugadores}: para comprobar que funciona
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
    if (req.method === "GET" && url.pathname === "/exportar") {
      if (!env.EXPORT_TOKEN || req.headers.get("Authorization") !== `Bearer ${env.EXPORT_TOKEN}`)
        return json({ error: "no autorizado" }, 401, c);
      const { results } = await env.DB.prepare("SELECT * FROM respuestas ORDER BY id").all();
      return json({ respuestas: results }, 200, c);
    }
    return json({ error: "no encontrado" }, 404, c);
  },
};

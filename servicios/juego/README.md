# Servicio del juego

Guarda las respuestas del juego (`web/juego.html`). GitHub Pages solo sirve ficheros, así que las respuestas van a
un **Cloudflare Worker** (una función pequeña que se ejecuta en los servidores de Cloudflare) con una base de datos
**D1** (SQLite). Plan gratuito: 100.000 peticiones al día y 5 GB de base de datos, de sobra.
Sin cuentas de usuario: cada jugador es un identificador anónimo que genera su navegador, con un alias opcional.

El jugador nunca ve la dirección del servicio: entra en `https://vrieraj.github.io/sinopticoFont/juego.html` y su
navegador envía las respuestas al servicio en segundo plano.

## Puesta en marcha (una vez)

**1. Iniciar sesión** (lo hace la persona dueña de la cuenta de Cloudflare, en una terminal):

```bash
cd servicios/juego
npx wrangler login        # abre el navegador: entrar en Cloudflare y pulsar «Allow»
```

**2. Subdominio `workers.dev`**: abrir una vez el panel *Workers & Pages* de Cloudflare (lo crea solo) y, si se
quiere, cambiarle el nombre allí. Desde la línea de comandos falla con «unknown error».

**3. El resto** (desde `servicios/juego`):

```bash
npx wrangler d1 create sinopticofont-juego                         # copiar el database_id en wrangler.toml
npx wrangler d1 execute sinopticofont-juego --remote --file schema.sql
npx wrangler secret put EXPORT_TOKEN      # una clave larga; la misma, como secreto JUEGO_EXPORT_TOKEN en GitHub
npx wrangler deploy                       # da la URL: https://sinopticofont-juego.<subdominio>.workers.dev
```

**4.** Poner esa URL en `web/juego-config.js` (`endpoint`). Mientras esté vacía, el juego funciona en «modo
práctica»: guarda las respuestas solo en el navegador y no muestra la clasificación.

Para probar en local: `npx wrangler dev --local` (base de datos local en `.wrangler/`, fuera de git).

## Uso

- `POST /respuestas`: lo llama el juego por lotes. Con «otro», `patron` es el elegido entre los propuestos después y
  `rechazados`, los descartados; si descarta los 23, llega como «nose».
- **Informe nuevo de AEMET**: tras `patrones.juego.actualizar()`, cargar lo que ha dicho de los días del juego:
  `npx wrangler d1 execute sinopticofont-juego --remote --config wrangler.toml --file soluciones.sql`. La clasificación
  revalora sola las respuestas ya dadas (no se modifican): acierto, de 3 a 10 puntos; fallo, conserva los 3. Cuentan
  para la fiabilidad, salvo las transiciones (acertar el destino solo da puntos).
- `GET /clasificacion?jugador=<uuid>`: los 20 primeros y tu puesto. Los puntos se calculan aquí con las respuestas
  guardadas (10 por acierto en un día de control, 3 por respuesta en un día por etiquetar), no los manda el
  navegador. Fiabilidad = aciertos en los días de control, con al menos 5.
- `POST /votos` y `GET /votos?fecha=AAAA-MM-DD`: votos del pronóstico («¿no opinas lo mismo que el modelo?»),
  con el mismo identificador anónimo que el juego; cuenta el último voto de cada jugador por día. Plazo 0 = el día
  de la pasada (etiqueta); plazos mayores = opinión sobre el pronóstico (se contrasta cuando AEMET publique).
- `GET /estado`: número de respuestas y jugadores.
- `GET /exportar` con `Authorization: Bearer <EXPORT_TOKEN>`: todas las respuestas y los votos, para la Action semanal que
  calcula la fiabilidad de cada jugador y las etiquetas por votos (hito 7).

## Compartir

`python -m patrones.qr_juego` (necesita `segno`) genera el QR (`web/qr-juego.svg`) y la imagen de vista previa
para WhatsApp y redes (`web/juego-portada.png`, etiquetas `og:` de `juego.html`).

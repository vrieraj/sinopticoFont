# Servicio del juego

Guarda las respuestas del juego (`web/juego.html`). GitHub Pages solo sirve ficheros, así que las respuestas van a
un **Cloudflare Worker** con una base de datos **D1** (plan gratuito: 100.000 peticiones y 5 GB al día, de sobra).
Sin cuentas de usuario: cada jugador es un identificador anónimo que genera su navegador, con un alias opcional.

## Puesta en marcha (una vez)

```bash
cd servicios/juego
npx wrangler login                                      # cuenta gratuita de Cloudflare
npx wrangler d1 create sinopticofont-juego              # copia el database_id en wrangler.toml
npx wrangler d1 execute sinopticofont-juego --remote --file schema.sql
npx wrangler secret put EXPORT_TOKEN                    # una clave larga cualquiera (también como secreto de GitHub)
npx wrangler deploy                                     # da la URL: https://sinopticofont-juego.<cuenta>.workers.dev
```

Después, poner esa URL en `web/juego-config.js` (`endpoint`). Mientras esté vacía, el juego funciona en «modo
práctica»: guarda las respuestas solo en el navegador.

## Uso

- `POST /respuestas`: lo llama el juego por lotes.
- `GET /estado`: número de respuestas y jugadores.
- `GET /exportar` con `Authorization: Bearer <EXPORT_TOKEN>`: todas las respuestas, para la Action semanal que
  calcula la fiabilidad de cada jugador y las etiquetas por votos (hito 7).

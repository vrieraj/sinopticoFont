-- Respuestas del juego (una fila por respuesta). Sin datos personales: `jugador` es un UUID anónimo del navegador.
CREATE TABLE IF NOT EXISTS respuestas (
  id        INTEGER PRIMARY KEY AUTOINCREMENT,
  jugador   TEXT NOT NULL,
  alias     TEXT,
  item      TEXT NOT NULL,       -- n2026-05-03 (día por etiquetar) o c2023-07-14 (control)
  fecha     TEXT NOT NULL,
  a         INTEGER,             -- los dos patrones propuestos
  b         INTEGER,
  izquierda INTEGER,             -- cuál se mostró a la izquierda (para medir el sesgo de posición)
  eleccion  TEXT NOT NULL,       -- a | b | otro | nose
  patron    INTEGER,             -- con «otro»: el patrón elegido entre los propuestos después (NULL en las antiguas)
  rechazados TEXT,               -- patrones propuestos tras «otro» y descartados, en orden: «21,14,20»
  ms        INTEGER,             -- tiempo de respuesta
  control   INTEGER NOT NULL,    -- 1 = respuesta conocida
  correcto  INTEGER,             -- solo en los de control
  recibido  TEXT NOT NULL
);
CREATE INDEX IF NOT EXISTS respuestas_item ON respuestas (item);
CREATE INDEX IF NOT EXISTS respuestas_jugador ON respuestas (jugador);

-- Lo que AEMET ha dicho después de los días preguntados (soluciones.sql, de patrones/juego.py). Las respuestas no se
-- modifican: la clasificación las valora cruzándolas con esta tabla. transicion = 1: `patron` es el de destino.
CREATE TABLE IF NOT EXISTS soluciones (
  fecha      TEXT PRIMARY KEY,
  patron     INTEGER NOT NULL,
  transicion INTEGER NOT NULL DEFAULT 0
);

-- Votos del pronóstico («¿no opinas lo mismo que el modelo?»). Uno por jugador y día: cuenta el último.
-- plazo 0 = el día de la pasada (casi la realidad: etiqueta); plazos > 0 = opinión sobre el pronóstico.
CREATE TABLE IF NOT EXISTS votos (
  id        INTEGER PRIMARY KEY AUTOINCREMENT,
  jugador   TEXT NOT NULL,       -- el mismo UUID anónimo que el juego (así se le aplica su fiabilidad)
  alias     TEXT,
  pasada    TEXT NOT NULL,       -- AAAA-MM-DD (00 UTC)
  fecha     TEXT NOT NULL,       -- día votado
  plazo     INTEGER NOT NULL,
  mostrado  INTEGER,             -- patrón que mostraba el modelo
  eleccion  TEXT NOT NULL,       -- 1..23 | otro
  recibido  TEXT NOT NULL
);
CREATE INDEX IF NOT EXISTS votos_fecha ON votos (fecha);

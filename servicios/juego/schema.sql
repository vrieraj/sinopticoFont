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
  ms        INTEGER,             -- tiempo de respuesta
  control   INTEGER NOT NULL,    -- 1 = respuesta conocida
  correcto  INTEGER,             -- solo en los de control
  recibido  TEXT NOT NULL
);
CREATE INDEX IF NOT EXISTS respuestas_item ON respuestas (item);
CREATE INDEX IF NOT EXISTS respuestas_jugador ON respuestas (jugador);

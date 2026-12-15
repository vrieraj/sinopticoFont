"""Para compartir el juego (se genera una vez; la dirección no cambia):
- QR con la dirección → web/qr-juego.svg
- portada para la vista previa de WhatsApp y redes (og:image, 1200 × 630) → web/juego-portada.png: un día de
  control fácil y sus dos opciones, de los mapas de `patrones.juego` (datos/juego/mapas/).

    pip install segno && python -m patrones.qr_juego
"""
from pathlib import Path

import segno

URL = "https://vrieraj.github.io/sinopticoFont/juego.html"
RAIZ = Path(__file__).resolve().parent.parent
DESTINO = RAIZ / "web" / "qr-juego.svg"
PORTADA = RAIZ / "web" / "juego-portada.png"
MAPAS = RAIZ / "datos" / "juego" / "mapas"
EJEMPLO = ("2020-06-08", 8, 5)     # día de control de nivel 1 (AEMET: 8) y las dos opciones


def portada():
    import matplotlib
    matplotlib.use("Agg")
    import matplotlib.pyplot as plt
    import matplotlib.image as mpimg

    fecha, a, b = EJEMPLO
    fig = plt.figure(figsize=(12, 6.3), dpi=100, facecolor="#f6f5f2")
    fig.text(0.035, 0.90, "¿A qué patrón se parece más?", fontsize=34, weight="bold", color="#0b0b0b")
    fig.text(0.035, 0.825, "Un juego para etiquetar días con los patrones sinópticos de Font · sinopticoFont",
             fontsize=15, color="#52514e")
    for img, caja, rotulo in [(MAPAS / "dias" / f"{fecha}.png", [0.035, 0.05, 0.50, 0.72], "Este día…"),
                              (MAPAS / "ref" / f"{a:02d}.png", [0.585, 0.43, 0.38, 0.34], "¿se parece a este?"),
                              (MAPAS / "ref" / f"{b:02d}.png", [0.585, 0.05, 0.38, 0.34], "¿o a este?")]:
        ax = fig.add_axes(caja)
        ax.imshow(mpimg.imread(img))
        ax.set_axis_off()
        ax.text(0.02, 0.97, rotulo, transform=ax.transAxes, va="top", fontsize=14, weight="bold",
                bbox=dict(boxstyle="round,pad=0.3", fc="white", ec="none", alpha=0.9))
    fig.savefig(PORTADA, facecolor=fig.get_facecolor())
    plt.close(fig)
    print(PORTADA, PORTADA.stat().st_size, "bytes")


def main():
    qr = segno.make(URL, error="m")
    qr.save(DESTINO, kind="svg", scale=6, border=2, dark="#0b0b0b", light="#ffffff", xmldecl=False,
            svgns=True, title="QR del juego sinopticoFont")
    print(DESTINO, DESTINO.stat().st_size, "bytes")
    portada()


if __name__ == "__main__":
    main()

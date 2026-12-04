#!/usr/bin/env python3
"""Imaxes do instalador clásico de Windows.

- Anonimizador: `asistente.bmp` (imaxe lateral do asistente) co logo
  aprobado, o pórtico en branco sobre granate. O seu `anonimizador.ico` e as
  imaxes de `instalador/msix/logo/` non se debuxan aquí.
- Conversor: `conversor.ico` e `asistente-conversor.bmp`, debuxados aquí.

Uso (co venv do repositorio, que ten Pillow):
    .venv/bin/python instalador/windows/xerar_icona.py

Os ficheiros xerados VERSIÓNANSE xunto a este script (e úsanse directamente
en `crear-paquetes.sh`), así non fai falta Pillow para construír o instalador.
"""

from pathlib import Path

from PIL import Image, ImageDraw

AQUI = Path(__file__).resolve().parent
GRANATE = (122, 15, 46)
BRANCO = (255, 255, 255, 255)
CINTO = (226, 232, 230, 255)
LIÑA = (150, 170, 164, 255)
BARRA = (24, 32, 30, 255)

BASE = 1024  # debúxase grande e redúcese (suavizado dos bordos)


AZUL = (35, 82, 140, 255)


def debuxar_conversor() -> Image.Image:
    """Icona do Reductor de tokens (o seu paquete MSIX): a mesma
    folla sobre fondo azul, coas liñas á vista e a marca de Markdown (M e
    frecha cara abaixo) na parte de abaixo."""
    im = Image.new("RGBA", (BASE, BASE), (0, 0, 0, 0))
    d = ImageDraw.Draw(im)
    d.rounded_rectangle((32, 32, BASE - 32, BASE - 32), radius=200, fill=AZUL)
    x0, y0, x1, y1 = 250, 170, 774, 854
    dobra = 150
    d.polygon([(x0, y0), (x1 - dobra, y0), (x1, y0 + dobra), (x1, y1), (x0, y1)], fill=BRANCO)
    d.polygon([(x1 - dobra, y0), (x1 - dobra, y0 + dobra), (x1, y0 + dobra)], fill=CINTO)
    for i, y in enumerate((360, 450)):
        ancho = 524 - 2 * 60 - (0 if i == 0 else 130)
        d.rounded_rectangle((x0 + 60, y - 14, x0 + 60 + ancho, y + 14), radius=14, fill=LIÑA)
    # marca de Markdown: M (trazo groso) e frecha cara abaixo
    grosor = 46
    m = [(320, 760), (320, 560), (410, 660), (500, 560), (500, 760)]
    d.line(m, fill=BARRA, width=grosor, joint="curve")
    for x, y in (m[0], m[-1]):
        d.ellipse((x - grosor // 2, y - grosor // 2, x + grosor // 2, y + grosor // 2), fill=BARRA)
    d.rectangle((604 - grosor // 2, 560, 604 + grosor // 2, 680), fill=BARRA)
    d.polygon([(536, 668), (672, 668), (604, 770)], fill=BARRA)
    return im


def bitmap_asistente(icona: Image.Image) -> Image.Image:
    """164x314, o tamaño que espera MUI2 para as páxinas de benvida/final:
    degradado verde con a icona arriba."""
    ancho, alto = 164, 314
    bm = Image.new("RGB", (ancho, alto))
    d = ImageDraw.Draw(bm)
    arriba, abaixo = (38, 132, 108), (16, 62, 50)
    for y in range(alto):
        t = y / (alto - 1)
        d.line([(0, y), (ancho, y)], fill=tuple(round(a + (b - a) * t) for a, b in zip(arriba, abaixo)))
    ic = icona.resize((112, 112), Image.LANCZOS)
    bm.paste(ic, ((ancho - 112) // 2, 34), ic)
    return bm


def bitmap_asistente_anonimizador(logo: Image.Image) -> Image.Image:
    bm = Image.new("RGB", (164, 314), GRANATE)
    ic = logo.convert("RGBA").resize((148, 148), Image.LANCZOS)
    bm.paste(ic, (8, 24), ic)
    return bm


if __name__ == "__main__":
    tamanos = [(16, 16), (24, 24), (32, 32), (48, 48), (64, 64), (128, 128), (256, 256)]
    logo = Image.open(AQUI.parent / "msix" / "logo" / "logo_nombre_256.png")
    bitmap_asistente_anonimizador(logo).save(AQUI / "asistente.bmp", format="BMP")
    im = debuxar_conversor()
    bitmap_asistente(im).save(AQUI / "asistente-conversor.bmp", format="BMP")
    im.resize((256, 256), Image.LANCZOS).save(AQUI / "conversor.ico", format="ICO", sizes=tamanos)
    print("Xerado en", AQUI)

"""Genera el ícono multi-resolución assets/icon.ico para Windows."""

from __future__ import annotations

from pathlib import Path
from PIL import Image, ImageDraw


def generate_icon(out_ico: Path, out_png: Path) -> None:
    size = 512
    img = Image.new("RGBA", (size, size), (0, 0, 0, 0))
    draw = ImageDraw.Draw(img)

    # Fondo redondeado azul-pizarra oscuro con borde sutil esmeralda
    margin = 24
    radius = 110
    draw.rounded_rectangle(
        [margin, margin, size - margin, size - margin],
        radius=radius,
        fill=(15, 23, 34, 255),
        outline=(34, 197, 94, 255),
        width=14,
    )

    # Círculo interior suave
    draw.ellipse([92, 92, size - 92, size - 92], fill=(23, 36, 52, 255))

    # Barras de onda de audio estilizadas (verde esmeralda + celeste)
    bars = [
        (146, 210, 178, 302, (56, 189, 248, 255)),
        (198, 155, 230, 357, (34, 197, 94, 255)),
        (240, 122, 272, 390, (74, 222, 128, 255)),
        (282, 165, 314, 347, (34, 197, 94, 255)),
        (334, 208, 366, 304, (56, 189, 248, 255)),
    ]
    for x0, y0, x1, y1, color in bars:
        draw.rounded_rectangle([x0, y0, x1, y1], radius=16, fill=color)

    out_ico.parent.mkdir(parents=True, exist_ok=True)
    img.save(out_png, format="PNG")
    img.save(
        out_ico,
        format="ICO",
        sizes=[(16, 16), (24, 24), (32, 32), (48, 48), (64, 64), (128, 128), (256, 256)],
    )
    print(f"Icono generado: {out_ico}")


if __name__ == "__main__":
    root = Path(__file__).resolve().parent.parent
    generate_icon(root / "assets" / "icon.ico", root / "assets" / "icon.png")

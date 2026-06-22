#!/usr/bin/env python3
"""Genera resources/drawables/launcher_icon.png (40x40) por codigo.

Connect IQ pide el launcher icon como PNG. Para Forerunner 255 el tamano
recomendado es 40x40. Dibujamos un disco naranja "Claude" con una "C" blanca.
Ejecuta:  python3 generate_icon.py
"""
import os
from PIL import Image, ImageDraw, ImageFont

SIZE = 40
CLAUDE_ORANGE = (217, 119, 87, 255)  # 0xD97757
WHITE = (255, 255, 255, 255)
TRANSPARENT = (0, 0, 0, 0)

OUT = os.path.join("resources", "drawables", "launcher_icon.png")


def main():
    # Render a 4x para antialias y luego reducir: bordes mas limpios.
    scale = 4
    big = SIZE * scale
    img = Image.new("RGBA", (big, big), TRANSPARENT)
    draw = ImageDraw.Draw(img)

    # Disco naranja con un pequeno margen.
    margin = 1 * scale
    draw.ellipse([margin, margin, big - margin, big - margin], fill=CLAUDE_ORANGE)

    # "C" centrada. Buscamos una fuente bold del sistema; si no, default.
    letter = "C"
    font = None
    for path in [
        "/System/Library/Fonts/Supplemental/Arial Bold.ttf",
        "/System/Library/Fonts/SFNSRounded.ttf",
        "/Library/Fonts/Arial Bold.ttf",
    ]:
        if os.path.exists(path):
            font = ImageFont.truetype(path, int(big * 0.62))
            break
    if font is None:
        font = ImageFont.load_default()

    bbox = draw.textbbox((0, 0), letter, font=font)
    tw, th = bbox[2] - bbox[0], bbox[3] - bbox[1]
    tx = (big - tw) / 2 - bbox[0]
    ty = (big - th) / 2 - bbox[1]
    draw.text((tx, ty), letter, font=font, fill=WHITE)

    img = img.resize((SIZE, SIZE), Image.LANCZOS)
    os.makedirs(os.path.dirname(OUT), exist_ok=True)
    img.save(OUT)
    print("Escrito", OUT, img.size, img.mode)


if __name__ == "__main__":
    main()

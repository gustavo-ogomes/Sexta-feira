"""Logo da SEXTA-FEIRA desenhado em código (original; sem arquivos de imagem de terceiros).

Disco azul-marinho com aro de marcações (HUD), anel segmentado em três arcos, órbita inclinada e núcleo de
energia brilhante — a mesma linguagem visual do núcleo da interface. Em tamanhos pequenos (≤ 32 px) usa uma
versão simplificada, para continuar nítido na barra de tarefas e na bandeja.
"""
from __future__ import annotations

import math
from pathlib import Path

CYAN = (110, 200, 255)
ICE = (235, 248, 255)


def make_icon(size: int = 256):
    from PIL import Image, ImageChops, ImageDraw, ImageFilter

    ss = 4                                    # superamostragem → bordas suaves
    s = size * ss
    small = size <= 32
    img = Image.new("RGBA", (s, s), (0, 0, 0, 0))
    d = ImageDraw.Draw(img)
    c = s / 2

    def box(r: float) -> tuple[float, float, float, float]:
        return (c - r * s, c - r * s, c + r * s, c + r * s)

    # Disco com gradiente radial (centro azul → borda quase preta)
    for i in range(40, 0, -1):
        k = i / 40
        col = (int(2 + 12 * (1 - k)), int(8 + 40 * (1 - k)), int(32 + 110 * (1 - k)), 255)
        d.ellipse(box(0.48 * k), fill=col)
    mask = Image.new("L", (s, s), 0)
    ImageDraw.Draw(mask).ellipse(box(0.48), fill=255)

    # Brilho do núcleo
    glow = Image.new("RGBA", (s, s), (0, 0, 0, 0))
    ImageDraw.Draw(glow).ellipse(box(0.2), fill=(80, 180, 255, 210))
    glow = glow.filter(ImageFilter.GaussianBlur(s * 0.06))
    glow.putalpha(ImageChops.multiply(glow.getchannel("A"), mask))
    img.alpha_composite(glow)
    d = ImageDraw.Draw(img)

    lw = max(2, int(s * (0.045 if small else 0.022)))
    # Aro externo
    d.ellipse(box(0.455), outline=CYAN + (255,), width=lw)
    if not small:
        # Marcações (24), as de 90° mais longas
        for k in range(24):
            a = k * math.tau / 24
            r1, r2 = 0.40, (0.36 if k % 6 == 0 else 0.385)
            d.line([(c + r1 * s * math.cos(a), c + r1 * s * math.sin(a)),
                    (c + r2 * s * math.cos(a), c + r2 * s * math.sin(a))],
                   fill=CYAN + (200,), width=max(1, lw // 2))
        # Anel segmentado (3 arcos)
        for start in (-80, 40, 160):
            d.arc(box(0.31), start, start + 95, fill=(150, 220, 255, 255), width=lw)
        # Órbita inclinada (elipse fina girada)
        orb = Image.new("RGBA", (s, s), (0, 0, 0, 0))
        ImageDraw.Draw(orb).ellipse((c - 0.30 * s, c - 0.11 * s, c + 0.30 * s, c + 0.11 * s),
                                    outline=(190, 235, 255, 200), width=max(1, lw // 2))
        img.alpha_composite(orb.rotate(-28, resample=Image.BICUBIC, center=(c, c)))
        d = ImageDraw.Draw(img)
    else:
        d.arc(box(0.30), -60, 60, fill=(150, 220, 255, 255), width=lw)
        d.arc(box(0.30), 120, 240, fill=(150, 220, 255, 255), width=lw)
    # Núcleo
    d.ellipse(box(0.14 if small else 0.12), fill=ICE + (255,))
    d.ellipse(box(0.06 if small else 0.05), fill=(255, 255, 255, 255))
    return img.resize((size, size), Image.LANCZOS)


def save_ico(path: Path) -> Path:
    path.parent.mkdir(parents=True, exist_ok=True)
    sizes = [16, 24, 32, 48, 64, 128, 256]
    imgs = [make_icon(n) for n in sizes]
    imgs[-1].save(path, format="ICO", sizes=[(n, n) for n in sizes], append_images=imgs[:-1])
    return path


def save_png(path: Path, size: int = 256) -> Path:
    path.parent.mkdir(parents=True, exist_ok=True)
    make_icon(size).save(path, format="PNG")
    return path

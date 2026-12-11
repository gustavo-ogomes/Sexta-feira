"""Ícone do aplicativo desenhado em código (sem arquivos de imagem de terceiros)."""
from __future__ import annotations

from pathlib import Path


def make_icon(size: int = 256):
    from PIL import Image, ImageChops, ImageDraw, ImageFilter

    s = size
    img = Image.new("RGBA", (s, s), (0, 0, 0, 0))
    ImageDraw.Draw(img).ellipse((s * .04, s * .04, s * .96, s * .96), fill=(6, 14, 24, 255))
    glow = Image.new("RGBA", (s, s), (0, 0, 0, 0))
    g = ImageDraw.Draw(glow)
    g.ellipse((s * .30, s * .30, s * .70, s * .70), fill=(65, 227, 255, 200))
    blurred = glow.filter(ImageFilter.GaussianBlur(s * .06))
    mask = Image.new("L", (s, s), 0)
    ImageDraw.Draw(mask).ellipse((s * .04, s * .04, s * .96, s * .96), fill=255)
    blurred.putalpha(ImageChops.multiply(blurred.getchannel("A"), mask))
    img.alpha_composite(blurred)
    d = ImageDraw.Draw(img)
    w = max(2, s // 28)
    d.ellipse((s * .08, s * .08, s * .92, s * .92), outline=(65, 227, 255, 255), width=w)
    d.arc((s * .18, s * .18, s * .82, s * .82), 200, 330, fill=(150, 235, 255, 255), width=max(1, w // 2))
    d.arc((s * .18, s * .18, s * .82, s * .82), 20, 150, fill=(150, 235, 255, 255), width=max(1, w // 2))
    d.ellipse((s * .36, s * .36, s * .64, s * .64), fill=(232, 250, 255, 255))
    return img


def save_ico(path: Path) -> Path:
    path.parent.mkdir(parents=True, exist_ok=True)
    make_icon(256).save(path, format="ICO", sizes=[(16, 16), (24, 24), (32, 32), (48, 48), (64, 64), (128, 128), (256, 256)])
    return path

"""Borde blanco de recorte y sombra suave para cualquier imagen con transparencia."""

from __future__ import annotations

import math
from pathlib import Path

from PIL import Image, ImageChops, ImageDraw, ImageFilter


def load_image(path: Path, max_size: int) -> Image.Image:
    """Carga PNG/JPG/SVG como RGBA ajustado a un cuadrado de `max_size`."""
    if path.suffix.lower() == ".svg":
        import io

        import cairosvg

        png = cairosvg.svg2png(url=str(path), output_width=max_size)
        image = Image.open(io.BytesIO(png)).convert("RGBA")
    else:
        image = Image.open(path).convert("RGBA")
    scale = max_size / max(image.size)
    size = (max(1, round(image.width * scale)), max(1, round(image.height * scale)))
    return image.resize(size, Image.LANCZOS)


def dilate(alpha: Image.Image, radius: int) -> Image.Image:
    """Dilatación redondeada: superpone copias desplazadas en círculo."""
    result = alpha.copy()
    for r in (radius, radius * 0.6, radius * 0.3):
        steps = max(16, int(r * 3))
        for i in range(steps):
            angle = 2 * math.pi * i / steps
            shifted = Image.new("L", alpha.size, 0)
            shifted.paste(alpha, (round(r * math.cos(angle)), round(r * math.sin(angle))))
            result = ImageChops.lighter(result, shifted)
    return result


def add_sticker_border(
    image: Image.Image,
    border: int = 20,
    shadow_offset: int = 16,
    shadow_blur: int = 18,
    shadow_opacity: float = 0.30,
) -> Image.Image:
    """Devuelve la imagen con borde blanco grueso y sombra proyectada."""
    pad = border + shadow_offset + shadow_blur * 2
    canvas = Image.new("RGBA", (image.width + pad * 2, image.height + pad * 2), (0, 0, 0, 0))
    canvas.paste(image.convert("RGBA"), (pad, pad))
    outline = dilate(canvas.getchannel("A"), border)

    shadow_alpha = Image.new("L", canvas.size, 0)
    shadow_alpha.paste(outline, (0, shadow_offset))
    shadow_alpha = shadow_alpha.filter(ImageFilter.GaussianBlur(shadow_blur))
    shadow_alpha = shadow_alpha.point(lambda a: int(a * shadow_opacity))

    result = Image.new("RGBA", canvas.size, (20, 14, 40, 0))
    result.putalpha(shadow_alpha)
    white = Image.new("RGBA", canvas.size, (255, 255, 255, 0))
    white.putalpha(outline)
    result.alpha_composite(white)
    result.alpha_composite(canvas)
    return result


def placeholder(size: int, color: str) -> Image.Image:
    """Marcador visible cuando falta una ilustración."""
    image = Image.new("RGBA", (size, size), (0, 0, 0, 0))
    draw = ImageDraw.Draw(image)
    draw.ellipse((0, 0, size - 1, size - 1), fill=color)
    width = max(8, size // 14)
    box = (size * 0.33, size * 0.22, size * 0.67, size * 0.56)
    draw.arc(box, 180, 90, fill="white", width=width)
    draw.line((size * 0.5, size * 0.55, size * 0.5, size * 0.66), fill="white", width=width)
    draw.ellipse((size * 0.46, size * 0.72, size * 0.54, size * 0.80), fill="white")
    return image

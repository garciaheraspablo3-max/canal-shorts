"""Sprites de cada capa (fondo, badge, contador, título, subtítulos) y su colocación."""

from __future__ import annotations

import math

from PIL import Image, ImageDraw

from ..assets_gen.sticker import add_sticker_border
from ..schema import Brand, Palette
from .fonts import font
from .timeline import LayerState

WIDTH, HEIGHT = 1080, 1920
BG_MARGIN = 60


def _hex(color: str) -> tuple[int, int, int]:
    return tuple(int(color[i : i + 2], 16) for i in (1, 3, 5))


def _mix(a: tuple, b: tuple, t: float) -> tuple:
    return tuple(round(x + (y - x) * t) for x, y in zip(a, b, strict=True))


def background(brand: Brand) -> Image.Image:
    """Fondo algo mayor que el lienzo para poder hacer pan."""
    p = brand.palette
    width, height = WIDTH + BG_MARGIN * 2, HEIGHT + BG_MARGIN * 2
    top, bottom = _hex(p.bg_top), _hex(p.bg_bottom)
    column = Image.new("RGB", (1, height))
    for y in range(height):
        column.putpixel((0, y), _mix(top, bottom, y / (height - 1)))
    image = column.resize((width, height)).convert("RGBA")
    overlay = Image.new("RGBA", image.size, (0, 0, 0, 0))
    draw = ImageDraw.Draw(overlay)
    detail = _hex(p.bg_detail)

    if brand.background == "grid":
        for x in range(0, width, 72):
            draw.line((x, 0, x, height), fill=(*detail, 150), width=4 if x % 360 == 0 else 2)
        for y in range(0, height, 72):
            draw.line((0, y, width, y), fill=(*detail, 150), width=4 if y % 360 == 0 else 2)
    else:
        # Sol con franjas y olas, al estilo de una postal costera.
        cx, cy, r = width // 2, 900, 470
        draw.ellipse((cx - r, cy - r, cx + r, cy + r), fill=(*detail, 120))
        for i in range(7):
            y = cy + 80 + i * 56
            draw.rectangle((cx - r, y, cx + r, y + 8 + i * 4), fill=(0, 0, 0, 0))
        for i, base in enumerate((1560, 1680, 1800)):
            points = [
                (x, base + 26 * math.sin(x / 105 + i * 1.7)) for x in range(0, width + 20, 20)
            ]
            draw.polygon(
                [*points, (width, height), (0, height)], fill=(*_hex(p.secondary), 70 + i * 40)
            )
    image.alpha_composite(overlay)
    return image.convert("RGB")


def wrap_text(text: str, role: str, size: int, max_width: int) -> list[str]:
    face = font(role, size)
    lines: list[str] = []
    for word in text.split():
        candidate = f"{lines[-1]} {word}" if lines else word
        if lines and face.getlength(candidate) <= max_width:
            lines[-1] = candidate
        else:
            lines.append(word)
    return lines


def title_sprite(
    text: str, palette: Palette, max_width: int = 960, size: int = 104, max_lines: int = 3
) -> Image.Image:
    """Título gancho con contorno grueso y sombra; reduce el cuerpo hasta que cabe."""
    text = text.upper()
    while True:
        lines = wrap_text(text, "display", size, max_width - 40)
        widest = max(font("display", size).getlength(line) for line in lines)
        if (len(lines) <= max_lines and widest <= max_width - 40) or size <= 44:
            break
        size -= 6
    stroke = max(8, size // 9)
    line_height = int(size * 1.12)
    face = font("display", size)
    image = Image.new(
        "RGBA", (max_width + 40, line_height * len(lines) + stroke * 2 + 30), (0, 0, 0, 0)
    )
    draw = ImageDraw.Draw(image)
    for i, line in enumerate(lines):
        xy = (image.width / 2, stroke + i * line_height + line_height / 2)
        for offset, fill in ((10, palette.outline), (0, palette.text)):
            draw.text(
                (xy[0], xy[1] + offset),
                line,
                font=face,
                anchor="mm",
                fill=fill,
                stroke_width=stroke,
                stroke_fill=palette.outline,
            )
    return image


def pill_sprite(text: str, fill: str, color: str, size: int = 56) -> Image.Image:
    """Etiqueta redondeada con borde sticker (badge y contador)."""
    face = font("display", size)
    width = int(face.getlength(text)) + size * 2
    height = int(size * 1.75)
    image = Image.new("RGBA", (width, height), (0, 0, 0, 0))
    draw = ImageDraw.Draw(image)
    draw.rounded_rectangle((0, 0, width - 1, height - 1), radius=height // 2, fill=fill)
    draw.text((width / 2, height / 2), text, font=face, anchor="mm", fill=color)
    return add_sticker_border(image, border=10, shadow_offset=8, shadow_blur=8)


def subtitle_sprite(
    words: tuple[str, ...], active: int, palette: Palette, max_width: int = 900, size: int = 76
) -> Image.Image:
    """Bloque de subtítulos con la palabra activa resaltada."""
    words = tuple(w.upper() for w in words)
    while True:
        face = font("text", size)
        space = face.getlength(" ")
        lines: list[list[int]] = [[]]
        used = 0.0
        for i, word in enumerate(words):
            length = face.getlength(word)
            if lines[-1] and used + space + length > max_width:
                lines.append([])
                used = 0.0
            used += length + (space if lines[-1] else 0)
            lines[-1].append(i)
        if all(face.getlength(w) <= max_width for w in words) or size <= 40:
            break
        size -= 4
    stroke = size // 7
    line_height = int(size * 1.3)
    image = Image.new(
        "RGBA", (max_width + 60, line_height * len(lines) + stroke * 2 + 16), (0, 0, 0, 0)
    )
    draw = ImageDraw.Draw(image)
    for row, indexes in enumerate(lines):
        total = sum(face.getlength(words[i]) for i in indexes) + space * (len(indexes) - 1)
        x = (image.width - total) / 2
        y = stroke + row * line_height + line_height / 2
        for i in indexes:
            draw.text(
                (x, y),
                words[i],
                font=face,
                anchor="lm",
                fill=palette.accent if i == active else palette.text,
                stroke_width=stroke,
                stroke_fill=palette.outline,
            )
            x += face.getlength(words[i]) + space
    return image


def place(
    frame: Image.Image, sprite: Image.Image, center: tuple[float, float], state: LayerState
) -> None:
    """Compone `sprite` centrado con escala, rotación y opacidad (precisión subpíxel)."""
    if state.alpha <= 0.01 or state.scale <= 0.01:
        return
    cos, sin = math.cos(state.rotation), math.sin(state.rotation)
    w, h = sprite.width * state.scale, sprite.height * state.scale
    out_w = math.ceil(abs(w * cos) + abs(h * sin)) + 2
    out_h = math.ceil(abs(w * sin) + abs(h * cos)) + 2
    cx, cy = center[0] + state.dx, center[1] + state.dy
    left, top = math.floor(cx - out_w / 2), math.floor(cy - out_h / 2)
    # Matriz inversa: de píxel de salida a píxel del sprite original.
    a, b = cos / state.scale, sin / state.scale
    d, e = -sin / state.scale, cos / state.scale
    ox, oy = cx - left, cy - top
    c = sprite.width / 2 - a * ox - b * oy
    f = sprite.height / 2 - d * ox - e * oy
    layer = sprite.transform(
        (out_w, out_h), Image.Transform.AFFINE, (a, b, c, d, e, f), Image.Resampling.BICUBIC
    )
    if state.alpha < 1:
        layer.putalpha(layer.getchannel("A").point(lambda v: int(v * state.alpha)))
    frame.paste(layer, (left, top), layer)

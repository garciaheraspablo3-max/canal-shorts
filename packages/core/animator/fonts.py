"""Tipografías incluidas en el repo (licencia OFL, ver `fonts/`)."""

from __future__ import annotations

from functools import lru_cache
from pathlib import Path

from PIL import ImageFont

FONT_DIR = Path(__file__).parent / "fonts"
FILES = {"display": "LilitaOne-Regular.ttf", "text": "Montserrat-Black.ttf"}


@lru_cache(maxsize=64)
def font(role: str, size: int) -> ImageFont.FreeTypeFont:
    return ImageFont.truetype(str(FONT_DIR / FILES[role]), size)

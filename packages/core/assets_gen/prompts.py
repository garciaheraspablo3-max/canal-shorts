"""Construye prompts de ilustración coherentes con la marca de cada canal."""

from __future__ import annotations

from ..schema import Brand, Script

NEGATIVE = "text, letters, logos, trademarks, copyrighted characters, real people, photorealism"


def illustration_prompt(subject: str, brand: Brand) -> str:
    palette = brand.palette
    colors = ", ".join([palette.primary, palette.secondary, palette.accent])
    return (
        f"{subject}. Flat sticker-style illustration, {brand.illustration_style}. "
        f"Simple shapes, clean outlines, vibrant colors ({colors}), "
        f"single centered object, fully visible, transparent background. Avoid: {NEGATIVE}."
    )


def script_prompts(script: Script, brand: Brand) -> dict[str, str]:
    """Prompt por segmento, listo para pegar en un generador de imágenes."""
    return {
        s.id: illustration_prompt(s.illustration_prompt or s.heading or s.narration, brand)
        for s in script.segments
    }

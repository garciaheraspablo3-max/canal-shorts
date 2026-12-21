"""Construye prompts de ilustración coherentes con la marca de cada canal."""

from __future__ import annotations

from ..schema import Brand, Script

NEGATIVE = (
    "sin texto, sin letras, sin logotipos, sin marcas registradas, sin personajes con "
    "derechos de autor, sin personas reales, sin fotorrealismo"
)


def illustration_prompt(subject: str, brand: Brand) -> str:
    palette = brand.palette
    colors = ", ".join([palette.primary, palette.secondary, palette.accent])
    return (
        f"{subject}. Ilustración plana tipo sticker, {brand.illustration_style}. "
        f"Formas simples, contornos limpios, colores vibrantes ({colors}), "
        f"objeto centrado y completo, fondo transparente. Evitar: {NEGATIVE}."
    )


def script_prompts(script: Script, brand: Brand) -> dict[str, str]:
    """Prompt por segmento, listo para pegar en un generador de imágenes."""
    return {
        s.id: illustration_prompt(s.illustration_prompt or s.heading or s.narration, brand)
        for s in script.segments
    }

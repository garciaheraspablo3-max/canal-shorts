"""Revisión heurística del gancho (los primeros 2 segundos deciden la retención)."""

from __future__ import annotations

WEAK_OPENINGS = ("hola", "bienvenidos", "en este video", "en este vídeo", "hoy vamos", "qué tal")
MAX_HOOK_WORDS = 9


def review_hook(hook: str, first_narration: str) -> list[str]:
    """Devuelve avisos (no errores) sobre el gancho y la primera frase."""
    warnings = []
    if len(hook.split()) > MAX_HOOK_WORDS:
        warnings.append(f"el gancho tiene más de {MAX_HOOK_WORDS} palabras")
    opening = first_narration.lower().lstrip("¿¡ ")
    if opening.startswith(tuple(w.lstrip("¿¡") for w in WEAK_OPENINGS)):
        warnings.append("la narración empieza con un saludo o preámbulo; entra directo al dato")
    return warnings

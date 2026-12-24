"""Revisión heurística del gancho (los primeros 2 segundos deciden la retención)."""

from __future__ import annotations

WEAK_OPENINGS = ("hi ", "hey", "hello", "welcome", "in this video", "today we", "what's up")
MAX_HOOK_WORDS = 9


def review_hook(hook: str, first_narration: str) -> list[str]:
    """Devuelve avisos (no errores) sobre el gancho y la primera frase."""
    warnings = []
    if len(hook.split()) > MAX_HOOK_WORDS:
        warnings.append(f"el gancho tiene más de {MAX_HOOK_WORDS} palabras")
    opening = first_narration.lower().replace("’", "'").lstrip()
    if opening.startswith(WEAK_OPENINGS):
        warnings.append("la narración empieza con un saludo o preámbulo; entra directo al dato")
    return warnings

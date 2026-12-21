"""Curvas de animación. Todas reciben y devuelven el progreso normalizado."""

from __future__ import annotations


def clamp(x: float, low: float = 0.0, high: float = 1.0) -> float:
    return max(low, min(high, x))


def ease_out_back(x: float, overshoot: float = 1.70158) -> float:
    """Entrada con rebote: se pasa un poco de 1 y vuelve."""
    x = clamp(x) - 1
    return 1 + (overshoot + 1) * x**3 + overshoot * x**2


def ease_out_cubic(x: float) -> float:
    return 1 - (1 - clamp(x)) ** 3


def ease_in_cubic(x: float) -> float:
    return clamp(x) ** 3

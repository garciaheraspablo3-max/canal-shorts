"""Duración de segmentos y control de ritmo por canal."""

from __future__ import annotations

from ..schema import Pace, Script, Segment

MIN_SEGMENT_SECONDS = 1.8


def segment_duration(segment: Segment, pace: Pace) -> float:
    """Duración explícita, o la que marcan los tiempos por palabra, o una estimación."""
    if segment.duration is not None:
        return segment.duration
    if segment.word_timings:
        return segment.word_timings[-1].end + pace.segment_padding
    spoken = len(segment.narration.split()) / pace.words_per_second
    return max(MIN_SEGMENT_SECONDS, spoken + pace.segment_padding)


def plan_durations(script: Script, pace: Pace, total_override: float | None = None) -> list[float]:
    """Duraciones por segmento. `total_override` las ajusta a la duración de la locución."""
    durations = [segment_duration(s, pace) for s in script.segments]
    if total_override:
        factor = total_override / sum(durations)
        durations = [d * factor for d in durations]
    return durations


def pace_warnings(durations: list[float], pace: Pace) -> list[str]:
    total = sum(durations)
    if pace.min_seconds <= total <= pace.max_seconds:
        return []
    return [
        f"duración estimada {total:.1f} s fuera del rango del canal "
        f"({pace.min_seconds:.0f}-{pace.max_seconds:.0f} s)"
    ]

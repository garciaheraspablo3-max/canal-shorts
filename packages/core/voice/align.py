"""Tiempos por palabra: reparto por longitud fonética, anclado a las pausas del audio."""

from __future__ import annotations

from ..schema import WordTiming

PUNCTUATION = (".", "?", "!", ",", ":", ";", "…")
MAX_ANCHOR_DISTANCE = 0.9


def align_words(
    words: list[str],
    weights: list[int],
    speech: tuple[float, float],
    pauses: list[tuple[float, float]],
) -> list[WordTiming]:
    """`speech` es el tramo con voz; `pauses`, los silencios internos, en segundos."""
    if not words:
        return []
    start, end = speech
    total = sum(weights)
    # Cada ancla es (índice de palabra, fin de lo anterior, inicio de lo siguiente).
    anchors: list[tuple[int, float, float]] = [(0, start, start)]
    free = sorted(pauses)
    for i, word in enumerate(words[:-1]):
        if not word.endswith(PUNCTUATION):
            continue
        expected = start + (end - start) * sum(weights[: i + 1]) / total
        candidates = [p for p in free if abs(sum(p) / 2 - expected) <= MAX_ANCHOR_DISTANCE]
        if not candidates:
            continue
        pause = min(candidates, key=lambda p: abs(sum(p) / 2 - expected))
        free = [p for p in free if p[0] > pause[0]]
        anchors.append((i + 1, pause[0], pause[1]))
    anchors.append((len(words), end, end))

    timings = []
    for (first, _, begin), (stop, finish, _) in zip(anchors, anchors[1:], strict=False):
        cursor, span_weight = begin, sum(weights[first:stop])
        for i in range(first, stop):
            length = (finish - begin) * weights[i] / span_weight
            timings.append(WordTiming(word=words[i], start=cursor, end=cursor + length))
            cursor += length
    return timings

"""División de la narración en bloques cortos con tiempo por palabra."""

from __future__ import annotations

from dataclasses import dataclass

from ..schema import WordTiming

SENTENCE_END = (".", "?", "!", "…", ":", ";", ",")
LEAD_IN = 0.15


@dataclass(frozen=True)
class Chunk:
    start: float
    end: float
    words: tuple[WordTiming, ...]

    def active_index(self, t: float) -> int:
        """Índice de la palabra que suena en `t` (la última ya empezada)."""
        index = 0
        for i, word in enumerate(self.words):
            if word.start <= t:
                index = i
        return index


def estimate_word_timings(text: str, duration: float) -> list[WordTiming]:
    """Reparte la duración según la longitud de cada palabra (pausas en puntuación)."""
    words = text.split()
    if not words:
        return []
    weights = [len(w) + 2 + (3 if w.endswith(SENTENCE_END) else 0) for w in words]
    lead = min(LEAD_IN, duration * 0.1)
    usable = duration - 2 * lead
    timings, cursor = [], lead
    for word, weight in zip(words, weights, strict=True):
        span = usable * weight / sum(weights)
        timings.append(WordTiming(word=word, start=cursor, end=cursor + span))
        cursor += span
    return timings


def chunk_words(timings: list[WordTiming], max_words: int, max_chars: int = 18) -> list[Chunk]:
    """Agrupa palabras; corta por límite de palabras, de caracteres o por puntuación."""
    chunks: list[Chunk] = []
    current: list[WordTiming] = []

    def flush() -> None:
        if current:
            chunks.append(Chunk(current[0].start, current[-1].end, tuple(current)))
            current.clear()

    for timing in timings:
        if current and len(" ".join(w.word for w in [*current, timing])) > max_chars:
            flush()
        current.append(timing)
        if len(current) >= max_words or timing.word.endswith(SENTENCE_END):
            flush()
    flush()
    return chunks

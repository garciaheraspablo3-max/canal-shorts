"""Estado de cada capa en el tiempo: entrada con rebote, zoom/pan continuo y salida."""

from __future__ import annotations

import math
from dataclasses import dataclass

from ..schema import Pace, Script, Segment
from ..scripts.pacing import plan_durations
from ..scripts.subtitles import Chunk, chunk_words, estimate_word_timings
from .easing import clamp, ease_in_cubic, ease_out_back, ease_out_cubic

FPS = 30
ENTER_SECONDS = 0.45
EXIT_SECONDS = 0.25


@dataclass(frozen=True)
class LayerState:
    """Transformación respecto a la posición de reposo de la capa."""

    scale: float = 1.0
    dx: float = 0.0
    dy: float = 0.0
    rotation: float = 0.0
    alpha: float = 1.0


@dataclass(frozen=True)
class Scene:
    segment: Segment
    start: float
    duration: float
    chunks: tuple[Chunk, ...]
    counter: tuple[int, int] | None

    @property
    def end(self) -> float:
        return self.start + self.duration


@dataclass(frozen=True)
class Timeline:
    scenes: tuple[Scene, ...]

    @property
    def duration(self) -> float:
        return self.scenes[-1].end

    @property
    def frame_count(self) -> int:
        return round(self.duration * FPS)

    def scene_at(self, t: float) -> Scene:
        for scene in self.scenes:
            if t < scene.end:
                return scene
        return self.scenes[-1]


def build_timeline(
    script: Script, pace: Pace, subtitle_words: int, total_override: float | None = None
) -> Timeline:
    durations = plan_durations(script, pace, total_override)
    points = sum(s.kind == "point" for s in script.segments)
    scenes, start, index = [], 0.0, 0
    for segment, duration in zip(script.segments, durations, strict=True):
        counter = None
        if segment.kind == "point":
            index += 1
            counter = (index, points)
        timings = segment.word_timings or estimate_word_timings(segment.narration, duration)
        chunks = tuple(chunk_words(list(timings), subtitle_words))
        scenes.append(Scene(segment, start, duration, chunks, counter))
        start += duration
    return Timeline(tuple(scenes))


def animate(
    local: float,
    duration: float,
    delay: float = 0.0,
    zoom: float = 0.06,
    drift: float = 10.0,
    phase: float = 0.0,
    enter: bool = True,
    leave: bool = True,
) -> LayerState:
    """Estado de una capa en el segundo `local` de su escena."""
    since = local - delay
    if since < 0:
        return LayerState(alpha=0.0)

    scale, alpha, dy = 1.0, 1.0, 0.0
    if enter:
        progress = since / ENTER_SECONDS
        scale = 0.55 + 0.45 * ease_out_back(progress)
        alpha = ease_out_cubic(progress * 1.6)
        dy = 90 * (1 - ease_out_back(progress))

    scale *= 1 + zoom * clamp(local / duration)
    dx = drift * math.sin(local * 1.1 + phase)
    dy += drift * 0.6 * math.sin(local * 1.7 + phase)

    remaining = duration - local
    if leave and remaining < EXIT_SECONDS:
        out = ease_in_cubic(1 - remaining / EXIT_SECONDS)
        scale *= 1 - 0.18 * out
        dy -= 140 * out
        alpha *= 1 - out

    return LayerState(scale=scale, dx=dx, dy=dy, alpha=clamp(alpha))

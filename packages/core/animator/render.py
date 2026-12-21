"""Compone fotogramas y los envía a FFmpeg por tubería."""

from __future__ import annotations

import json
import logging
import math
import subprocess
import tempfile
from functools import lru_cache
from pathlib import Path

from PIL import Image

from ..assets_gen.sticker import add_sticker_border, load_image, placeholder
from ..schema import Brand, Script
from .layers import (
    BG_MARGIN,
    HEIGHT,
    WIDTH,
    background,
    pill_sprite,
    place,
    subtitle_sprite,
    title_sprite,
)
from .timeline import FPS, LayerState, Scene, Timeline, animate, build_timeline

log = logging.getLogger(__name__)

# Zonas seguras de Shorts: arriba la barra de la app, abajo el título y los botones.
BADGE_Y, COUNTER_Y = 230, 355
TITLE_Y = 545
ART_Y, ART_SIZE = 1085, 600
SUBTITLE_Y = 1490
ICON_SPOTS = ((185, 860), (895, 890), (880, 1320))
ICON_SIZE = 200


class MissingAsset(FileNotFoundError):
    pass


def resolve_asset(name: str, search_dirs: list[Path]) -> Path | None:
    for directory in search_dirs:
        candidate = (directory / name).resolve()
        if candidate.is_file() and candidate.is_relative_to(directory.resolve()):
            return candidate
    return None


def probe_duration(path: Path) -> float:
    out = subprocess.run(
        ["ffprobe", "-v", "error", "-show_entries", "format=duration", "-of", "json", str(path)],
        check=True,
        capture_output=True,
        text=True,
    ).stdout
    return float(json.loads(out)["format"]["duration"])


class Renderer:
    def __init__(
        self,
        script: Script,
        brand: Brand,
        search_dirs: list[Path],
        strict: bool = False,
        total_override: float | None = None,
    ) -> None:
        self.script, self.brand = script, brand
        self.search_dirs, self.strict = search_dirs, strict
        self.missing: list[str] = []
        self.timeline: Timeline = build_timeline(
            script, brand.pace, brand.subtitle_words, total_override
        )
        p = brand.palette
        self._background = background(brand)
        self._badge = pill_sprite(brand.badge, p.primary, "#ffffff")
        self._art = {s.segment.id: self._load_art(s) for s in self.timeline.scenes}
        self._icons = {
            s.segment.id: [self._sticker(name, ICON_SIZE, 12) for name in s.segment.icons]
            for s in self.timeline.scenes
        }
        self._titles = {
            s.segment.id: title_sprite(self._heading(s), p)
            for s in self.timeline.scenes
            if self._heading(s)
        }
        self._counters = {
            s.counter: pill_sprite(f"{s.counter[0]}/{s.counter[1]}", p.secondary, p.outline, 48)
            for s in self.timeline.scenes
            if s.counter and brand.show_counter
        }
        self._subtitle = lru_cache(maxsize=32)(lambda words, i: subtitle_sprite(words, i, p))

    def _heading(self, scene: Scene) -> str | None:
        if scene.segment.kind == "hook":
            return self.script.hook
        return scene.segment.heading

    def _sticker(self, name: str | None, size: int, border: int) -> Image.Image:
        path = resolve_asset(name, self.search_dirs) if name else None
        if path is None:
            if name:
                if self.strict:
                    raise MissingAsset(f"no se encuentra el asset {name!r}")
                log.warning("asset no encontrado, uso marcador: %s", name)
                self.missing.append(name)
            image = placeholder(size, self.brand.palette.secondary)
        else:
            image = load_image(path, size)
        return add_sticker_border(image, border=border)

    def _load_art(self, scene: Scene) -> Image.Image:
        return self._sticker(scene.segment.illustration, ART_SIZE, 22)

    def frame(self, t: float) -> Image.Image:
        scene = self.timeline.scene_at(t)
        local = t - scene.start
        first = scene is self.timeline.scenes[0]
        last = scene is self.timeline.scenes[-1]

        x = BG_MARGIN + round(BG_MARGIN * 0.8 * math.sin(t * 0.21))
        y = BG_MARGIN + round(BG_MARGIN * 0.8 * math.cos(t * 0.17))
        frame = self._background.crop((x, y, x + WIDTH, y + HEIGHT))

        # El primer fotograma ya muestra todo el gancho: sirve de miniatura.
        common = {"enter": not first, "leave": not last}
        art = animate(local, scene.duration, zoom=0.08, **common)
        place(frame, self._art[scene.segment.id], (WIDTH / 2, ART_Y), art)

        for i, icon in enumerate(self._icons[scene.segment.id]):
            state = animate(
                local,
                scene.duration,
                delay=0.18 + 0.12 * i,
                drift=14,
                phase=2.1 * (i + 1),
                leave=not last,
            )
            wobble = 0.10 * math.sin(local * 2.4 + i * 2)
            state = LayerState(state.scale, state.dx, state.dy, wobble, state.alpha)
            place(frame, icon, ICON_SPOTS[i], state)

        intro = animate(t, self.timeline.duration, zoom=0, drift=0, enter=False, leave=False)
        place(frame, self._badge, (WIDTH / 2, BADGE_Y), intro)
        if scene.counter in self._counters:
            state = animate(local, scene.duration, zoom=0, drift=0, leave=not last)
            place(frame, self._counters[scene.counter], (WIDTH / 2, COUNTER_Y), state)

        title = self._titles.get(scene.segment.id)
        if title is not None:
            state = animate(local, scene.duration, zoom=0.02, drift=4, **common)
            place(frame, title, (WIDTH / 2, TITLE_Y), state)

        chunk = next((c for c in reversed(scene.chunks) if c.start <= local), None)
        if chunk is None and first and scene.chunks:
            chunk = scene.chunks[0]
        if chunk:
            sprite = self._subtitle(tuple(w.word for w in chunk.words), chunk.active_index(local))
            pop = min(1.0, max(0.0, (local - chunk.start) / 0.12))
            place(frame, sprite, (WIDTH / 2, SUBTITLE_Y), LayerState(scale=0.92 + 0.08 * pop))
        return frame

    def save_stills(self, directory: Path) -> list[Path]:
        """Un PNG por escena (a mitad de escena) para revisar sin renderizar vídeo."""
        directory.mkdir(parents=True, exist_ok=True)
        paths = []
        for i, scene in enumerate(self.timeline.scenes):
            path = directory / f"{i:02d}-{scene.segment.id}.png"
            self.frame(scene.start + scene.duration * 0.6).save(path)
            paths.append(path)
        return paths

    def render(self, output: Path, audio: Path | None = None, max_seconds: float | None = None):
        output.parent.mkdir(parents=True, exist_ok=True)
        total = self.timeline.frame_count
        if max_seconds:
            total = min(total, round(max_seconds * FPS))
        partial = output.with_name(f".{output.stem}.partial.mp4")
        audio_input = (
            ["-i", str(audio)]
            if audio
            else ["-f", "lavfi", "-i", "anullsrc=channel_layout=stereo:sample_rate=48000"]
        )
        command = [
            "ffmpeg", "-y", "-loglevel", "error",
            "-f", "rawvideo", "-pix_fmt", "rgb24", "-s", f"{WIDTH}x{HEIGHT}", "-r", str(FPS),
            "-i", "-", *audio_input,
            "-map", "0:v", "-map", "1:a",
            "-c:v", "libx264", "-preset", "medium", "-crf", "19", "-pix_fmt", "yuv420p",
            "-c:a", "aac", "-b:a", "192k", "-af", "apad",
            "-t", f"{total / FPS:.3f}", "-movflags", "+faststart", str(partial),
        ]  # fmt: skip
        with tempfile.TemporaryFile() as errors:
            process = subprocess.Popen(command, stdin=subprocess.PIPE, stderr=errors)
            try:
                for index in range(total):
                    process.stdin.write(self.frame(index / FPS).tobytes())
                    if index % (FPS * 5) == 0:
                        log.info("fotograma %d/%d", index, total)
                process.stdin.close()
            except BrokenPipeError:
                pass
            except BaseException:
                process.kill()
                partial.unlink(missing_ok=True)
                raise
            if process.wait() != 0:
                errors.seek(0)
                partial.unlink(missing_ok=True)
                raise RuntimeError(f"ffmpeg falló: {errors.read().decode(errors='replace')}")
        partial.replace(output)
        return output

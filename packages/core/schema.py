"""Modelos y validación de guiones, marcas y canales."""

from __future__ import annotations

import json
from pathlib import Path, PurePosixPath
from typing import Literal

from pydantic import BaseModel, ConfigDict, Field, field_validator, model_validator

from . import REPO_ROOT

HEX_COLOR = r"^#[0-9a-fA-F]{6}$"
SLUG = r"^[a-z0-9]+(?:-[a-z0-9]+)*$"


class StrictModel(BaseModel):
    """Rechaza claves desconocidas para que los errores de tecleo no pasen en silencio."""

    model_config = ConfigDict(extra="forbid")


def _safe_relative(value: str) -> str:
    """Solo rutas relativas sin `..`: el guion no puede leer fuera de sus carpetas."""
    path = PurePosixPath(value.replace("\\", "/"))
    if not value or path.is_absolute() or ".." in path.parts or ":" in value:
        raise ValueError(f"ruta no permitida: {value!r}")
    return path.as_posix()


class WordTiming(StrictModel):
    """Tiempo de una palabra, en segundos desde el inicio de su segmento."""

    word: str = Field(min_length=1)
    start: float = Field(ge=0)
    end: float = Field(gt=0)

    @model_validator(mode="after")
    def _ordered(self) -> WordTiming:
        if self.end <= self.start:
            raise ValueError("end debe ser mayor que start")
        return self


class Segment(StrictModel):
    id: str = Field(pattern=SLUG)
    kind: Literal["hook", "point", "outro"]
    narration: str = Field(min_length=1)
    heading: str | None = Field(default=None, max_length=48)
    illustration: str | None = None
    illustration_prompt: str | None = None
    icons: list[str] = Field(default_factory=list, max_length=3)
    duration: float | None = Field(default=None, ge=1.0, le=20.0)
    word_timings: list[WordTiming] | None = None

    @field_validator("illustration")
    @classmethod
    def _check_illustration(cls, value: str | None) -> str | None:
        return None if value is None else _safe_relative(value)

    @field_validator("icons")
    @classmethod
    def _check_icons(cls, values: list[str]) -> list[str]:
        return [_safe_relative(v) for v in values]


class Source(StrictModel):
    claim: str = Field(min_length=1)
    url: str = Field(pattern=r"^https?://")


class Script(StrictModel):
    schema_version: Literal[1] = 1
    channel_id: str = Field(pattern=SLUG)
    slug: str = Field(pattern=SLUG)
    title: str = Field(min_length=5, max_length=100)
    hook: str = Field(min_length=5, max_length=60)
    hashtags: list[str] = Field(default_factory=list)
    sources: list[Source] = Field(min_length=1)
    voiceover: str | None = None
    segments: list[Segment] = Field(min_length=3, max_length=12)

    @field_validator("voiceover")
    @classmethod
    def _check_voiceover(cls, value: str | None) -> str | None:
        return None if value is None else _safe_relative(value)

    @model_validator(mode="after")
    def _structure(self) -> Script:
        if self.segments[0].kind != "hook":
            raise ValueError("el primer segmento debe ser de tipo 'hook'")
        ids = [s.id for s in self.segments]
        if len(ids) != len(set(ids)):
            raise ValueError("hay ids de segmento repetidos")
        return self


class Palette(StrictModel):
    bg_top: str = Field(pattern=HEX_COLOR)
    bg_bottom: str = Field(pattern=HEX_COLOR)
    bg_detail: str = Field(pattern=HEX_COLOR)
    primary: str = Field(pattern=HEX_COLOR)
    secondary: str = Field(pattern=HEX_COLOR)
    accent: str = Field(pattern=HEX_COLOR)
    text: str = Field(pattern=HEX_COLOR)
    outline: str = Field(pattern=HEX_COLOR)


class Pace(StrictModel):
    min_seconds: float = Field(gt=0)
    max_seconds: float = Field(gt=0, le=60)
    words_per_second: float = Field(ge=1.5, le=4.0)
    segment_padding: float = Field(ge=0, le=2)

    @model_validator(mode="after")
    def _range(self) -> Pace:
        if self.max_seconds <= self.min_seconds:
            raise ValueError("max_seconds debe ser mayor que min_seconds")
        return self


class Brand(StrictModel):
    channel_id: str = Field(pattern=SLUG)
    display_name: str
    badge: str = Field(min_length=1, max_length=24)
    show_counter: bool
    background: Literal["coast", "grid"]
    subtitle_words: int = Field(ge=1, le=5)
    palette: Palette
    pace: Pace
    illustration_style: str
    tts_voice: str = Field(default="am_michael", pattern=r"^[ab][fm]_[a-z]+$")
    tts_speed: float = Field(default=1.0, ge=0.7, le=1.4)


def load_json(path: Path | str) -> dict:
    with open(path, encoding="utf-8") as handle:
        return json.load(handle)


def load_channels() -> dict[str, dict]:
    return load_json(REPO_ROOT / "config" / "channels.json")["channels"]


def channel_dir(channel_id: str) -> Path:
    channels = load_channels()
    if channel_id not in channels:
        raise ValueError(f"canal desconocido: {channel_id!r} (hay: {', '.join(channels)})")
    return REPO_ROOT / channels[channel_id]["path"]


def load_brand(channel_id: str) -> Brand:
    brand = Brand.model_validate(load_json(channel_dir(channel_id) / "brand.json"))
    if brand.channel_id != channel_id:
        raise ValueError(f"brand.json declara {brand.channel_id!r}, se esperaba {channel_id!r}")
    return brand


def load_script(path: Path | str) -> Script:
    return Script.model_validate(load_json(path))

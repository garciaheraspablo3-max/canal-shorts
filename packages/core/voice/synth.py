"""Sintetiza la narración de un guion, segmento a segmento."""

from __future__ import annotations

import logging
import math
import wave
from pathlib import Path

import numpy as np

from ..animator.timeline import FPS
from ..schema import Brand, Script
from .align import align_words
from .models import ensure_model, ensure_voice

SAMPLE_RATE = 24000
LEAD = 0.12
FRAME = 480  # 20 ms
SILENCE_RMS = 0.01
MIN_PAUSE = 0.1
STYLE_SIZE = 256


def find_speech(audio: np.ndarray) -> tuple[tuple[int, int], list[tuple[float, float]]]:
    """Devuelve el tramo con voz (en muestras) y las pausas internas (en segundos)."""
    count = len(audio) // FRAME
    frames = audio[: count * FRAME].reshape(count, FRAME)
    loud = np.sqrt((frames**2).mean(axis=1)) >= SILENCE_RMS
    voiced = np.flatnonzero(loud)
    if not len(voiced):
        raise RuntimeError("la voz generada está en silencio")
    first, last = int(voiced[0]), int(voiced[-1])
    step = FRAME / SAMPLE_RATE
    pauses = [
        ((a + 1 - first) * step, (b - first) * step)
        for a, b in zip(voiced, voiced[1:], strict=False)
        if (b - a - 1) * step >= MIN_PAUSE
    ]
    return (first * FRAME, (last + 1) * FRAME), pauses


class Narrator:
    def __init__(self, voice: str, speed: float) -> None:
        import onnxruntime
        from kokoro_onnx.tokenizer import Tokenizer

        self._session = onnxruntime.InferenceSession(
            str(ensure_model()), providers=["CPUExecutionProvider"]
        )
        styles = np.fromfile(ensure_voice(voice), dtype=np.float32)
        self._styles = styles.reshape(-1, 1, STYLE_SIZE)
        self._tokenizer = Tokenizer()
        # Avisa de recuentos de palabras que aquí no se usan.
        logging.getLogger("phonemizer").setLevel(logging.ERROR)
        # Las voces que empiezan por "b" son británicas; el resto aquí, estadounidenses.
        self._lang = "en-gb" if voice.startswith("b") else "en-us"
        self._speed = speed

    def say(self, text: str) -> np.ndarray:
        tokens = self._tokenizer.tokenize(self._tokenizer.phonemize(text, self._lang))
        if len(tokens) >= len(self._styles):
            raise ValueError("segmento demasiado largo para la voz; divídelo en dos")
        inputs = {
            "input_ids": np.array([[0, *tokens, 0]], dtype=np.int64),
            "style": self._styles[len(tokens)],
            "speed": np.array([self._speed], dtype=np.float32),
        }
        return self._session.run(None, inputs)[0].squeeze()

    def weight(self, word: str) -> int:
        return max(1, len(self._tokenizer.phonemize(word, self._lang)))


def narrate(script: Script, brand: Brand, output: Path) -> Script:
    """Escribe la locución en `output` y devuelve el guion con tiempos reales."""
    narrator = Narrator(brand.tts_voice, brand.tts_speed)
    tracks, segments = [], []
    for segment in script.segments:
        audio = narrator.say(segment.narration)
        (begin, stop), pauses = find_speech(audio)
        voice = audio[begin:stop]
        length = len(voice) / SAMPLE_RATE
        # Duración en fotogramas enteros para que audio y vídeo no se desfasen.
        duration = math.ceil((LEAD + length + brand.pace.segment_padding) * FPS) / FPS
        words = segment.narration.split()
        timings = align_words(
            words,
            [narrator.weight(w) for w in words],
            (LEAD, LEAD + length),
            [(LEAD + a, LEAD + b) for a, b in pauses],
        )
        track = np.zeros(round(duration * SAMPLE_RATE), dtype=np.float32)
        offset = round(LEAD * SAMPLE_RATE)
        track[offset : offset + len(voice)] = voice
        tracks.append(track)
        segments.append(segment.model_copy(update={"duration": duration, "word_timings": timings}))

    samples = np.concatenate(tracks)
    samples *= 0.89 / max(float(np.abs(samples).max()), 1e-6)  # pico a -1 dBFS
    output.parent.mkdir(parents=True, exist_ok=True)
    with wave.open(str(output), "wb") as handle:
        handle.setnchannels(1)
        handle.setsampwidth(2)
        handle.setframerate(SAMPLE_RATE)
        handle.writeframes((samples * 32767).astype("<i2").tobytes())
    return script.model_copy(update={"segments": segments})

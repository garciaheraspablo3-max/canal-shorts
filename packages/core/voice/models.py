"""Descarga el modelo y las voces de Kokoro desde el registro de npm, con hash fijado.

- `kokoro-q8-shards`: redistribución del `model_quantized.onnx` de onnx-community. El hash
  del modelo unido coincide con el publicado en Hugging Face.
- `kokoro-js`: paquete oficial de Kokoro para JavaScript; de él salen las voces.
"""

from __future__ import annotations

import hashlib
import io
import logging
import os
import tarfile
import urllib.request
from pathlib import Path

log = logging.getLogger(__name__)

REGISTRY = "https://registry.npmjs.org"
MODEL_PACKAGE = (
    f"{REGISTRY}/kokoro-q8-shards/-/kokoro-q8-shards-1.0.0.tgz",
    "94b79d3f877a5f6d1f0b8b081fd2b7d2f4f33cefb1210400d2cf67431f8d57b8",
)
VOICES_PACKAGE = (
    f"{REGISTRY}/kokoro-js/-/kokoro-js-1.2.1.tgz",
    "1f0d0383ef0349af0bd9440d81dc12abbea3a5392eb645283eda876f537f5860",
)
MODEL_SHA256 = "fbae9257e1e05ffc727e951ef9b9c98418e6d79f1c9b6b13bd59f5c9028a1478"


def cache_dir() -> Path:
    default = Path.home() / ".cache" / "shorts-studio" / "kokoro"
    return Path(os.environ.get("KOKORO_CACHE_DIR") or default)


def _fetch(url: str, sha256: str) -> tarfile.TarFile:
    log.info("descargando %s", url.rsplit("/", 1)[-1])
    with urllib.request.urlopen(url, timeout=600) as response:
        data = response.read()
    if hashlib.sha256(data).hexdigest() != sha256:
        raise RuntimeError(f"hash inesperado en {url}; no se usa")
    return tarfile.open(fileobj=io.BytesIO(data), mode="r:gz")


def _write(path: Path, data: bytes) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    partial = path.with_name(path.name + ".partial")
    partial.write_bytes(data)
    partial.replace(path)


def ensure_model() -> Path:
    path = cache_dir() / "model_q8.onnx"
    if not path.is_file():
        with _fetch(*MODEL_PACKAGE) as tar:
            data = b"".join(
                tar.extractfile(f"package/kokoro-q8.part{i}.bin").read() for i in range(6)
            )
        if hashlib.sha256(data).hexdigest() != MODEL_SHA256:
            raise RuntimeError("el modelo unido no coincide con el hash esperado")
        _write(path, data)
    return path


def ensure_voice(name: str) -> Path:
    path = cache_dir() / "voices" / f"{name}.bin"
    if not path.is_file():
        with _fetch(*VOICES_PACKAGE) as tar:
            try:
                data = tar.extractfile(f"package/voices/{name}.bin").read()
            except KeyError:
                raise ValueError(f"voz desconocida: {name!r}") from None
        _write(path, data)
    return path

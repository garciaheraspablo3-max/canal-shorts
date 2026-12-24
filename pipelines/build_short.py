#!/usr/bin/env python3
"""Genera un Short a partir de un guion JSON.

Ejemplo:
  python pipelines/build_short.py --channel gta6-curiosidades \\
      --script channels/gta6-curiosidades/examples/sample_short.json --dry-run
"""

from __future__ import annotations

import argparse
import json
import logging
import sys
from datetime import UTC, datetime
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from packages.core.animator.render import (  # noqa: E402
    Renderer,
    probe_duration,
    resolve_asset,
)
from packages.core.assets_gen.prompts import script_prompts  # noqa: E402
from packages.core.drive_bridge.config import load_drive_config  # noqa: E402
from packages.core.drive_bridge.sync import DriveSync  # noqa: E402
from packages.core.schema import load_brand, load_script  # noqa: E402
from packages.core.scripts.hooks import review_hook  # noqa: E402
from packages.core.scripts.pacing import pace_warnings, plan_durations  # noqa: E402

log = logging.getLogger("build_short")


def parse_args(argv: list[str] | None = None) -> argparse.Namespace:
    parser = argparse.ArgumentParser(description="Genera un Short vertical 1080x1920.")
    parser.add_argument("--channel", required=True, help="id del canal")
    parser.add_argument("--script", required=True, type=Path, help="guion JSON")
    parser.add_argument("--dry-run", action="store_true", help="no toca Google Drive")
    parser.add_argument("--sync-drive", action="store_true", help="baja assets y sube el render")
    parser.add_argument("--plan-only", action="store_true", help="valida y planifica sin render")
    parser.add_argument("--stills", action="store_true", help="un PNG por escena, sin vídeo")
    parser.add_argument("--tts", action="store_true", help="genera la locución en inglés (gratis)")
    parser.add_argument("--strict", action="store_true", help="falla si falta un asset")
    parser.add_argument("--max-seconds", type=float, help="recorta el render (pruebas)")
    return parser.parse_args(argv)


def build(args: argparse.Namespace) -> None:
    brand = load_brand(args.channel)
    script = load_script(args.script)
    if script.channel_id != args.channel:
        raise ValueError(f"el guion es del canal {script.channel_id!r}, no {args.channel!r}")

    config = load_drive_config()
    workspace = config.channel_workspace(args.channel)
    sync = DriveSync.create(args.dry_run, config) if args.sync_drive else None
    if sync:
        sync.pull(args.channel)

    # Primero lo que venga de Drive; si no, lo que acompañe al guion.
    search = [workspace / "assets", args.script.resolve().parent]
    audio = None
    if args.tts:
        try:
            from packages.core.voice.synth import narrate

            audio = workspace / "audio" / f"{script.slug}-tts.wav"
            script = narrate(script, brand, audio)
        except ImportError as error:
            raise RuntimeError(f"--tts requiere requirements-tts.txt ({error})") from error
        log.info("locución generada: %s", audio)
    elif script.voiceover:
        audio = resolve_asset(script.voiceover, [workspace / "audio", args.script.resolve().parent])
        if audio is None:
            if args.strict:
                raise FileNotFoundError(f"no se encuentra la locución {script.voiceover!r}")
            log.warning("locución no encontrada, se genera en silencio: %s", script.voiceover)
    # La locución generada ya trae tiempos por segmento; una grabada escala las escenas.
    total = probe_duration(audio) if audio and not args.tts else None

    for warning in review_hook(script.hook, script.segments[0].narration):
        log.warning(warning)
    durations = plan_durations(script, brand.pace, total)
    for warning in pace_warnings(durations, brand.pace):
        log.warning(warning)
    log.info("%d escenas, %.1f s", len(durations), sum(durations))

    manifest = {
        "channel_id": args.channel,
        "slug": script.slug,
        "title": script.title,
        "hashtags": script.hashtags,
        "sources": [s.model_dump() for s in script.sources],
        "created_at": datetime.now(UTC).isoformat(timespec="seconds"),
        "duration_seconds": round(sum(durations), 2),
        "segments": [
            {"id": s.id, "seconds": round(d, 2)}
            for s, d in zip(script.segments, durations, strict=True)
        ],
        "illustration_prompts": script_prompts(script, brand),
        "render": None,
        "missing_assets": [],
    }

    if not args.plan_only:
        renderer = Renderer(script, brand, search, strict=args.strict, total_override=total)
        if args.stills:
            paths = renderer.save_stills(workspace / "renders" / f"{script.slug}-stills")
            log.info("%d imágenes en %s", len(paths), paths[0].parent)
        else:
            # Un render recortado lleva otro nombre para no pisar el completo.
            suffix = "-preview" if args.max_seconds else ""
            output = workspace / "renders" / f"{script.slug}{suffix}.mp4"
            renderer.render(output, audio=audio, max_seconds=args.max_seconds)
            manifest["render"] = output.name
            log.info("render: %s", output)
        manifest["missing_assets"] = sorted(set(renderer.missing))

    manifest_path = workspace / "manifests" / f"{script.slug}.json"
    manifest_path.parent.mkdir(parents=True, exist_ok=True)
    manifest_path.write_text(json.dumps(manifest, ensure_ascii=False, indent=2), encoding="utf-8")
    log.info("manifiesto: %s", manifest_path)

    if sync:
        count = sync.push(args.channel)
        log.info("Drive: %s", "simulado (dry-run)" if args.dry_run else f"{count} archivos subidos")


def main(argv: list[str] | None = None) -> int:
    logging.basicConfig(level=logging.INFO, format="%(levelname)s %(message)s")
    try:
        build(parse_args(argv))
    except (ValueError, OSError, RuntimeError) as error:
        log.error("%s", error)
        return 1
    return 0


if __name__ == "__main__":
    sys.exit(main())

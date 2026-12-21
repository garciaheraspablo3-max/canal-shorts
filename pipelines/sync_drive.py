#!/usr/bin/env python3
"""Sube o baja las carpetas de un canal.

Ejemplos:
  python pipelines/sync_drive.py pull --channel que-pasaria-si --dry-run
  python pipelines/sync_drive.py push --channel gta6-curiosidades --only renders
"""

from __future__ import annotations

import argparse
import logging
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from packages.core.drive_bridge.sync import DriveSync  # noqa: E402
from packages.core.schema import load_channels  # noqa: E402

log = logging.getLogger("sync_drive")


def main(argv: list[str] | None = None) -> int:
    logging.basicConfig(level=logging.INFO, format="%(levelname)s %(message)s")
    logging.getLogger("googleapiclient").setLevel(logging.ERROR)
    parser = argparse.ArgumentParser(description="Sincroniza un canal con Google Drive.")
    parser.add_argument("direction", choices=["pull", "push"])
    parser.add_argument("--channel", required=True, choices=list(load_channels()))
    parser.add_argument("--only", nargs="+", help="subcarpetas (assets audio renders manifests)")
    parser.add_argument("--dry-run", action="store_true", help="no toca Google Drive")
    args = parser.parse_args(argv)
    try:
        sync = DriveSync.create(args.dry_run)
        action = sync.pull if args.direction == "pull" else sync.push
        count = action(args.channel, args.only)
    except (ValueError, OSError, RuntimeError) as error:
        log.error("%s", error)
        return 1
    log.info("dry-run terminado" if args.dry_run else f"{count} archivos transferidos")
    return 0


if __name__ == "__main__":
    sys.exit(main())

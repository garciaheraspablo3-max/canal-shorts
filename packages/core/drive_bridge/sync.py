"""Sube y baja las carpetas de un canal. Nunca borra nada, ni en local ni en Drive."""

from __future__ import annotations

import hashlib
import logging
from pathlib import Path

from .auth import load_credentials
from .backends import (
    GOOGLE_APPS_PREFIX,
    Backend,
    DriveError,
    DryRunBackend,
    GoogleDriveBackend,
    RemoteFile,
)
from .config import DriveConfig, load_drive_config

log = logging.getLogger(__name__)


def md5_of(path: Path) -> str:
    digest = hashlib.md5(usedforsecurity=False)
    with open(path, "rb") as handle:
        for block in iter(lambda: handle.read(1 << 20), b""):
            digest.update(block)
    return digest.hexdigest()


def is_safe_name(name: str) -> bool:
    """Un nombre de Drive puede contener `/` o ser `..`: eso no se escribe en disco."""
    return name not in ("", ".", "..") and "/" not in name and "\\" not in name


class DriveSync:
    def __init__(self, config: DriveConfig, backend: Backend) -> None:
        self.config, self.backend = config, backend

    @classmethod
    def create(cls, dry_run: bool, config: DriveConfig | None = None) -> DriveSync:
        config = config or load_drive_config()
        if dry_run:
            return cls(config, DryRunBackend())
        return cls(config, GoogleDriveBackend(load_credentials(config.scopes)))

    def _child_folder(self, name: str, parent_id: str) -> str:
        matches = [
            f for f in self.backend.list_children(parent_id) if f.is_folder and f.name == name
        ]
        if matches:
            return matches[0].id
        return self.backend.create_folder(name, parent_id)

    def channel_folder(self, channel_id: str) -> str:
        direct = self.config.channel_folder_id(channel_id)
        if direct:
            return direct
        root = self.config.root_folder_id
        if not root:
            if not isinstance(self.backend, DryRunBackend):
                raise DriveError("define GOOGLE_DRIVE_FOLDER_ID (ver .env.example)")
            root = "RAIZ"
        # El ID puede ser la propia ShortsStudio o la carpeta que la contiene.
        if self.backend.folder_name(root) != self.config.root_folder_name:
            root = self._child_folder(self.config.root_folder_name, root)
        return self._child_folder(channel_id, root)

    def _check_kinds(self, kinds: list[str]) -> None:
        unknown = set(kinds) - set(self.config.subfolders)
        if unknown:
            raise DriveError(f"subcarpetas desconocidas: {', '.join(sorted(unknown))}")

    def push(self, channel_id: str, kinds: list[str] | None = None) -> int:
        kinds = list(kinds or self.config.push)
        self._check_kinds(kinds)
        parent = self.channel_folder(channel_id)
        local_root = self.config.channel_workspace(channel_id)
        uploaded = 0
        for kind in kinds:
            local = local_root / kind
            if local.is_dir():
                uploaded += self._push_dir(local, self._child_folder(kind, parent))
        return uploaded

    def _push_dir(self, local: Path, folder_id: str) -> int:
        remote = {f.name: f for f in self.backend.list_children(folder_id)}
        uploaded = 0
        for path in sorted(local.iterdir()):
            if path.name.startswith(".") or path.name.endswith(".partial") or path.is_symlink():
                continue
            existing: RemoteFile | None = remote.get(path.name)
            if path.is_dir():
                child = (
                    existing.id
                    if existing and existing.is_folder
                    else self.backend.create_folder(path.name, folder_id)
                )
                uploaded += self._push_dir(path, child)
            elif existing is None or existing.md5 != md5_of(path):
                self.backend.upload(path, folder_id, existing.id if existing else None)
                uploaded += 1
        return uploaded

    def pull(self, channel_id: str, kinds: list[str] | None = None) -> int:
        kinds = list(kinds or self.config.pull)
        self._check_kinds(kinds)
        parent = self.channel_folder(channel_id)
        local_root = self.config.channel_workspace(channel_id)
        downloaded = 0
        for kind in kinds:
            folder = self._child_folder(kind, parent)
            downloaded += self._pull_dir(folder, local_root / kind)
        return downloaded

    def _pull_dir(self, folder_id: str, local: Path) -> int:
        if isinstance(self.backend, DryRunBackend):
            log.info("[dry-run] descargaría el contenido de %s -> %s", folder_id, local)
            return 0
        local.mkdir(parents=True, exist_ok=True)
        downloaded = 0
        for item in self.backend.list_children(folder_id):
            if not is_safe_name(item.name):
                log.warning("nombre no permitido, se omite: %r", item.name)
                continue
            target = local / item.name
            if item.is_folder:
                downloaded += self._pull_dir(item.id, target)
            elif item.mime_type.startswith(GOOGLE_APPS_PREFIX):
                log.warning("documento de Google sin binario, se omite: %s", item.name)
            elif not target.is_file() or md5_of(target) != item.md5:
                self.backend.download(item.id, target)
                downloaded += 1
        return downloaded

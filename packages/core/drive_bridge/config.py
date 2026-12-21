"""Lee IDs de carpeta desde variables de entorno o `config/drive_sync.json`."""

from __future__ import annotations

import os
from dataclasses import dataclass, field
from pathlib import Path

from .. import REPO_ROOT
from ..schema import load_json


def load_dotenv(path: Path = REPO_ROOT / ".env") -> None:
    """Carga mínima de `.env`; no pisa variables ya definidas."""
    if not path.is_file():
        return
    for line in path.read_text(encoding="utf-8").splitlines():
        key, sep, value = line.strip().partition("=")
        if sep and not key.startswith("#") and value.strip():
            os.environ.setdefault(key.strip(), value.strip().strip("'\""))


@dataclass(frozen=True)
class DriveConfig:
    root_folder_name: str = "ShortsStudio"
    root_folder_id: str = ""
    channel_folder_ids: dict[str, str] = field(default_factory=dict)
    workspace_dir: Path = REPO_ROOT / "workspace"
    subfolders: tuple[str, ...] = ("assets", "audio", "renders", "manifests")
    pull: tuple[str, ...] = ("assets", "audio")
    push: tuple[str, ...] = ("renders", "manifests")
    scopes: tuple[str, ...] = ("https://www.googleapis.com/auth/drive",)

    def channel_folder_id(self, channel_id: str) -> str:
        env_name = "DRIVE_FOLDER_" + channel_id.upper().replace("-", "_")
        return os.environ.get(env_name) or self.channel_folder_ids.get(channel_id, "")

    def channel_workspace(self, channel_id: str) -> Path:
        return self.workspace_dir / channel_id


def load_drive_config(path: Path = REPO_ROOT / "config" / "drive_sync.json") -> DriveConfig:
    load_dotenv()
    data = load_json(path)
    env_name = data.get("root_folder_id_env", "GOOGLE_DRIVE_FOLDER_ID")
    return DriveConfig(
        root_folder_name=data.get("root_folder_name", "ShortsStudio"),
        root_folder_id=os.environ.get(env_name) or data.get("root_folder_id", ""),
        channel_folder_ids=data.get("channel_folder_ids", {}),
        workspace_dir=REPO_ROOT / data.get("workspace_dir", "workspace"),
        subfolders=tuple(data.get("subfolders", DriveConfig.subfolders)),
        pull=tuple(data.get("pull", DriveConfig.pull)),
        push=tuple(data.get("push", DriveConfig.push)),
        scopes=tuple(data.get("scopes", DriveConfig.scopes)),
    )

"""Backend real (API de Drive v3) y backend de simulación."""

from __future__ import annotations

import logging
import mimetypes
from dataclasses import dataclass
from pathlib import Path
from typing import Protocol

log = logging.getLogger(__name__)

FOLDER_MIME = "application/vnd.google-apps.folder"
GOOGLE_APPS_PREFIX = "application/vnd.google-apps."


class DriveError(RuntimeError):
    pass


@dataclass(frozen=True)
class RemoteFile:
    id: str
    name: str
    mime_type: str
    md5: str | None = None

    @property
    def is_folder(self) -> bool:
        return self.mime_type == FOLDER_MIME


class Backend(Protocol):
    def folder_name(self, folder_id: str) -> str: ...
    def list_children(self, folder_id: str) -> list[RemoteFile]: ...
    def create_folder(self, name: str, parent_id: str) -> str: ...
    def upload(self, path: Path, parent_id: str, existing_id: str | None) -> None: ...
    def download(self, file_id: str, destination: Path) -> None: ...


class DryRunBackend:
    """No importa librerías de Google ni usa la red: solo anota lo que haría."""

    def __init__(self) -> None:
        self.actions: list[str] = []

    def _note(self, message: str) -> None:
        self.actions.append(message)
        log.info("[dry-run] %s", message)

    def folder_name(self, folder_id: str) -> str:
        return ""

    def list_children(self, folder_id: str) -> list[RemoteFile]:
        return []

    def create_folder(self, name: str, parent_id: str) -> str:
        self._note(f"asegurar carpeta {parent_id}/{name}")
        return f"{parent_id}/{name}"

    def upload(self, path: Path, parent_id: str, existing_id: str | None) -> None:
        self._note(f"subir {path.name} -> {parent_id}")

    def download(self, file_id: str, destination: Path) -> None:
        self._note(f"descargar {file_id} -> {destination}")


class GoogleDriveBackend:
    def __init__(self, credentials) -> None:
        from googleapiclient.discovery import build

        self._service = build("drive", "v3", credentials=credentials, cache_discovery=False)

    def _execute(self, request):
        from googleapiclient.errors import HttpError

        try:
            return request.execute(num_retries=4)
        except HttpError as error:
            if "storageQuotaExceeded" in str(error):
                raise DriveError(
                    "Drive rechazó la subida por cuota. Las cuentas de servicio no tienen "
                    "almacenamiento propio: usa una unidad compartida o las variables "
                    "GOOGLE_OAUTH_* (ver README)."
                ) from error
            raise DriveError(f"error de la API de Drive: {error.status_code} {error.reason}") from (
                error
            )

    def folder_name(self, folder_id: str) -> str:
        request = self._service.files().get(fileId=folder_id, fields="name", supportsAllDrives=True)
        return self._execute(request)["name"]

    def list_children(self, folder_id: str) -> list[RemoteFile]:
        escaped = folder_id.replace("\\", "\\\\").replace("'", "\\'")
        files, token = [], None
        while True:
            response = self._execute(
                self._service.files().list(
                    q=f"'{escaped}' in parents and trashed = false",
                    fields="nextPageToken, files(id, name, mimeType, md5Checksum)",
                    pageSize=1000,
                    pageToken=token,
                    supportsAllDrives=True,
                    includeItemsFromAllDrives=True,
                )
            )
            files += [
                RemoteFile(f["id"], f["name"], f["mimeType"], f.get("md5Checksum"))
                for f in response.get("files", [])
            ]
            token = response.get("nextPageToken")
            if not token:
                return files

    def create_folder(self, name: str, parent_id: str) -> str:
        body = {"name": name, "mimeType": FOLDER_MIME, "parents": [parent_id]}
        request = self._service.files().create(body=body, fields="id", supportsAllDrives=True)
        return self._execute(request)["id"]

    def upload(self, path: Path, parent_id: str, existing_id: str | None) -> None:
        from googleapiclient.http import MediaFileUpload

        mime = mimetypes.guess_type(path.name)[0] or "application/octet-stream"
        media = MediaFileUpload(str(path), mimetype=mime, resumable=True)
        if existing_id:
            request = self._service.files().update(
                fileId=existing_id, media_body=media, supportsAllDrives=True
            )
        else:
            request = self._service.files().create(
                body={"name": path.name, "parents": [parent_id]},
                media_body=media,
                fields="id",
                supportsAllDrives=True,
            )
        self._execute(request)

    def download(self, file_id: str, destination: Path) -> None:
        from googleapiclient.http import MediaIoBaseDownload

        destination.parent.mkdir(parents=True, exist_ok=True)
        partial = destination.with_name(destination.name + ".partial")
        request = self._service.files().get_media(fileId=file_id, supportsAllDrives=True)
        try:
            with open(partial, "wb") as handle:
                downloader = MediaIoBaseDownload(handle, request)
                done = False
                while not done:
                    _, done = downloader.next_chunk(num_retries=4)
            partial.replace(destination)
        finally:
            partial.unlink(missing_ok=True)

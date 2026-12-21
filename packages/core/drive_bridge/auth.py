"""Credenciales de Drive desde variables de entorno. Nunca desde archivos del repo."""

from __future__ import annotations

import json
import os
from pathlib import Path


class DriveAuthError(RuntimeError):
    pass


def load_credentials(scopes: tuple[str, ...]):
    """OAuth de usuario si está configurado; si no, cuenta de servicio."""
    oauth = [
        os.environ.get(f"GOOGLE_OAUTH_{name}")
        for name in ("CLIENT_ID", "CLIENT_SECRET", "REFRESH_TOKEN")
    ]
    if all(oauth):
        from google.oauth2.credentials import Credentials

        return Credentials(
            token=None,
            client_id=oauth[0],
            client_secret=oauth[1],
            refresh_token=oauth[2],
            token_uri="https://oauth2.googleapis.com/token",
        )

    raw = os.environ.get("GOOGLE_SERVICE_ACCOUNT_JSON", "").strip()
    if not raw:
        raise DriveAuthError(
            "faltan credenciales: define GOOGLE_SERVICE_ACCOUNT_JSON o las tres "
            "variables GOOGLE_OAUTH_* (ver .env.example)"
        )
    try:
        text = raw if raw.startswith("{") else Path(raw).read_text(encoding="utf-8")
        info = json.loads(text)
    except (OSError, json.JSONDecodeError):
        # Sin encadenar la excepción: podría arrastrar el secreto a los logs.
        raise DriveAuthError("GOOGLE_SERVICE_ACCOUNT_JSON no es un JSON válido") from None

    from google.oauth2 import service_account

    return service_account.Credentials.from_service_account_info(info, scopes=list(scopes))

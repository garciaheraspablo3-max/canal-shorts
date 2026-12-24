# shorts-channels-studio

Monorepo Python que genera YouTube Shorts (1080x1920, 30 fps) para dos canales con un motor común.

## Comandos
- Tests: `python -m pytest -q`
- Lint: `ruff check --line-length 100 --select E,F,I,UP,B .` y `ruff format --line-length 100 .`
- Revisar un guion sin vídeo:
  `python pipelines/build_short.py --channel <id> --script <ruta> --dry-run --stills --strict`
- Render: igual, sin `--stills`. Salida en `workspace/<id>/renders/`.

## Reglas
- El contenido de los canales (guiones, textos en pantalla, prompts) va en inglés estadounidense.
  La documentación y los mensajes de la CLI van en español. Los ids de canal no cambian.
- Nunca commitear vídeos, audio, `.env`, `credentials.json` ni `token.json`. Van en Drive.
- No imprimir ni registrar el contenido de credenciales.
- Drive: usa `--dry-run` salvo que la persona pida tocar Drive. La sincronización no borra nada.
- El motor (`packages/core`) no conoce canales concretos: lo específico va en `brand.json`.
- Cada dato de un guion lleva fuente real en `sources`. No inventar URLs, cifras ni mecánicas.
- Ilustraciones originales: nada de personajes, logos ni arte de Rockstar.
- Para revisar cambios visuales, genera `--stills` en los dos canales y míralos.

## Mapa
- `schema.py`: formato de guion y marca. Cambiarlo obliga a actualizar `script_system.md`.
- `animator/timeline.py`: tiempos y movimiento. `animator/render.py`: posiciones y FFmpeg.

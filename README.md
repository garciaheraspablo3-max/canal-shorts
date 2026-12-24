# shorts-channels-studio

Producción de YouTube Shorts verticales (1080x1920, 9:16, 30 fps) para dos canales con un
motor de animación por capas compartido y estética de ilustración plana tipo sticker.

El contenido de ambos canales (guiones, textos en pantalla y prompts) está **en inglés**.

| Canal | Identidad | Ritmo |
| --- | --- | --- |
| `gta6-curiosidades` | Costa pastel, badge `DID YOU KNOW...?`, contador `1/5` | 30-40 s |
| `que-pasaria-si` | Editorial con cuadrícula, badge `WHAT IF...?` | 40-55 s |

## Instalación

Requiere Python 3.11+, FFmpeg y libcairo (para SVG).

```bash
sudo apt-get install -y ffmpeg libcairo2      # macOS: brew install ffmpeg cairo
python -m venv .venv && source .venv/bin/activate
pip install -r requirements.txt
```

## Primer Short

```bash
python pipelines/build_short.py --channel gta6-curiosidades \
  --script channels/gta6-curiosidades/examples/sample_short.json --dry-run
```

El vídeo sale en `workspace/<canal>/renders/` y el manifiesto (duraciones, fuentes, hashtags
y prompts de ilustración) en `workspace/<canal>/manifests/`.

| Opción | Efecto |
| --- | --- |
| `--dry-run` | No toca Drive (el render local sí se hace) |
| `--sync-drive` | Baja `assets` y `audio`, y sube `renders` y `manifests` |
| `--plan-only` | Valida el guion y calcula tiempos, sin imágenes |
| `--stills` | Un PNG por escena, para revisar el diseño en segundos |
| `--strict` | Falla si falta un asset (recomendado antes de publicar) |
| `--max-seconds 5` | Render corto de prueba (`-preview.mp4`) |

## Flujo de trabajo

1. Genera el guion dando a Claude el archivo `channels/<canal>/prompts/script_system.md`
   y el tema. **Comprueba las fuentes antes de publicar.**
2. Crea las ilustraciones con los prompts del manifiesto (`--plan-only`). El motor añade el
   borde blanco y la sombra: entrégalas en PNG transparente o SVG.
3. Súbelas a Drive en `ShortsStudio/<canal>/assets/`, respetando las rutas del guion.
4. Graba o genera la locución, déjala en `ShortsStudio/<canal>/audio/` y pon su nombre en
   `"voiceover"`. Sin locución el vídeo sale en silencio.
5. Renderiza, revisa el vídeo y súbelo a YouTube.

### Voz gratuita (`--tts`)
Genera la locución en inglés en tu propio equipo con [Kokoro](https://huggingface.co/hexgrad/Kokoro-82M)
(licencia Apache 2.0, permite uso comercial). Sin cuenta, clave ni créditos.

```bash
pip install -r requirements-tts.txt
python pipelines/build_short.py --channel que-pasaria-si \
  --script channels/que-pasaria-si/examples/sample_short.json --tts --dry-run
```

La primera vez descarga unos 110 MB (modelo y voz) a `~/.cache/shorts-studio/`. La voz y la
velocidad de cada canal están en `brand.json` (`tts_voice`, `tts_speed`): por ejemplo
`am_michael`, `am_puck`, `af_heart` o `af_bella`. Los subtítulos se sincronizan con el audio
generado, de forma aproximada dentro de cada frase.

### Locución y subtítulos
Sin `word_timings`, los subtítulos se **estiman** por longitud de palabra y, si hay
locución, las escenas se escalan a su duración. Para una sincronía exacta añade en cada
segmento `word_timings: [{"word", "start", "end"}]` (segundos desde el inicio del segmento),
obtenidos de tu herramienta de voz o de transcripción.

## Google Drive

Estructura espejo: `ShortsStudio/<channel_id>/{assets,audio,renders,manifests}`, igual que
`workspace/<channel_id>/` en local. Las subcarpetas se crean solas. Nunca se borra nada.

```bash
python pipelines/sync_drive.py pull --channel que-pasaria-si --dry-run
python pipelines/sync_drive.py push --channel que-pasaria-si
```

Variables (ver `.env.example`; también valen como secretos de GitHub Actions o del entorno):

- `GOOGLE_DRIVE_FOLDER_ID`: la carpeta `ShortsStudio` o la que la contiene.
- `GOOGLE_SERVICE_ACCOUNT_JSON`: credencial de cuenta de servicio.

**Cuenta de servicio:** comparte la carpeta con su correo (`client_email`) como editor.
Las cuentas de servicio no tienen almacenamiento propio, así que subir a una carpeta de
"Mi unidad" falla por cuota. Para subir, usa una **unidad compartida** (Google Workspace) o,
con una cuenta personal, define `GOOGLE_OAUTH_CLIENT_ID`, `GOOGLE_OAUTH_CLIENT_SECRET` y
`GOOGLE_OAUTH_REFRESH_TOKEN` (tienen prioridad). Los IDs por canal se pueden fijar en
`config/drive_sync.json` o en `DRIVE_FOLDER_<CANAL>`.

La CI no recibe credenciales: solo ejecuta lint y tests.

## Añadir un canal

Crea `channels/<id>/` con `brand.json`, `prompts/` y `examples/`, y regístralo en
`config/channels.json` y `config/drive_sync.json`.

## Avisos

- `gta6-curiosidades` es un canal de fans, sin afiliación con Rockstar Games. No uses sus
  logos, personajes ni arte oficial en las ilustraciones.
- Tipografías Lilita One y Montserrat, bajo licencia OFL (`packages/core/animator/fonts/`).

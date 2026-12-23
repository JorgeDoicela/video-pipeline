# Referencia: Integración Opcional ArtCraft (`integrations/artcraft/`)

Leer este documento cuando el proyecto requiera audio DAW avanzado (SoundCraft), VFX/motion graphics con canal alfa fuera de CSS/GSAP (EffectCraft), retoque/portadas PSD (PhotoCraft) o servidores MCP locales de la suite ArtCraft.

---

## 1. Reglas de Operación y Resiliencia
* **Opcional y multiplataforma:** El motor principal funciona sin ArtCraft. Los binarios se resuelven automáticamente en Windows, Linux y macOS (`ENV_VAR` -> `PATH` -> rutas estándar de instalación).
* **Auditoría previa tras actualizar ArtCraft:** Antes de producir si actualizaste las apps, ejecutar `video-pipeline artcraft probe --json` para detectar cualquier cambio de contrato (*drift*) en comandos o plugins.
* **Caché SHA-256 versionado:** Todas las salidas se cachean en `<output_dir>/.artcraft_cache.json` incluyendo la versión real del binario (`cli_version`), invalidándose automáticamente al actualizar la app. Usar `-f`/`--force` para regenerar.
* **MCP con mínimo privilegio:** Generar siempre la configuración MCP con `video-pipeline artcraft mcp-config -p <slug>` para acotar `--automation-read-root` y `--automation-write-root` al proyecto activo.

## 2. Comandos Principales
```bash
# Diagnóstico, prueba de contrato y generación de config MCP acotada
uv run --no-sync video-pipeline artcraft doctor --json
uv run --no-sync video-pipeline artcraft probe --json
uv run --no-sync video-pipeline artcraft mcp-config -p <slug> --write mcp.json
uv run --no-sync video-pipeline artcraft mcp-config --mode unified

# SoundCraft: inspección, conversión y cadenas DAW (voice_polish, master_broadcast) + comandos arbitrarios
uv run --no-sync video-pipeline artcraft sound -i voz.wav --info
uv run --no-sync video-pipeline artcraft sound -i voz.wav -o voz_pro.wav --preset voice_polish --json
uv run --no-sync video-pipeline artcraft sound -i voz.wav -o out.wav --preset convert --normalize --rate 48000
uv run --no-sync video-pipeline artcraft sound -i voz.wav -o custom.wav --cmd 'mix.insert={"slot":0,"plugin":"saturator"}'

# EffectCraft: render headless WebM VP9 / ProRes 4444 con canal alfa o frame transparente
uv run --no-sync video-pipeline artcraft effect --template intro.ectemplate --values datos.json -o overlay.webm --channels rgba --quality best
uv run --no-sync video-pipeline artcraft effect --project escena.ecproj -o vfx.mov --format prores --channels rgba
uv run --no-sync video-pipeline artcraft effect --demo --frame-only --channels rgba -o preview.png

# PhotoCraft: inspección PSD, retoque de portadas (thumbnail_pop, editorial_clean, sharpen_crisp) + comandos arbitrarios
uv run --no-sync video-pipeline artcraft photo -i portada.psd --info
uv run --no-sync video-pipeline artcraft photo -i portada.png -o portada.webp --preset thumbnail_pop --quality 92
uv run --no-sync video-pipeline artcraft photo -i foto.png -o out.png --commands-file filtros.jsonl
```

## 3. Integración con el Storyboard
* **Clips VFX con alfa de EffectCraft:** depositar el `.webm` (VP9 `rgba`) en `projects/<slug>/assets/videos/` y montarlo mediante el componente `video_clip`.
* **Audio procesado por SoundCraft:** usar el `.wav` resultante como pista de entrada en `produce -i` o como pista declarada en `audio_mix.json`.
* **Portadas y cutouts de PhotoCraft:** usar las salidas `.png`/`.webp` en `image_cutout`, `subject_depth` o como portada final tras `video-pipeline thumbnail`.

## 4. Frontera Arquitectónica (Cero Bloat de CLI)
Para mantener `video-pipeline` escalable a cualquier formato sin multiplicar subcomandos ni flags ad-hoc por cada filtro:
* **Looks repetibles de canal (talking-head, B/N, viñeta, grano):** resolver de forma declarativa en el núcleo — `color_grade` y `lut` (`.cube`) en `profiles/*.json`, `postfx` (`vignette`, `grain`, `dof`, `bloom`) en `storyboard.json` o perfil, y `look` por escena en `video_clip` (`bw`, `bw_noir`, `cinema_warm`, `cinema_cool`, `muted`).
* **Edición artística puntual o grading 32-bit complejo:** delegar a **FilmCraft**, **EffectCraft**, **PhotoCraft**, **SoundCraft**, **VectorCraft** o **AniCraft** vía servidor MCP (`video-pipeline artcraft mcp-config -p <slug>`) o plantillas reutilizables (`.ectemplate`), exportando el resultado (`.cube`, `.webm` alfa, `.wav`, `.svg`, `.png`) hacia el proyecto activo.
* **Regla de ingeniería:** no crear nuevos subcomandos o flags de efectos en el CLI para tareas artísticas variables que MCP o configuración declarativa ya cubren de forma limpia.

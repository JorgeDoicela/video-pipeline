# 02.2 — Integración Opcional con la Suite Local ArtCraft (CLI + MCP)

Este documento especifica la arquitectura, el contrato CLI, la resiliencia ante actualizaciones frecuentes, el modelo de seguridad MCP y la compatibilidad multiplataforma (Windows, Linux y macOS) del paquete opcional [`src/video_pipeline/integrations/artcraft/`](../../src/video_pipeline/integrations/artcraft/__init__.py).

---

## 1. Principios de Diseño y Fronteras

1. **Opcional y desacoplada:** El núcleo determinista de `video_pipeline` (`faster-whisper`, `FFmpeg`, `HyperFrames`, `GSAP`, `Three.js`) no depende de ArtCraft. Si ninguna aplicación ArtCraft está instalada, el pipeline principal y toda la suite de pruebas operan sin degradación.
2. **Sin parches ni reemplazo del núcleo:** Las aplicaciones de ArtCraft se encuentran en fase pre-1.0 con actualizaciones frecuentes. Se integran como proveedores externos de assets/procesamiento (audio DAW, VFX con canal alfa, edición PSD/imagen) y servidores MCP acotados, manteniendo la composición final bajo control determinista de HyperFrames.
3. **Escalabilidad sin inflar el CLI:** Los looks repetibles de canal (gradación base o B/N vía LUT `.cube`, viñeta/óptica vía `postfx` y tratamiento por escena vía `video_clip.look`) viven en configuración declarativa (`profiles/*.json` y `storyboard.json`). La edición artística puntual en **FilmCraft**, **EffectCraft**, **VectorCraft** o **AniCraft** se delega vía MCP (`artcraft mcp-config`) o plantillas `.ectemplate`, evitando multiplicar subcomandos y flags ad-hoc por cada efecto.
4. **Resiliencia ante actualizaciones frecuentes:**
   * **Invalidación automática de caché por versión:** cada adaptador incluye la versión real del binario (`cli_version`, cacheada por `(ruta, mtime_ns)`) dentro del hash SHA-256 del contrato. Al actualizar una aplicación en disco, el caché se invalida de forma automática.
   * **Detección de deriva de contrato (*drift detection*):** `artcraft probe` verifica que los comandos y plugins requeridos por los presets (`expander_gate`, `eq_7band`, `de_esser`, `compressor`, `maximizer`, `image.adjustments.vibrance`, `filter.sharpen.smartSharpen`, etc.) siguen existiendo en la versión instalada.
   * **Vía de escape genérica:** `artcraft sound` y `artcraft photo` admiten comandos arbitrarios de motor vía `--cmd ID=JSON` y `--commands-file <archivo.json|.jsonl>` para aprovechar capacidades nuevas sin modificar el código Python.

```mermaid
flowchart LR
    CLI["video_pipeline artcraft"] --> DISC["discovery.py (Windows / Linux / macOS)"]
    CLI --> DOC["doctor.py + runner.py (Probe + Drift Check)"]
    CLI --> MCP["mcp_config.py (Roots acotados)"]
    CLI --> AD["soundcraft.py / effectcraft.py / photocraft.py"]
    AD --> CACHE["cache.py (SHA-256 + cli_version + atomic replace)"]
    AD --> BIN["Binarios locales ArtCraft (*-cli)"]
    BIN --> OUT["WAV / WebM alfa / ProRes 4444 / PNG / WebP"]
```

---

## 2. Descubrimiento Multiplataforma (Windows, Linux y macOS)

La resolución en [`discovery.py`](../../src/video_pipeline/integrations/artcraft/discovery.py) sigue estrictamente este orden de prioridad:

1. **Variable de entorno explícita** (definida en sesión o `.env`).
2. **Búsqueda en `PATH`** (`shutil.which`).
3. **Rutas estándar por sistema operativo** (validando `os.X_OK` en Linux y macOS):
   * **Windows (`win32`):** `%PROGRAMFILES%\ArtCraft\<App>\*.exe`, `%LOCALAPPDATA%\Programs\ArtCraft\<App>\*.exe`, `%LOCALAPPDATA%\ArtCraft\<App>\*.exe` y `%LOCALAPPDATA%\Programs\ArtCraft\Launcher\craft-ai-mcp.exe`.
   * **macOS (`darwin`):** `/Applications/<App>.app/Contents/MacOS/`, `/Applications/ArtCraft/<App>.app/Contents/MacOS/`, `~/Applications/<App>.app/Contents/MacOS/`, `/opt/homebrew/bin` y `/usr/local/bin`.
   * **Linux (`linux`):** `$XDG_BIN_HOME`, `$XDG_DATA_HOME/artcraft`, `~/.local/bin`, `~/.local/share/artcraft`, `~/Applications`, `/usr/local/bin`, `/usr/bin` y `/opt/artcraft`.

### Variables de Entorno Opcionales

| Variable | Aplicación | Binario CLI | Uso principal en `video_pipeline` |
| :--- | :--- | :--- | :--- |
| `EFFECTCRAFT_BIN` | EffectCraft | `effectcraft-cli` | Renders VFX WebM VP9 / ProRes 4444 con canal alfa y frames transparentes |
| `PHOTOCRAFT_BIN` | PhotoCraft | `photocraft-cli` | Portadas multicapa (PSD/`.pcraft`), retoque no destructivo y conversión |
| `SOUNDCRAFT_BIN` | SoundCraft | `soundcraft-cli` | Cadena DAW de voz (`voice_polish`), mastering (`master_broadcast`) y normalización |
| `VECTORCRAFT_BIN` | VectorCraft | `vectorcraft-cli` | Generación de iconos y trazos SVG limpios para `assets/icons/` y `svg_draw` |
| `FILMCRAFT_BIN` | FilmCraft | `filmcraft-cli` | Destino NLE local para `export-nle` (`FCPXML`) y etalonaje |
| `ANICRAFT_BIN` | AniCraft | `anicraft-cli` | Clips animados vectoriales 2D (`WebM`, `Lottie`, secuencias `SVG`) |
| `ARTCRAFT_MCP_BIN` | ArtCraft Launcher | `craft-ai-mcp` | Router MCP unificado del Launcher (`--stdio`) |

---

## 3. Referencia de Subcomandos CLI (`video_pipeline artcraft`)

Todos los subcomandos soportan `--json` (local o global) para consumo automatizado por agentes.

| Subcomando | Propósito | Ejemplo |
| :--- | :--- | :--- |
| `doctor` | Verifica binarios detectados, versiones reales y `craft-ai-mcp` | `uv run --no-sync video_pipeline artcraft doctor` |
| `list` | Lista el catálogo soportado y su rol en el pipeline | `uv run --no-sync video_pipeline artcraft list --json` |
| `probe` | Ejecuta prueba de humo y validación de contrato (*drift check*) | `uv run --no-sync video_pipeline artcraft probe` |
| `mcp-config` | Genera JSON `mcpServers` con roots de seguridad acotados | `uv run --no-sync video_pipeline artcraft mcp-config -p <slug>` |
| `sound` | Inspección, conversión o bounce DAW con SoundCraft | `uv run --no-sync video_pipeline artcraft sound -i voz.wav -o voz_pro.wav --preset voice_polish` |
| `effect` | Render headless de `.ecproj`, `.ectemplate` o `--demo` | `uv run --no-sync video_pipeline artcraft effect --template t.ectemplate --values v.json -o out.webm --channels rgba` |
| `photo` | Inspección, conversión o retoque headless con PhotoCraft | `uv run --no-sync video_pipeline artcraft photo -i in.png -o out.webp --preset thumbnail_pop --quality 90` |

---

## 4. Seguridad MCP y Caché Determinista

> [!IMPORTANT]
> Los servidores MCP generados en modo `apps` nunca exponen la raíz del disco. `mcp_config.py` restringe `--automation-read-root` a `assets/` y el proyecto/workspace activo, y `--automation-write-root` únicamente al proyecto o carpeta `projects/` activa, bloqueando cualquier intento de *path traversal* (`..`).

* **Diferencia real de flags por binario:** `effectcraft-cli` y `photocraft-cli` reciben `mcp --headless`, mientras que `soundcraft-cli` opera in-process sin `--headless`. `mcp_config.py` respeta el contrato real de cada ejecutable.
* **Caché concurrente (`.artcraft_cache.json`):** [`cache.py`](../../src/video_pipeline/integrations/artcraft/cache.py) utiliza archivos temporales únicos (`tempfile.mkstemp`) con reemplazo atómico (`os.replace`) y almacena `{key, metadata}`, preservando métricas de bounce (`lufs`, `peak_db`, `true_peak_db`) tanto en *miss* como en *hit*.

---

## 5. Referencias

* [Volver al Índice General](../00-indice-general.md)
* [02.1 — Núcleo de Procesamiento y CLI](./01-nucleo-procesamiento.md)
* [README principal](../../README.md)

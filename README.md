# Video Pipeline

Entorno local automatizado de produccion y edicion de video programatico gobernado por agentes de inteligencia artificial y codigo declarativo.

El sistema resuelve el problema del costo y la friccion de la edicion audiovisual manual mediante una tuberia local que sincroniza modelos de transcripcion temporalizada con motores de composicion web (HTML5, SVG y GSAP) y aceleracion grafica por hardware, operando bajo una politica estricta de **cero costes adicionales**.

```mermaid
flowchart LR
    A["Voz / Video Crudo"] --> B["faster-whisper (Timestamps JSON)"]
    B --> C["Agente de IA (Planificacion)"]
    C --> D["audio/silence.py (Corte con FFmpeg)"]
    C --> E["index.html (Animacion Web GSAP/SVG)"]
    D --> F["HyperFrames (Chromium Headless + GPU)"]
    E --> F
    F --> G["Video Final MP4 (1080p60)"]
```

---

## 1. Requisitos Previos y Compatibilidad de Entorno

* **Sistema Operativo:** Distribuciones Linux (Debian con Nix Flakes, Ubuntu, Fedora, Arch Linux, NixOS), **Windows 11 nativo** (PowerShell + `winget`) o macOS / WSL2.
* **Controlador Grafico:** Compatible con aceleracion por hardware mediante AMDGPU (VA-API/Mesa) en Linux, AMF/NVENC en Windows, o CPU (`libx264`) si no hay GPU dedicada.
* **FFmpeg:** Version 7.0 o superior instalada en el sistema.
* **Node.js:** Version 20 o 22 LTS y gestor de paquetes `pnpm`.
* **Python:** Version 3.11 o superior (gestionado con `uv`).

### Resumen del Stack Tecnológico

| Capa Técnica | Herramientas Utilizadas | Rol en el Sistema |
| :--- | :--- | :--- |
| **Ingesta y Voz** | `faster-whisper`, `CTranslate2`, `Silero VAD`, `PyAV` | Transcripción de audio a texto con marcas temporales al milisegundo por palabra. |
| **Corte y Ensamblaje** | `FFmpeg 7.x`, `FFprobe` | Poda algorítmica de pausas (`silencedetect`) y multiplexado acelerado por hardware GPU. |
| **Composición Web y 3D** | `HyperFrames`, `GSAP 3.15` (+ `MotionPathPlugin`), `Three.js` (`WebGL`/`GLTFLoader`), `SVG`, `HTML5/CSS3` | Animaciones vectoriales fluidas, cámara 2D sobre lienzo continuo, trazos SVG progresivos, escenas 3D deterministas y control temporal en segundos. |
| **Motor de Render** | `Chrome Headless Shell` (`BeginFrame` API) | Renderizado determinista cuadro a cuadro sin pérdida de fotogramas por sobrecarga. |
| **Entornos y Runtimes** | `uv`, `pnpm`, `Node.js 22 LTS`, `Python 3.13` | Gestión hermética y reproducible de dependencias sin privilegios de superusuario. |

---

## 2. Inicio Rápido (Quickstart)

### Paso 1: Clonar el Repositorio e Inicializar el Entorno Python

**Linux / macOS / WSL2:**
```bash
git clone https://github.com/JorgeDoicela/video_pipeline.git
cd video_pipeline

uv venv .venv
uv pip install --python .venv/bin/python -e ".[dev]"
```

**Windows (PowerShell):**
```powershell
git clone https://github.com/JorgeDoicela/video_pipeline.git
cd video_pipeline

uv venv .venv
uv pip install --python .venv\Scripts\python.exe -e ".[dev]"
```

### Paso 2: Instalar Dependencias de Node.js
```bash
pnpm install
```

### Paso 3: Asegurar el Navegador Headless para Renderizado
```bash
pnpm exec hyperframes browser ensure
```

### Paso 4: Validar la Salud del Sistema
```bash
pnpm run doctor
```

### Paso 5: Ejecutar la Suite de Pruebas Unitarias
```bash
pnpm run test:py
```

### Paso 6: Ejecutar tu Primer Video de Prueba (End-to-End)
```bash
uv run video_pipeline produce \
  -i templates/talking_head_16_9/cut.mp4 \
  -p mi-primer-video \
  -t talking_head_16_9 \
  --title "Hola Mundo Programático" \
  --auto-render
```

El video final quedará disponible en `projects/mi-primer-video/video_mi-primer-video.mp4`.

---

## 3. Modelos de Video, Plantillas y Sistemas de Diseño

El sistema cuenta con **11 plantillas esenciales** (`-t`, 100% offline con `gsap.min.js` local en `assets/vendor/`) y una **arquitectura de diseño componible en 3 niveles** (`-d`, `-s`, `--layout`, `--motion`, `--caption-style`, `--set`):

### 3.1. Catálogo de Plantillas (`templates/`)
* **Vertical 9:16 (TikTok / Reels / Shorts — `1080x1920`):**
  * `explainer_scenes_9_16`: Explainer *faceless* o híbrido multi-escena sincronizado desde `storyboard.json` con soporte multi-aspecto (`9:16`, `16:9`, `4:3`, `1:1`, `4:5`), `presentation: "full_bleed"`, cámara virtual 2.5D/3D (`camera` con motion blur direccional), capa de óptica `postfx` (DoF, bloom, grano SVG, viñeta, aberración cromática), capas HUD `overlays`, 12 transiciones cinematográficas (incluidas `iris_wipe`, `flash_cut`, `hard_cut` e `impact_cut`) y 42 componentes animados (incluidos `split_compare`, `mosaic_tunnel`, `chat_prompt`, `retro_hero`, `subject_depth`, `code_ide_live`, `kinetic_typo`, `segmented_bar`, `push_notifications`, `blender_clip`, `scene_3d`, `infinite_canvas`, `svg_draw`, `video_clip`, `manim_clip`, `canvas_fx`, `image_cutout` y `custom_scene`).
  * `cinema_full_bleed_9_16` / `one_take_9_16`: Composiciones verticales full-bleed 3D (`Three.js` + `pipeline-3d.js` + `pipeline-fx.js`) y cámara continua One-Take (`pipeline-camera.js` + `audio_mix.json`).
  * `short_quote_9_16`: Citas, versículos bíblicos, reflexiones y narrativa breve sin código con zonas seguras.
  * `short_tech_9_16`: Tarjeta de código y consola vertical con subtítulos cinéticos.
  * `talking_head_9_16`: Presentador vertical a cámara con zonas seguras calibradas.
* **Horizontal 16:9 (YouTube / Escritorio — `1920x1080`):**
  * `explainer_scenes_16_9`: Explainer widescreen *faceless* o híbrido multi-escena con las mismas 42 primitivas, 12 transiciones, modo `full_bleed` y `overlays` para ensayos, tutoriales, documentales 3D, historia, comparativas, métricas y montaje cinematográfico/anime.
  * `cinema_full_bleed_16_9` / `one_take_16_9`: Composiciones widescreen full-bleed 3D (`pipeline-3d.js` + `pipeline-fx.js` + `audio_mix.json`) y cámara continua One-Take (`pipeline-camera.js`).
  * `editorial_16_9`: Narrativa widescreen para ensayos, historia, teología o divulgación con puntos clave.
  * `talking_head_16_9`: Presentador o screencast widescreen con tarjeta *lower-third* y subtítulos cinéticos.

### 3.2. Arquitectura de Diseño Componible en 3 Niveles (`src/video_pipeline/design/facade.py`)
1. **Nivel 1 — Diseños Macro (`-d, --design`):** `cinematic` (defecto), `editorial`, `clean`.
2. **Nivel 2 — Opciones Internas:**
   * **4 Paletas WCAG AA (`-s, --style`):** `dark_violet`, `paper_warm`, `clean_light`, `editorial_bright`.
   * **3 Layouts (`--layout`):** `standard`, `asymmetric_focus`, `stacked`.
   * **3 Perfiles GSAP (`--motion`):** `smooth`, `snappy`, `minimal`.
   * **Estilo de Subtítulos (`--caption-style`):** `minimal_clean` (estándar único limpio sin pastillas).
3. **Nivel 3 — Overrides Granulares (`--set clave=valor`):** Ajuste puntual por proyecto (`accent_primary`, `radius_lg`, `stage_gap`, etc.) persistido en `package.json` (`videoDesign`).

---

## 4. Comandos Principales

| Tarea | Comando | Descripcion Tecnica |
| :--- | :--- | :--- |
| **Pipeline Completo** | `uv run video_pipeline produce -i <raw> -p <slug> -t <tpl> -d <diseño> -s <estilo> --auto-render` | Ejecuta corte (audio o video), transcripción, diseño macro, subtitulado, storyboard (`--storyboard` o `--auto-storyboard`), mezcla SFX, auditoría y renderizado. |
| **Compilar / Validar Storyboard** | `uv run --no-sync video_pipeline storyboard <slug> [--validate] [--mix-sfx] [--mix-clip-audio] [--snap-to-beats] [--split-compositions]` | Valida esquema (`--validate`), compila `storyboard.json` en `index.html` (o sub-composiciones `compositions/*.html` con `--split-compositions`), alinea cortes al beat (`--snap-to-beats`), soporta `theme` por escena, recorte/velocidad (`clip_start`/`clip_end`/`speed`), `impact_frames`, `camera_shakes` y mezcla audio nativo de clips + SFX + música (`-14 LUFS`) en `audio_mix.wav`. |
| **Producción Multi-Plano (`shots`)** | `uv run --no-sync video_pipeline shots <init\|validate\|status\|run\|compile> <slug> [--only ...] [--dry-run] [--compile]` | Orquestador declarativo (`shots.json`) para cine y anime: genera biblia visual en orden topológico, encadena planos con `first_frame: "prev_last_frame"`, sintetiza música original, permite re-roll selectivo (`--only`) y compila `storyboard.json`, `index.html` y `audio_mix.wav`. |
| **Introspección Compacta** | `uv run --no-sync video_pipeline catalog [describe <comp...>] [--json]` | Lista en formato compacto plantillas, diseños, temas, aspectos, 12 transiciones, presets `postfx`, cámara, presets Blender, SFX y los 42 componentes con esquema tipado de `props`. |
| **Análisis Forense de Referencia** | `uv run --no-sync video_pipeline analyze -i <video.mp4> -o <dir> [--count 12]` | Unifica en un solo paso inspección `ffprobe` JSON, extracción WAV, `beats.json`, transcripción Whisper (`transcript.json`), hoja de contacto etiquetada (`contact_sheet.jpg`) y `analysis.json`. |
| **Análisis de Beats (Local)** | `uv run --no-sync video_pipeline beats -i <audio> [-o beats.json]` | Extrae BPM, rejilla de beats, onsets y curva de energía RMS 100% local con PyAV + NumPy para sincronización rítmica. |
| **Hoja de Contacto Visual** | `uv run --no-sync video_pipeline preview-sheet <slug> [--count 4] [--cols 2]` | Genera una única imagen grid (`preview_sheet.jpg`) con fotogramas clave vía FFmpeg para revisión visual rápida. |
| **Miniatura / Portada** | `uv run --no-sync video_pipeline thumbnail <slug> [--aspect 16:9\|9:16] [--title ...] [--cutout]` | Genera una portada lista para publicar (`thumbnail_16_9.png` / `thumbnail_9_16.png`) con la paleta del proyecto, recorte ONNX opcional (`--cutout`) y tipografía limpia. |
| **Salida Máquina (`--json`)** | `uv run --no-sync video_pipeline --json <subcomando> ...` | Flag global (`--json` / `--quiet`) que guarda logs verbosos en `<proyecto>/.logs/` (con redacción de secretos) y emite un único JSON compacto por stdout. |
| **Gestor de Assets CC0** | `uv run video_pipeline assets <list\|seed-icons\|icon\|map\|audio\|model\|seed-models> ...` | Descarga iconos SVG (Iconify), compila mapas reales (Natural Earth GeoJSON), normaliza audio CC0 o importa/valida modelos 3D glTF/GLB en `assets/`. |
| **Procesador de Imágenes y Video Matting** | `uv run video_pipeline image <rembg\|crop\|convert\|frame\|matte-video> ...` | Elimina el fondo en imágenes (IA local ONNX `rmbg-1.4`/`birefnet-lite`/`isnet` o color), recorta, convierte, extrae fotogramas y genera rotoscopia de video con canal alfa (`WebM VP9 yuva420p` / `ProRes 4444`, EMA adaptativo y caché SHA-256). |
| **Motor Blender EEVEE (3D Narrativo)** | `uv run --no-sync video_pipeline blender <doctor\|presets\|list\|new\|render> ...` | Renderiza planos 3D estilizados en Blender EEVEE (`draft\|hd\|prod`, 4 presets, 5 moods, caché SHA-256 y MP4/WebM alfa) listos para `blender_clip` en `full_bleed` (`--profile documentary_3d`). |
| **Motor Manim (Matemáticas/Algoritmos)** | `uv run video_pipeline manim <doctor\|presets\|seed\|list\|new\|render> ...` | Crea y renderiza escenas Manim sincronizadas con la paleta del pipeline (`dark_violet`, `paper_warm`, `clean_light`), en `16:9`/`9:16` o fondo transparente, listas para `manim_clip`. |
| **Suite Local ArtCraft (Opcional)** | `uv run --no-sync video_pipeline artcraft <doctor\|list\|probe\|mcp-config\|sound\|effect\|photo> ...` | Integración opcional multiplataforma (Windows/Linux/macOS) con SoundCraft (DAW), EffectCraft (VFX WebM/ProRes alfa), PhotoCraft (PSD/portadas) y generación de servidores MCP con roots acotados y caché SHA-256 versionada. |
| **Generación Google Gemini (Opcional)** | `uv run video_pipeline genai <doctor\|models\|image\|video\|tts\|music> [--quality draft\|prod] [--no-cache]` | Conector opcional bajo demanda (`GEMINI_API_KEY` y extra `.[genai]`) con presets `--quality draft|prod` y caché SHA-256 (`.genai_cache.json`) para imágenes (`gemini-nano-banana-2.1`), video MP4 (`gemini-omni-1.2-flash`), voz (`gemini-3.8-flash-tts`) y música (`lyria-3.5`). |
| **Exportar a Editor NLE** | `uv run video_pipeline export-nle <slug> [--split-layers] [--cuts ...]` | Genera paquete editable (`export_nle/`) con clips cortados por escena, capas alfa ProRes 4444/WebM, stems WAV (voz/música/SFX), SRT y `timeline.fcpxml` para DaVinci Resolve / Premiere. |
| **Catálogo de Diseños** | `uv run video_pipeline style --list` | Lista los 3 niveles: Diseños Macro (`-d`), Opciones Internas (`-s`, `--layout`, `--motion`) y Overrides (`--set`). |
| **Perfiles de Canal** | `uv run video_pipeline profiles <list\|show\|init>` | Gestiona perfiles reutilizables por canal o cliente en `profiles/*.json` (`--profile`, `--channel`, `--dated`, `--output-dir`). |
| **Historial de Videos** | `uv run video_pipeline history [--channel <canal>]` | Consulta el registro cronológico `catalog.jsonl` de proyectos creados, producidos y renderizados. |
| **Cambiar Diseño/Opciones** | `uv run video_pipeline style <slug> -d <diseño> --layout <layout> --set <k=v>` | Conmuta entre Diseños Macro, variantes internas o ajustes puntuales sin perder datos. |
| **Inspeccionar Diseño** | `uv run video_pipeline style <slug> --inspect` | Muestra la configuración efectiva de los 3 niveles aplicada sobre un proyecto. |
| **Diagnostico** | `pnpm run doctor` | Verifica dependencias del sistema, GPU, FFmpeg y Chrome cache. |
| **Nuevo Proyecto** | `uv run video_pipeline scaffold <slug> -t <plantilla> -d <diseño> -s <estilo>` | Inicializa un nuevo proyecto con la plantilla, Diseño Macro y tema visual seleccionados. |
| **Subtítulos Cinéticos**| `uv run video_pipeline captions -i <json> --inject <html_path> --caption-style <estilo>` | Convierte timestamps de Whisper a HTML/GSAP con el estilo indicado y exporta SRT/VTT. |
| **Validacion** | `uv run video_pipeline check <slug>` / `pnpm exec hyperframes check projects/<slug>` | Audita contraste WCAG AA, duracion, tiempos deterministas y layout. |
| **Transcripcion** | `uv run video_pipeline transcribe -i <in> -o <out.json>` | Genera marcas de tiempo palabra por palabra con `faster-whisper` (`--prompt`, `--hotwords`, `--replace`). |
| **Corte de Silencios** | `uv run video_pipeline cut -i <in> -o <out.mp4>` | Elimina pausas muertas mayores a 0.45s mediante filtros de FFmpeg. |
| **SFX y Camas Semilla** | `uv run video_pipeline sfx [--force]` | Verifica o regenera los 15 efectos WAV y 3 camas musicales procedurales en `assets/`. |
| **Previsualizacion** | `pnpm exec hyperframes preview projects/<slug>` | Inicia el estudio visual interactivo en `localhost:3002`. |
| **Renderizado MP4** | `uv run video_pipeline render <slug> [-o <out.mp4>]` | Compila la escena web a video MP4 utilizando aceleracion GPU y registra el evento en `catalog.jsonl`. |
| **Suite de Tests** | `uv run --no-sync --extra dev pytest tests` | Ejecuta las 354 pruebas automatizadas (unitarias 1:1 por dominio, CLI, integración multi-SO ArtCraft, motor `shots`, micro-edición de acción y `clip_audio`, video matting, `subject_depth`, componentes comerciales, temas por escena/subtítulos adaptativos, snap-to-beats, `thumbnail`, motor Blender EEVEE, overlays/full_bleed, StaticGuard modular, analizador `analyze`, esquemas/validador, seguridad/hardening, gobernanza arquitectónica, contrato de las 11 plantillas y golden baselines). |
| **Auditoria Python** | `uv run --extra dev ruff check src tests` | Lintea con Ruff asegurando estandares estrictos de tipado y estilo. |
| **Limpieza de Cache** | `pnpm exec hyperframes clean` | Purga fotogramas temporales acumulados en `/tmp`. |

---

## 5. Estructura del Directorio

```text
video_pipeline/
├── assets/                 # Recursos multimedia estáticos reutilizables (solo media, sin código .py)
│   ├── audio/             # 15 efectos de sonido WAV (whoosh, pop, click, chime, beep, sub_hit, glitch, scan, drone, shutter, riser, boom, keyclick, powerdown, alarm)
│   ├── music/             # 6 camas musicales procedurales loopables (tension_pulse, tech_minimal, editorial_warm, worship_pad, commercial_upbeat, cinematic_ambient) y pistas CC0
│   ├── maps/              # 5 mapas geográficos vectoriales SVG (korea, world, europe, americas, asia)
│   ├── images/            # Imágenes procesadas y recortes transparentes (cutouts PNG/WEBP)
│   ├── models/            # 6 modelos 3D semilla glTF/GLB (.glb) para el componente scene_3d
│   ├── videos/            # Clips de video locales, renders Manim y salidas de Gemini Omni (.gitkeep; MP4/WebM ignorados en Git)
│   ├── fonts/             # Tipografías locales del sistema (.gitkeep)
│   └── icons/             # 18 iconos técnicos vectoriales SVG (Docker, K8s, Kafka, Redis, Shield, Lock, Radar, etc.)
├── examples/               # Ejemplos ejecutables desacoplados de assets/
│   └── manim/             # 5 escenas Python semilla de Manim sincronizadas con la paleta del pipeline
├── src/video_pipeline/     # Paquete Python modular por dominios y capas (CLI: `uv run video_pipeline`)
│   ├── cli/               # Bootstrap Command Registry (app.py, output.py con --json/--quiet) y 17 módulos de dominio en commands/ (27 subcomandos)
│   ├── domain/            # runtime.py (raíz dinámica `find_repo_root()`), paths.py (cascada de assets), profiles.py e history.py
│   ├── pipeline/          # orchestrator.py (producción end-to-end) y scaffold.py (creación desde plantillas)
│   ├── audio/             # silence.py (FFmpeg), takes.py (corte de tomas repetidas), color.py (presets + LUT .cube), transcribe.py (faster-whisper), sfx.py (síntesis WAV) y mix.py (ducking + voice-polish)
│   ├── captions/          # sync.py (subtítulos cinéticos GSAP, cortes por puntuación, SRT/VTT)
│   ├── design/            # catalog/ (models, systems, themes, variants), renderer.py (inline + CSS externo) y facade.py (sistema 3x3)
│   ├── scenes/            # Motor multi-escena: models.py, overlays.py, schemas.py, validator.py, compiler.py, auto_storyboard.py (graphics y talking_head), preflight.py, asset_sync.py, js/, css/ y 42 componentes
│   ├── shots/             # Orquestador declarativo multi-plano (`shots.json`): biblia topológica, continuidad `prev_last_frame`, re-roll selectivo y compilación a storyboard
│   ├── integrations/      # assets/, artcraft/ (SoundCraft, EffectCraft, PhotoCraft + MCP multi-SO), blender/ (EEVEE + caché SHA-256), image/ (ONNX + video_matting VP9/ProRes + reframe 16:9->9:16), manim/ (7 presets) y genai/ (Gemini API opcional + cache.py SHA-256)
│   └── export/            # segments.py, stems.py, fcpxml.py (FCPXML v1.10), packager.py, preview.py (contact sheet FFmpeg), thumbnail.py (portadas) y analyze.py (análisis forense)
├── profiles/               # Perfiles declarativos reutilizables por canal o cliente (tech_short, editorial_essay, client_clean, documentary_3d, agency_reel, code_cinema, cinema_action)
├── tests/                  # Suite de pruebas automatizadas en espejo 1:1 (pytest, 354 tests)
│   ├── integration/       # Gobernanza arquitectónica (test_architecture.py), contrato de 11 plantillas (test_templates_contract.py) y baseline golden (test_refactor_baseline.py)
│   └── unit/              # Pruebas unitarias 1:1 por dominio (audio/, brief/, captions/, cli/, design/, domain/, export/, integrations/, pipeline/, scenes/, shots/)
├── docs/                   # Biblioteca documental técnica Docs-as-Code
│   ├── 00-indice-general.md
│   ├── 01-arquitectura/
│   │   └── 01-arquitectura-sistema.md
│   ├── 02-nucleo-y-cli/
│   │   ├── 01-nucleo-procesamiento.md
│   │   └── 02-integracion-artcraft.md
│   ├── 03-renderizado-y-formatos/
│   │   ├── 01-motor-renderizado-hyperframes.md
│   │   └── 02-formatos-de-video.md
│   ├── 04-sistema-de-diseno/
│   │   ├── 01-sistema-de-diseno-y-estilos.md
│   │   └── 02-recursos-y-assets.md
│   └── 05-operacion-y-flujos/
│       └── 01-guia-operativa-y-flujos.md
├── templates/              # Catálogo de 11 plantillas esenciales integradas con Design Tokens
│   ├── explainer_scenes_9_16/  # Explainer faceless/híbrido multi-escena vertical 9:16 (1080x1920)
│   ├── explainer_scenes_16_9/  # Explainer faceless/híbrido multi-escena horizontal 16:9 (1920x1080)
│   ├── cinema_full_bleed_9_16/ # Composición vertical full-bleed WebGL 3D Three.js determinista (1080x1920)
│   ├── cinema_full_bleed_16_9/ # Composición horizontal full-bleed WebGL 3D Three.js determinista (1920x1080)
│   ├── one_take_9_16/     # Cámara continua One-Take 2D/2.5D vertical 9:16 (1080x1920)
│   ├── one_take_16_9/     # Cámara continua One-Take 2D/2.5D horizontal 16:9 (1920x1080)
│   ├── short_quote_9_16/  # TikTok/Reels/Shorts citas, versículos y reflexiones (1080x1920)
│   ├── short_tech_9_16/   # TikTok/Reels/Shorts código y tecnología (1080x1920)
│   ├── talking_head_9_16/ # Presentador vertical 9:16 para Shorts/Reels/TikTok (1080x1920)
│   ├── editorial_16_9/    # Narrativa histórica, bíblica y ensayos en 16:9 (1920x1080)
│   └── talking_head_16_9/ # Presentador widescreen 16:9 con lower-thirds (1920x1080)
├── projects/               # Espacio de trabajo local (ignorado en Git salvo .gitkeep)
├── .agents/                # Directrices de ingeniería, memoria y skills locales para agentes de IA
│   ├── AGENTS.md
│   ├── memory.md
│   └── skills/diseno-video/SKILL.md
├── .github/workflows/      # Pipeline activo de GitHub Actions (ci.yml)
├── package.json            # Dependencias de HyperFrames y scripts de ejecución
├── pyproject.toml         # Dependencias Python, extras dev, Ruff y pytest
└── README.md              # Guía de entrada y especificación del repositorio
```

---

## 6. Documentación Técnica Detallada (Docs-as-Code)

La documentacion completa del sistema se encuentra organizada bajo taxonomia jerarquica numerica dentro de la carpeta `docs/`.

Consulta el catalogo maestro:
* [Documentación Técnica Completa](docs/00-indice-general.md)

### Indice de Modulos Documentales:
1. [01 — Arquitectura del Sistema](docs/01-arquitectura/01-arquitectura-sistema.md): Separacion en 3 capas (Debian, Nix, Workspace), filosofia de coste cero y topologia del pipeline.
2. [02.1 — Núcleo de Procesamiento y CLI](docs/02-nucleo-y-cli/01-nucleo-procesamiento.md): Especificacion de `faster-whisper`, esquema de `transcript.json`, filtros de corte en FFmpeg y CLI de orquestacion.
3. [02.2 — Integración Opcional ArtCraft (CLI + MCP)](docs/02-nucleo-y-cli/02-integracion-artcraft.md): Descubrimiento multiplataforma (Windows, Linux y macOS), detección de deriva (`probe`), servidores MCP acotados y adaptadores headless para SoundCraft, EffectCraft y PhotoCraft.
4. [03.1 — Motor de Renderizado (HyperFrames)](docs/03-renderizado-y-formatos/01-motor-renderizado-hyperframes.md): Modelo temporal en segundos, Chromium Headless Shell y aceleracion por hardware GPU.
5. [03.2 — Formatos de Video Soportados](docs/03-renderizado-y-formatos/02-formatos-de-video.md): Contratos de diseño y catalogo de las 11 plantillas esenciales (9:16 y 16:9).
6. [04.1 — Sistema de Diseño y Estilos Componibles](docs/04-sistema-de-diseno/01-sistema-de-diseno-y-estilos.md): Arquitectura de 3 niveles (3 Diseños Macro, 4 Temas WCAG AA, 3 Layouts, 3 Perfiles Motion, subtítulos `minimal_clean` y Overrides `--set`).
7. [04.2 — Recursos Estáticos y Assets](docs/04-sistema-de-diseno/02-recursos-y-assets.md): Efectos de sonido WAV, iconografia tecnica SVG y tipografias locales.
8. [05 — Guía Operativa y Flujos de Trabajo](docs/05-operacion-y-flujos/01-guia-operativa-y-flujos.md): Runbooks secuenciales desde la grabacion hasta la exportacion final.

---

## 7. Seguridad y Licencia

* **Gestion de Secretos:** El núcleo local no requiere claves privadas ni tokens de pago. Las integraciones y rutas opcionales (`GEMINI_API_KEY`, `FREESOUND_API_KEY`, `VIDEO_PIPELINE_WORKSPACE`, `VIDEO_PIPELINE_ROOT`, `BLENDER_BIN`, `EFFECTCRAFT_BIN`, `PHOTOCRAFT_BIN`, `SOUNDCRAFT_BIN`, `ARTCRAFT_MCP_BIN`) se configuran exclusivamente mediante variables de entorno o `.env` local (ignorado por Git; plantilla en [`.env.example`](.env.example)).
* **Licencia:** El entorno se compone de herramientas de codigo abierto bajo licencia [MIT](LICENSE).

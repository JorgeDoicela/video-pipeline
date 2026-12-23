# 02 — Núcleo de Procesamiento de Medios

Este documento especifica la implementacion tecnica de los componentes del nucleo de procesamiento: transcripcion con marcas temporales palabra por palabra y corte algoritmico de silencios mediante FFmpeg.

---

## 1. Modulo de Transcripcion (`src/video_pipeline/audio/transcribe.py`)

El script [transcribe.py](../../src/video_pipeline/audio/transcribe.py) se encarga de procesar la pista de audio del archivo crudo y emitir una representacion estructurada en JSON.

### 1.1. Motor de Inferencia
* **Libreria:** `faster-whisper 1.2.1` sobre `ctranslate2 4.8.5`.
* **Cuantizacion:** `int8` para ejecucion eficiente en memoria de CPU (x86_64).
* **Filtro VAD:** Utiliza Voice Activity Detection (Silero VAD integrado) para filtrar fragmentos sin actividad vocal y prevenir alucinaciones de texto.

### 1.2. Esquema de Salida (`transcript.json`)
El archivo JSON generado contiene las coordenadas temporales en segundos redondeadas al milisegundo:

```json
{
  "file": "/ruta/absoluta/al/clip.mp4",
  "language": "es",
  "language_probability": 0.9985,
  "duration": 45.320,
  "segments": [
    {
      "id": 0,
      "start": 0.420,
      "end": 2.850,
      "text": "Bienvenidos a este tutorial sobre arquitectura de software.",
      "words": [
        {
          "word": "Bienvenidos",
          "start": 0.420,
          "end": 0.980,
          "probability": 0.9942
        },
        {
          "word": "a",
          "start": 1.010,
          "end": 1.120,
          "probability": 0.9980
        }
      ]
    }
  ]
}
```

### 1.3. Argumentos de Linea de Comandos

| Parametro | Tipo | Defecto | Descripcion |
| :--- | :--- | :--- | :--- |
| `-i, --input` | `string` | *(Requerido)* | Ruta al archivo de video o audio a transcribir. |
| `-o, --output` | `string` | *(Requerido)* | Ruta destino donde se guardara el JSON estructurado. |
| `-m, --model` | `string` | `base` | Tamaño del modelo Whisper (`tiny`, `base`, `small`, `medium`, `large-v3`). |
| `-l, --language` | `string` | `es` | Codigo de idioma ISO (`es`, `en`, `auto`). |
| `-d, --device` | `string` | `cpu` | Dispositivo de computo (`cpu`, `cuda`). |
| `--prompt` | `string` | `None` | Prompt inicial de vocabulario técnico para guiar a Whisper (ej. `"Redis, Kubernetes"`). |
| `--hotwords` | `string` | `None` | Lista de palabras clave prioritarias separadas por coma. |
| `--replace` | `list[k=v]` | `None` | Corrección determinista de términos o frases (`--replace "lidis=Redis"`). |
| `--script` | `string` | `None` | Guion oficial (`.txt` o `.json` de turnos TTS) para alinear ortografía, tildes y precios sobre los timestamps de Whisper (`audio/align.py`). |

---

## 2. Modulo de Recorte de Silencios (`src/video_pipeline/audio/silence.py`)

El módulo [silence.py](../../src/video_pipeline/audio/silence.py) automatiza la eliminacion de pausas muertas y muletillas prolongadas sin requerir edicion manual en linea de tiempo.

### 2.1. Algoritmo de Deteccion y Concatenacion
1. **Sondeo con `silencedetect`:**
   Se ejecuta una pasada previa no destructiva mediante el filtro de audio:
   ```bash
   ffmpeg -hide_banner -i input.mp4 -af silencedetect=noise=-30dB:d=0.45 -f null -
   ```
2. **Calculo de Intervalos Utiles:**
   Se extraen los puntos de inicio (`silence_start`) y fin (`silence_end`). Se aplica una ventana de tolerancia (*padding* de 80 ms) en los extremos para preservar la naturalidad de la fonacion.
3. **Poda y Ensamblaje (`filter_complex`):**
   Se generan tramos sincronizados de video y audio (`trim` y `atrim`), reindexando las marcas de tiempo de presentacion (`setpts=PTS-STARTPTS`) y concatenandolos en una unica pista continua mediante el filtro `concat`.

### 2.2. Argumentos de Linea de Comandos

| Parametro | Tipo | Defecto | Descripcion |
| :--- | :--- | :--- | :--- |
| `-i, --input` | `string` | *(Requerido)* | Archivo de video crudo con pausas. |
| `-o, --output` | `string` | *(Requerido)* | Archivo de video resultante con silencios eliminados. |
| `--noise-db` | `float` | `-30.0` | Umbral de presion sonora en decibeles por debajo del cual se considera silencio. |
| `--min-silence` | `float` | `0.45` | Duracion minima en segundos que debe durar la pausa para ser cortada. |

---

## 3. Modulo de Scaffolding de Proyectos (`src/video_pipeline/pipeline/scaffold.py`)

El módulo [scaffold.py](../../src/video_pipeline/pipeline/scaffold.py) genera de manera limpia y automatizada nuevas estructuras de proyectos a partir de plantillas optimizadas, ajustando los metadatos y asegurando el cumplimiento del contrato de HyperFrames.

### 3.1. Funcionalidades Principales
* **Clonacion Segura:** Copia recursivamente la plantilla excluyendo caches temporales (`.hyperframes`, `frames`, `node_modules`).
* **Sincronizacion de Metadatos:** Actualiza el nombre del paquete, `videoProject` (`slug`, `channel`, `profile`, `template`, `title`, `createdAt`) y la configuracion `videoDesign` en `package.json`, y propaga `brand`/`category` del perfil a `storyboard.json` cuando existe.
* **Inyeccion de Parametros:** Permite fijar el titulo principal (`<h1>`) y la duracion total del video (`data-duration`) directamente por linea de comandos.

### 3.2. Argumentos de Linea de Comandos

| Parametro | Tipo | Defecto | Descripcion |
| :--- | :--- | :--- | :--- |
| `name` | `string` | *(Requerido)* | Nombre o slug del nuevo proyecto a crear en el workspace. |
| `-t, --template` | `string` | `None` *(del perfil o `short_quote_9_16`)* | Plantilla base (`explainer_scenes_9_16`, `explainer_scenes_16_9`, `short_quote_9_16`, `short_tech_9_16`, `talking_head_9_16`, `editorial_16_9`, `talking_head_16_9`). |
| `--profile` | `string` | `None` | Slug de perfil en `profiles/<slug>.json` o ruta directa a un JSON de perfil. |
| `--channel` | `string` | `None` *(del perfil)* | Subcarpeta relativa de canal o cliente (`tech`, `editorial`, `clientes/acme`). Bloquea rutas absolutas y `..`. |
| `--output-dir` | `string` | `None` | Directorio raiz del workspace (precedencia: `--output-dir` > `profile.output_root` > `VIDEO_PIPELINE_WORKSPACE` > `projects/`). |
| `--dated` | `flag` | `False` | Antepone el prefijo `YYYY-MM-DD_` al slug del directorio si no lo incluye ya. |
| `-d, --design` | `string` | `None` *(del perfil o `cinematic`)* | Diseño Macro de Nivel 1 (`cinematic`, `editorial`, `clean`). |
| `-s, --style` | `string` | `None` *(hereda del diseño)* | Tema cromático de Nivel 2 (`dark_violet`, `paper_warm`, `clean_light`). |
| `--layout` | `string` | `None` *(hereda del diseño)* | Variante de distribución (`standard`, `asymmetric_focus`, `stacked`). |
| `--motion` | `string` | `None` *(hereda del diseño)* | Perfil de animación GSAP (`smooth`, `snappy`, `minimal`). |
| `--caption-style` | `string` | `None` *(hereda del diseño)* | Estilo de subtítulos cinéticos (`minimal_clean`). |
| `--set` | `list[k=v]` | `None` | Overrides granulares de Nivel 3 (`--set accent_primary=#ff5500 --set stage_gap=56px`). |
| `--title` | `string` | `None` | Titulo principal para inyectar en la etiqueta `<h1>` o `#card-title` de `index.html`. |
| `--duration` | `float` | `None` | Duracion total en segundos para el atributo `data-duration`. |
| `-f, --force` | `flag` | `False` | Sobrescribe el directorio destino si ya existia previamente. |

---

## 3.3. Motor Jerárquico de Sistemas de Diseño en 3 Niveles (`src/video_pipeline/design/facade.py`)

El módulo [facade.py](../../src/video_pipeline/design/facade.py) implementa una arquitectura componible en 3 niveles que desacopla los **Diseños Macro**, las **Opciones Internas de cada diseño** y los **Ajustes Puntuales (Overrides)** sin alterar el contenido del proyecto. Para la especificación completa de tokens y tablas de referencia, consulta [01-sistema-de-diseno-y-estilos.md](../04-sistema-de-diseno/01-sistema-de-diseno-y-estilos.md):

1. **Nivel 1 — Diseños Macro (`-d, --design` / [`DesignSystem`](../../src/video_pipeline/design/facade.py)):**
   Cambia la arquitectura visual completa (geometría de bordes, sombras estructurales, cabeceras de contenedores, tema nativo y perfil de animación GSAP):
   * `cinematic` *(Defecto)*: Encuadre oscuro con curvas amplias (`28px`), desenfoque suave (`blur(24px)`), bordes simétricos limpios, tema nativo `dark_violet` y subtítulos `minimal_clean`.
   * `editorial`: Estética cálida y serena de lectura con fondo marfil (`#f5f1ea`), esquinas suaves (`20px`), bordes finos (`1px`), sombra difusa cálida, ocultamiento automático de la barra de progreso superior (`#progress-bar`) y cabecera de marca (`#brand-bar`), titulares estilizados de ancho contenido (`font-size: 56px`/`54px`, `font-weight: 700`, `text-transform: none`, `max-width: 780px`/`1020px`, `text-wrap: balance`), tema `paper_warm` (latón dorado `#875c22` y carmesí terracota `#8c2d19`) y subtítulos `minimal_clean`.
   * `clean`: Tarjetas blancas minimalistas con radios de `24px`, sombras multicapa suaves, tema nativo `clean_light` y animación `smooth`.

2. **Nivel 2 — Opciones Internas dentro de un mismo Diseño:**
   Permite personalizar sub-dimensiones manteniendo el Diseño Macro activo:
   * **Temas Cromáticos (`-s, --style`):** `dark_violet`, `paper_warm`, `clean_light`.
   * **Distribución de Escenario (`--layout`):** `standard` (2 columnas simétricas, lower-third izquierda), `asymmetric_focus` (proporción 60/40, lower-third derecha), `stacked` (filas apiladas verticales).
   * **Perfil de Animación GSAP (`--motion`):** `smooth`, `snappy`, `minimal`.
   * **Estilo de Subtítulos (`--caption-style`):** `minimal_clean` (estándar único limpio sin pastillas).

3. **Nivel 3 — Ajustes Granulares sobre un solo Diseño (`--set clave=valor`):**
   Permite modificar propiedades específicas únicamente en el proyecto/diseño actual (persistidas en `package.json` bajo `videoDesign.overrides`) e inspeccionar la configuración activa con `--inspect`:

```bash
# Listar catálogo completo de los 3 niveles (o en JSON con --json)
uv run video_pipeline style --list

# Nivel 1: Cambiar todo el proyecto a otro Diseño Macro diferente (ej. editorial o clean)
uv run video_pipeline style mi-proyecto -d editorial

# Nivel 2: Dentro de ese mismo diseño, elegir opciones internas (layout, paleta o motion)
uv run video_pipeline style mi-proyecto --layout asymmetric_focus --motion smooth

# Nivel 3: Ajustar propiedades puntuales solo para ese diseño
uv run video_pipeline style mi-proyecto --set accent_primary=#e11d48 --set stage_gap=56px

# Inspeccionar el estado efectivo de los 3 niveles en el proyecto
uv run video_pipeline style mi-proyecto --inspect

# Limpiar ajustes puntuales (--set) conservando el diseño y sus opciones
uv run video_pipeline style mi-proyecto --reset-overrides
```

---

## 4. Modulo de Subtítulos Cinéticos (`src/video_pipeline/captions/sync.py`)

El módulo [sync.py](../../src/video_pipeline/captions/sync.py) convierte el archivo `transcript.json` de Whisper en etiquetas HTML estructuradas y animaciones GSAP sincronizadas palabra por palabra.

### 4.1. Funcionalidades Principales
* **Agrupación Inteligente y Sin Solapamiento Temporal:** Divide el habla en bloques balanceados de 1 a 2 líneas (hasta 6 palabras por defecto, con `text-wrap: balance` y `max-width: 780px` en 9:16 o `1180px` en 16:9), cortando de forma reactiva ante pausas superiores a 0.4 segundos o signos de puntuación, y garantizando cero solapamiento temporal entre bloques consecutivos (`hide_time = min(g_end + 0.15, next_start)`) para evitar saltos verticales al cambiar de frase.
* **Inyección en HTML/GSAP y Limpieza sin Habla:** Localiza el contenedor de subtítulos dentro de `index.html` y escribe tanto los elementos `<span>` como las líneas de tiempo pausadas `tl.to(...)`. Cuando Whisper no detecta habla (`0` palabras), `clear_captions_in_html` limpia los subtítulos placeholder y tweens residuales de la plantilla.
* **Exportación Estándar:** Genera archivos `.srt` y `.vtt` para distribución multiplataforma con marcas temporales exactas.

### 4.2. Argumentos de Línea de Comandos

| Parámetro | Tipo | Defecto | Descripción |
| :--- | :--- | :--- | :--- |
| `-i, --input` | `string` | *(Requerido)* | Ruta al archivo `transcript.json` emitido por Whisper. |
| `--inject` | `string` | `None` | Ruta al `index.html` donde inyectar subtítulos y código GSAP. |
| `--export-srt` | `string` | `None` | Ruta para exportar subtítulos en formato SubRip (.srt). |
| `--export-vtt` | `string` | `None` | Ruta para exportar subtítulos en formato WebVTT (.vtt). |
| `--words-per-group`| `int` | `6` | Máximo de palabras por bloque de subtítulo visible (1–2 líneas balanceadas). |
| `--pause-threshold`| `float` | `0.4` | Pausa en segundos para forzar el salto de frase. |
| `--caption-style` | `string` | `minimal_clean` | Estilo de subtítulos cinéticos registrado en `video_pipeline.design`. |

---

## 5. Orquestador Maestro de Producción (`src/video_pipeline/cli/app.py`)

El módulo [app.py](../../src/video_pipeline/cli/app.py) actúa como bootstrap ligero (**Command Registry** con frontera global de errores y flags globales `--debug`, `--json` y `--quiet` gestionados por [output.py](../../src/video_pipeline/cli/output.py)) que centraliza los **23 subcomandos** del ecosistema (`uv run --no-sync video_pipeline`), delegando registro de argumentos y ejecución a los **15 módulos de dominio** en `src/video_pipeline/cli/commands/`:

| Subcomando | Dominio / Módulo | Función |
| :--- | :--- | :--- |
| `produce` | `pipeline/orchestrator.py` | Pipeline end-to-end (scaffold, corte, transcripción, storyboard, subtítulos, mezcla, check y render opcional). |
| `scaffold` | `pipeline/scaffold.py` | Crea un proyecto nuevo desde cualquiera de las 11 plantillas con diseño y perfil de canal (sincroniza `gsap.min.js` local offline en todas las plantillas, además de `three`/`pipeline-fx.js` en `cinema_full_bleed_*`, `pipeline-camera.js`/`pipeline-fx.js` en `one_take_*` y `MotionPathPlugin.min.js` en `explainer_scenes_*`). |
| `cut` | `audio/silence.py` | Recorta silencios de audio o video con FFmpeg (`silencedetect` + `concat`). |
| `transcribe` | `audio/transcribe.py` + `audio/align.py` | Transcribe con `faster-whisper` (`int8`), alineación contra guion (`--script`) y reemplazos de vocabulario técnico. |
| `captions` | `captions/sync.py` | Agrupa palabras, inyecta subtítulos cinéticos HTML/GSAP y exporta SRT/VTT. |
| `style` | `design/facade.py` | Lista catálogo (`--list`), inspecciona (`--inspect`) o conmuta diseño 3 niveles (`-d`, `-s`, `--layout`, `--motion`, `--set`) en `<style>` inline o `styles/design.css`. |
| `storyboard` | `scenes/` + `audio/mix.py` | Valida (`--validate`), compila `storyboard.json` en `index.html`/`styles/scenes.css` (o `compositions/*.html` con `--split-compositions`), alinea cortes al beat (`--snap-to-beats`), soporta `theme` por escena y mezcla voz, SFX y música con duración exacta (`apad`/`atrim`). |
| `mix` | `audio/mix.py` | Mezcla declarativa desde `audio_mix.json` (voz con polish opcional, música con *sidechain ducking*, eventos SFX con `adelay` en ms y `loudnorm` `-14 LUFS`). |
| `catalog` | `scenes/schemas.py` | Introspección compacta (`catalog [--json]` y `catalog describe <comp...> [--json]`) de plantillas, diseños, 10 transiciones, SFX y esquemas tipados de los 42 componentes. |
| `preview-sheet` | `export/preview.py` | Genera una hoja de contacto (`preview_sheet.jpg`) desde proyecto o `--mp4` directo con `--timestamps` y sello `--stamp` (`t=X.XXs`) en grid FFmpeg `tile`. |
| `thumbnail` | `export/thumbnail.py` | Genera portadas limpias (`16:9`, `9:16`, `1:1`) desde el fotograma `--at` con la paleta del proyecto y recorte ONNX opcional (`--cutout`). |
| `analyze` | `export/analyze.py` | Análisis forense integral de un video de referencia en un solo paso (`ffprobe` JSON, extracción `audio.wav`, `beats.json`, `transcript.json` Whisper, `contact_sheet.jpg` y `analysis.json`). |
| `sfx` | `audio/sfx.py` | Verifica o regenera (`--force`) los 15 SFX WAV y 6 camas musicales semilla en `assets/`. |
| `beats` | `audio/beats.py` | Analiza BPM, rejilla de beats y onsets de un audio o video de forma local (`beats.json`). |
| `check` | `scenes/preflight.py` + `pipeline/orchestrator.py` | Ejecuta preflight estático modular (`<0.2s`, audita HTML, CSS y scripts locales de autor ignorando comentarios, bloquea `path_traversal_asset`, detecta conflictos CSS/GSAP en `#id`/`.class`, `preserve_3d_z_clip`, `missing_immediate_render` y ajuste `clip_media_fit`; opcional `--preflight-only` o `--skip-preflight`) seguido de `hyperframes check`. |
| `render` | `pipeline/orchestrator.py` | Ejecuta `hyperframes render` a MP4 y registra el evento en `catalog.jsonl`. |
| `assets` | `integrations/assets/` + `scenes/asset_sync.py` | Gestiona iconos Iconify, mapas Natural Earth CC0, audio CC0, modelos 3D glTF/GLB y runtimes offline (`list`, `seed-icons`, `icon`, `map`, `audio`, `model`, `seed-models`, `prep-video`, `sync-3d`, `sync-vendor [--camera] [--fx]`). |
| `brief` | `brief/` | Flujo híbrido de assets externos (`init`, `export` -> `PROMPTS.md` + `inbox/`, `status`, `ingest` normalizado desde Web Studio gratis y `fulfill` selectivo vía Gemini API solo para ítems `PENDING`). |
| `blender` | `integrations/blender/` | Diagnóstico, presets, generación y renderizado de planos 3D narrativos en Blender EEVEE con caché SHA-256 (`doctor`, `presets`, `list`, `new`, `render`). |
| `image` | `integrations/image/` | Quita fondo (`rembg` BRIA RMBG-1.4 / BiRefNet-lite / IS-Net ONNX o color contiguo), recorta (`crop`), convierte (`convert`), extrae fotogramas (`frame`) y genera video matting / rotoscopia con canal alfa (`matte-video` WebM VP9 / ProRes 4444 con EMA adaptativo y caché SHA-256). |
| `manim` | `integrations/manim/` | Diagnóstico, presets, biblioteca semilla, creación y renderizado de escenas Manim (`doctor`, `presets`, `seed`, `list`, `new`, `render`). |
| `genai` | `integrations/genai/` | Conector opcional Google Gemini API (`doctor`, `models`, `image`, `video`, `tts`, `music`) con `--quality draft|prod` y caché SHA-256 (`--no-cache`/`--force`). |
| `export-nle` | `export/` | Empaqueta clips por escena, capas alfa ProRes/WebM, stems WAV, subtítulos y `timeline.fcpxml`. |
| `profiles` | `domain/profiles.py` | Lista, inspecciona y crea perfiles declarativos por canal o cliente (`list`, `show`, `init`). |
| `history` | `domain/history.py` | Consulta `<workspace>/catalog.jsonl` con filtros por canal, perfil y límite. |

### 5.1. Subcomando `produce` (End-to-End)
Ejecuta de forma secuencial:
1. Creación del proyecto base (`create_project`).
2. Poda de pausas con FFmpeg (`detect_silence` + `compute_keep_intervals` + `cut_and_concat`).
3. Transcripción con Whisper int8 (`transcribe`).
4. Generación e inyección de subtítulos cinéticos (`group_words` + `generate_html_and_gsap` + `inject_into_html`).
5. Validación estricta con `hyperframes check`.
6. Opcionalmente, renderizado acelerado por GPU (`hyperframes render`).

```bash
uv run video_pipeline produce \
  -i grabacion.mp4 \
  -p mi-proyecto \
  -t talking_head_16_9 \
  --title "Arquitectura Cloud" \
  --auto-render
```

### 5.2. Motor Multi-Escena y Mezcla de Audio (`src/video_pipeline/scenes/`, `src/video_pipeline/audio/mix.py`)

El subcomando `storyboard` compila un guion declarativo `storyboard.json` en escenas HTML/SVG secuenciadas en GSAP e inyecta una pista maestra `<audio id="master-audio">` mezclada de forma determinista con FFmpeg:

* **Componentes narrativos (`COMPONENT_REGISTRY`):** 42 primitivas universales: `timeline_steps`, `comparison_split`, `quote_focus`, `bar_chart`, `code_spotlight`, `icon_spotlight`, `phone_mockup` (modos `list` y `app_grid`, con `capture_flash` y `show_cursor`), `network_graph`, `terminal_grid`, `connector_flow`, `stat_callout`, `radar_map` (con `map_preset` desde `assets/maps/*.svg` y `route`), `xray_scanner`, `system_alert`, `hex_inspector`, `desktop_monitor`, `keyboard_type`, `padlock_denied`, `file_cards`, `toggle_alert`, `conveyor_factory`, `cta_card`, `canvas_fx` (Canvas 2D determinista conducido por proxy en GSAP, con soporte declarativo `layers` sobre `pipeline-fx.js`), `image_cutout`, `infinite_canvas`, `svg_draw`, `scene_3d` (WebGL 3D determinista sobre Three.js, incluido preset `rubik_burst`), `video_clip`, `subject_depth` (composición de 3 capas: video base -> texto/órbita detrás -> sujeto recortado con canal alfa y `auto_matte` bajo demanda), `split_compare`, `mosaic_tunnel`, `chat_prompt`, `retro_hero`, `manim_clip`, `blender_clip`, `counter_hud`, `dossier_stamp`, `code_ide_live`, `kinetic_typo` (con soporte `italic`, `from_x` y `blur`), `segmented_bar` (desglose porcentual progresivo con leyenda), `push_notifications` (pantalla de bloqueo móvil con toasts apilados) y `custom_scene`.
* **Sincronización por voz (`align_storyboard_to_transcript`):** Si una escena define `cue_word`, ajusta su inicio automáticamente al instante exacto en que Whisper detecta esa palabra en `transcript.json`.
* **Alineación contra guion oficial (`src/video_pipeline/audio/align.py`) y reemplazos (`transcribe.py`):** Soporta `--script <guion.txt|turns.json>` (proyecta los timestamps reales de Whisper sobre el texto exacto del guion mediante programación dinámica de similitud de caracteres, conservando tildes, signos y precios como `$13.00`, `$7.50` o `$3.75`), además de `--prompt`, `--hotwords` y `--replace "FRASE ERRONEA=FRASE CORRECTA"`.
* **Subtítulos Hero-Top, puntuación y palabras de énfasis:** `caption_position: "hero_top"` ubica los subtítulos cinéticos como titular gigante superior, `words_per_group` controla la densidad respetando cortes naturales de puntuación, y `emphasis_words` resalta palabras clave con color secundario y `text-shadow` sin cápsulas ni pastillas.
* **Cámara virtual, textura cinematográfica y Tree-Shaking CSS:** `camera_motion: true` aplica un push-in determinista sobre `#scenes-stage`, `film_grain: true` activa viñeta radial profunda y grano sutil (`data-film-grain="true"`), y `build_scenes_css()` inyecta únicamente el CSS de los componentes utilizados en el storyboard.
* **Generación automática semántica (`build_storyboard_from_transcript`):** Construye un `storyboard.json` editable en modo `full_bleed` (con `film_grain: true`, `voice_polish: true`, `words_per_group: 4`) desde los segmentos de `transcript.json` mediante `--auto-storyboard`, priorizando componentes visuales modernos (`retro_hero`, `kinetic_typo`, `mosaic_tunnel`, `chat_prompt`, `scene_3d` con `rubik_burst`, `push_notifications`, `segmented_bar`) sin encabezados redundantes.
* **Atmósfera y transiciones por escena:** Cada escena puede conmutar `atmosphere` (`sunburst`, `grid`, `clean`) y `accent` (`primary`, `danger`, `secondary`, `warning`, `tertiary` o color hex), con 10 transiciones (`snap`, `zoom_in`, `slide_up`, `whip_left`, `whip_right`, `whip_up`, `zoom_through`, `clip_reveal`, `iris_wipe`, `flash_cut`) y `immediateRender: false` en entradas diferidas.
* **Mezcla procedural de 15 SFX, limpieza vocal y bases musicales con ducking (`src/video_pipeline/audio/mix.py`):** Posiciona los 15 SFX base y cualquier `.wav` personalizado autodescubierto en `assets/audio/` (importable y normalizable a WAV 48 kHz 16-bit con `assets audio <nombre> --file <ruta>|--url <url>|--freesound <consulta> --type sfx|music`), soporta sub-eventos intra-escena y supresión por escena (`sfx: "none"` o `--no-sfx`) con `adelay`, aplica opcionalmente la cadena de limpieza vocal de estudio `--voice-polish` (`highpass=f=80`, `afftdn=nf=-25`, `acompressor` y `loudnorm=I=-14:TP=-1.5:LRA=11`) antes del *sidechain*, y mezcla `--music` (presets `tension_pulse`, `tech_minimal`, `editorial_warm`, `worship_pad`, `commercial_upbeat`, `cinematic_ambient` o cualquier pista `.wav` personalizada en `assets/music/` referenciada por slug) o `--ambient-bed` (`drone.wav`) aplicando *ducking* automático con `sidechaincompress` y `alimiter=limit=0.95`. También vincula automáticamente la pista de audio en plantillas sin storyboard (`talking_head_9_16`, `talking_head_16_9`, etc.).

```bash
uv run video_pipeline storyboard mi-explainer --mix-sfx
```

### 5.3. Capa de Workspace, Perfiles de Canal y Cascada de Assets (`src/video_pipeline/domain/`)

El paquete [domain/](../../src/video_pipeline/domain/) centraliza la operacion multi-canal y multi-negocio mediante perfiles JSON aislados, cascada determinista de assets, resolucion segura de rutas y registro append-only en `catalog.jsonl`:

| Subcomando | Accion | Descripcion |
| :--- | :--- | :--- |
| `profiles list [--output-dir] [--json]` | Listar | Muestra los perfiles disponibles en cascada (`<workspace>/profiles/` con prioridad sobre `profiles/` semilla del motor). |
| `profiles show <slug\|ruta> [--output-dir]` | Inspeccionar | Imprime el esquema JSON completo validado del perfil indicado. |
| `profiles init <slug> [opts]` | Crear | Genera y valida un nuevo perfil en `<workspace>/profiles/<slug>.json` si hay workspace externo activo, o en `profiles/` del motor (`--global` para forzar repo). Soporta look declarativo reutilizable vía `--postfx`, `--color-grade` y `--lut <archivo.cube>`. |
| `assets <list\|seed-icons\|icon\|map\|audio\|model\|seed-models> [opts]` | Gestionar assets | Soporta `-p/--project`, `--channel` y `--output-dir` (y `VIDEO_PIPELINE_WORKSPACE` por defecto) para guardar o listar activos sin escribir en `assets/` del motor. |
| `history [--channel] [--profile] [--limit] [--output-dir] [--json]` | Consultar | Lee `<workspace>/catalog.jsonl` ordenado del evento mas reciente al mas antiguo (`scaffold`, `produce`, `render`). |

> [!NOTE]
> El orden de precedencia para resolver la raiz del workspace es: `--output-dir` en CLI > `output_root` del perfil > variable de entorno `VIDEO_PIPELINE_WORKSPACE` > directorio local `projects/`. Para lectura de assets, la cascada jerarquica es: `<proyecto>/assets/` > ancestros de `<canal>/assets/` > `<workspace>/assets/` > `assets/` semilla del motor. En `src/video_pipeline/scenes/`, `_sync_local_3d_assets` valida de forma *fail-fast* la presencia del runtime local de Three.js (`node_modules/three/build/`) y de los modelos `.glb`/`.gltf` referenciados.

### 5.4. Integracion Manim Community (`src/video_pipeline/integrations/manim/`)

El paquete [integrations/manim/](../../src/video_pipeline/integrations/manim/) permite compilar escenas matematicas, geometricas y algoritmicas en Manim Community sincronizadas con los tokens de diseno del proyecto (`VP_MANIM_PALETTE_JSON` inyectado desde `package.json`) y sin requerir LaTeX para operar:

* **Comandos CLI:** `manim doctor`, `manim presets [--json]`, `manim seed [--force]`, `manim list [-p/--project] [--channel] [--output-dir] [--json]`, `manim new <slug> [-p/--project] [--channel] [--output-dir] [-o/--output] --preset <math_proof|algorithm_flow|vector_field|fourier_epicycles|neural_network|matrix_transform|sorting_algorithm>` y `manim render <script> [-p/--project] [--channel] [--output-dir] [--aspect 16:9|9:16] [--quality preview|hd|prod] [--transparent]`.
* **Biblioteca semilla (`examples/manim/`):** 5 escenas listas para usar y adaptar (`demo_sine_wave.py`, `fourier_series.py`, `neural_forward.py`, `matrix_transform.py`, `sorting_bars.py`) usando el helper limpio `build_scene_header()` y los 3 temas del pipeline.
* **Integracion declarativa:** El componente `manim_clip` en `src/video_pipeline/scenes/` compila bajo demanda el `.py` si el video no existe o si cambiaron el script o `package.json`, y valida de forma *fail-fast* su existencia.

### 5.4.1. Motor de Escenas 3D Narrativas en Blender EEVEE (`src/video_pipeline/integrations/blender/`)

El paquete [integrations/blender/](../../src/video_pipeline/integrations/blender/) eleva Blender a motor de renderizado de planos 3D estilizados (EEVEE Next / EEVEE) integrado con el compositor HyperFrames:

* **Comandos CLI:** `blender doctor [--json]`, `blender presets [--json]`, `blender list [-p/--project] [--channel] [--output-dir] [--json]`, `blender new <slug> --preset <crowd_formation|night_spotlight|corridor_flythrough|serpentine_queue>` y `blender render <preset|script> [--aspect 9:16|16:9] [--quality draft|hd|prod] [--duration <seg>] [--mood <sunset|night_city|daylight|studio_dark|editorial_warm>] [--params '<json>'] [--transparent] [--force]`.
* **Primitivas reutilizables (`world.py` y `kit.py`):** Importacion diferida de `bpy` con 5 moods atmosfericos, multitudes instanciadas en grilla (`spawn_crowd_grid`) y curva serpenteante (`spawn_crowd_path`), camaras cinematograficas con seguimiento (`animate_camera_spline`, `clip_end=1000`), focos volumetricos (`add_spotlight_cone`) y banderas animadas (`add_waving_flag`).
* **Determinismo y cache:** Renderizado en directorio temporal aislado a secuencia PNG, codificacion FFmpeg (`libx264` con `-g <fps>` o `libvpx-vp9` alfa) y cache SHA-256 (`.blender_cache.json`). Integrado declarativamente mediante `blender_clip`, `presentation: "full_bleed"`, `overlays` (`counter_hud`, `callout_tag`, `lower_third`) y el perfil `profiles/documentary_3d.json`.

### 5.5. Exportador Modular para Editores NLE (`src/video_pipeline/export/`)

El paquete [export/](../../src/video_pipeline/export/) empaqueta cualquier proyecto renderizado (las 9 plantillas base y composiciones full-bleed) en un directorio autocontenido `<proyecto>/export_nle/` listo para importar en DaVinci Resolve (Free y Studio), Adobe Premiere Pro y Final Cut Pro:

| Artefacto | Descripcion tecnica |
| :--- | :--- |
| `01_video_clips/` | Clips MP4 (H.264 `crf 16`, sin pista de audio) cortados por escenas de `storyboard.json` o marcas `--cuts` usando conteo exacto de fotogramas (`-frames:v` y `-r <fps>`), garantizando sincronia 1:1 con el XML. Con `--split-layers`, separa capa base (`*_bg.mp4`) y overlay con canal alfa (`*_overlay.mov` ProRes 4444 `yuva444p10le` o `*_overlay.webm` VP9 `yuva420p`). |
| `02_audio_stems/` | Pistas WAV PCM 48 kHz 16-bit independientes (`stem_voz.wav`, `stem_musica.wav`, `stem_sfx.wav`, o `stem_master.wav` en piezas full-bleed sin storyboard). |
| `03_subtitulos/` | Copia de `subtitles.srt` y `subtitles.vtt` editables si existen en el proyecto. |
| `timeline.fcpxml` | Proyecto FCPXML v1.10 con marcadores por acto, `FFVideoFormat<H>p<FPS>` para `16:9` estandar y `FFVideoFormatRateUndefined` para vertical `9:16` u otras resoluciones, insercion automatica de `<gap>` en `<spine>` si existen huecos, overlays alfa en `lane="1"` y stems anclados en `t=0s` en `lane="-1"`, `"-2"`, `"-3"`. |
| `manifest.json` | Inventario estructurado de resolucion, FPS, clips, capas, stems y subtitulos exportados. |

### 5.6. Conector Opcional Google Gemini API (`src/video_pipeline/integrations/genai/`)

El paquete [integrations/genai/](../../src/video_pipeline/integrations/genai/) es un adaptador estrictamente **opcional y bajo demanda** sobre el SDK oficial `google-genai>=3.5.0` (extra `.[genai]`, importacion diferida) usando la variable de entorno `GEMINI_API_KEY` del operador. No interviene en ningun flujo local salvo invocacion explicita de `video_pipeline genai`:

| Subcomando | Modelo por defecto | Capacidades clave y salida |
| :--- | :--- | :--- |
| `genai doctor [--json]` | — | Verifica disponibilidad del SDK `google-genai`, `ffmpeg`/`ffprobe` y estado booleano de `GEMINI_API_KEY` sin exponer credenciales. |
| `genai models [--json]` | — | Lista modelos actuales por modalidad rechazando identificadores obsoletos (`gemini-2.5-*`, `omni-1.1`, `3.1-flash-image`). |
| `genai image <prompt>` | `gemini-nano-banana-2.1` | Genera o edita imagenes con hasta 14 referencias (`-i`), relacion de aspecto (`--aspect-ratio`), tamaño (`--size 1K\|2K\|4K`) y edicion por turnos (`--previous-interaction-id`). Guarda en `assets/images/`. |
| `genai video <prompt>` | `gemini-omni-1.2-flash` | Sube referencias via `Files API` (polling `ACTIVE`), valida duracion (`3..15s`, `3..10s` en transicion dos frames o extension) y descarga MP4 (`360p` a `4k`) hacia `assets/videos/`. Soporta `--first-frame`, `--last-frame`, `--image`, `--video`, `--extend` y `--strip-audio`. Por defecto normaliza el resultado para HyperFrames (`30 fps`, `GOP=30`, `yuv420p`, sin audio; usar `--raw` o `--keep-audio` para conservar el original). |
| `genai tts [texto]` | `gemini-3.8-flash-tts` | Locucion `v1beta` con `speech_metadata` para 1 locutor (`--voice`, `--style`) o dialogo multi-personaje (`--speakers "A=Puck,B=Kore"` o `--turns-json`), normalizado a WAV PCM 48 kHz 16-bit en `assets/audio/`. Soporta `--per-turn` (síntesis y caché SHA-256 individual por turno en `.tts_turns/`, con emisión automática de `<slug>.timeline.json`), `--turn-gap` (pausa entre turnos) y `--regenerate-turn 1,3` para re-grabar turnos puntuales sin perder tomas aprobadas. |
| `genai music <prompt>` | `lyria-3.5` | Compone pistas en `v1beta` desde descripcion o imagen de referencia (`-i`) hacia `assets/music/` normalizadas opcionalmente a WAV 48 kHz listas para `--music`. |

> [!NOTE]
> Los cuatro comandos de generacion (`image`, `video`, `tts`, `music`) aceptan `-p/--project`, `--channel`, `--output-dir` y `-o/--output` (ademas de respetar `VIDEO_PIPELINE_WORKSPACE`) para aislar todos los activos generados fuera del repositorio motor.

### 5.7. Suite Creator Pro para Grabaciones a Cámara (`takes.py`, `color.py`, `reframe.py`, `auto_storyboard.py`)

Para grabaciones talking-head donde el presentador permanece en pantalla, el pipeline integra 4 utilidades 100% locales combinables desde `video_pipeline produce`, `cut` e `image`:

| Capacidad | Módulo | Flags CLI | Descripción técnica |
| :--- | :--- | :--- | :--- |
| Corte de tomas repetidas | `audio/takes.py` | `--dedupe-takes` (`produce`, `cut --transcript`) | Agrupa cláusulas en `transcript.json`, detecta falsas partidas (`false_start_prefix`) y repeticiones (`repeated_take`) y conserva la última toma limpia con `cut_and_concat`. |
| Corrección de color y LUT | `audio/color.py` | `--color-grade {natural_punch,warm_editorial,cool_tech,cinema_clean}`, `--lut <archivo.cube>` | Aplica filtros calibrados FFmpeg (`eq`, `colorbalance`, `unsharp`) y/o tablas 3D `.cube` (`lut3d`) preservando el stream de audio sin re-codificar. |
| Auto-reencuadre de rostro | `integrations/image/reframe.py` | `image reframe`, `--reframe {9:16,16:9,1:1,4:5}` + `--reframe-method {skin,rembg,center}` | Muestrea fotogramas, estima la mediana horizontal del rostro/sujeto (YCbCr rápido o máscara ONNX `rembg`) y recorta sin jitter al aspecto destino. |
| Auto-storyboard talking-head | `scenes/auto_storyboard.py` | `--auto-storyboard --storyboard-mode talking_head` | Genera automáticamente una secuencia híbrida alrededor del presentador (`video_clip` full-bleed, PiP con `panel_mode="timeline"\|"terminal"`, `rec_hud`, overlays y lip-sync `sync_to_scene`). |

### 5.8. Orquestador Declarativo Multi-Plano y Micro-Edición de Acción (`src/video_pipeline/shots/`, `scenes/`, `audio/mix.py`)

El paquete [shots/](../../src/video_pipeline/shots/) unifica la produccion cinematografica y anime multi-plano bajo un unico manifiesto declarativo (`shots.json`), operando de forma idempotente junto al compilador multi-escena y el mezclador nativo de audio:

| Capacidad | Modulo | Contrato / CLI | Descripcion tecnica |
| :--- | :--- | :--- | :--- |
| Biblia visual topologica | `shots/loader.py` | `bible[]` con `refs[]` | Ordena automaticamente hojas de personaje, escenarios y keyframes respetando dependencias (algoritmo de Kahn) y detectando ciclos antes de invocar red. |
| Encadenamiento de planos | `shots/runner.py` | `first_frame: "prev_last_frame"`, `extend_from` | Extrae automaticamente el ultimo fotograma real del plano anterior via FFmpeg (`extract_last_frame`) para inyectarlo como fotograma inicial del siguiente plano, manteniendo continuidad visual. |
| Re-roll selectivo e idempotencia | `cli/commands/shots.py` | `shots <init\|validate\|status\|run\|compile>` | Reutiliza assets existentes en disco sin repetir llamadas a la API; permite regenerar un unico plano o keyframe con `--only <id> --force` y previsualizar el plan con `--dry-run`. |
| Micro-edicion de accion | `scenes/compiler.py`, `scenes/components/media_3d.py` | `clip_start`, `clip_end`, `speed`, `hard_cut`, `impact_cut`, `impact_frames`, `camera_shakes` | Materializa subclips deterministas (`setpts=PTS/<speed>,fps=30`, `GOP=30`, cache SHA-256), suprime el fade-out saliente ante `hard_cut`/`impact_cut` e inyecta golpes visuales (`bw`/`invert`/`flash`) y sacudidas de camara amortiguadas por `at` o `beat`. |
| Mezcla nativa de audio de clips | `audio/mix.py`, `cli/commands/storyboard.py` | `clip_audio: true`, `--mix-clip-audio`, `audio_volume`, `music_volume` | Detecta pistas de audio reales con `ffprobe`, aplica recorte, cadena segura `atempo` (`0.25x..4.0x`), micro-fades y mezcla multicapa con musica y SFX normalizada a `-14 LUFS`. |

---

## 6. Enlaces Relacionados

* Consultar la arquitectura del motor de render en [01-motor-renderizado-hyperframes.md](../03-renderizado-y-formatos/01-motor-renderizado-hyperframes.md).
* Ver la guia operativa para ejecucion de estos scripts en [01-guia-operativa-y-flujos.md](../05-operacion-y-flujos/01-guia-operativa-y-flujos.md).

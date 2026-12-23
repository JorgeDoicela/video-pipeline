# 05 — Guía Operativa y Flujos de Trabajo (Runbooks)

Este documento describe los procedimientos operativos paso a paso para ejecutar el pipeline de produccion de video desde la captura en crudo hasta la exportacion final del archivo MP4.

---

## 1. Flujo Automatizado de Producción (Golden Path)

El orquestador unificado permite convertir un archivo crudo en un video final listo para publicación con un solo comando:

```bash
cd video-pipeline

uv run video-pipeline produce \
  -i /ruta/a/grabacion_cruda.mp4 \
  -p tutorial-kubernetes \
  -t talking_head_16_9 \
  -d cinematic \
  -s dark_violet \
  --layout standard \
  --caption-style minimal_clean \
  --title "Arquitectura Kubernetes en 60s" \
  --auto-render
```

> [!TIP]
> Puedes elegir cualquiera de los **3 Diseños Macro** (`-d cinematic`, `-d editorial`, `-d clean`), cualquiera de las **3 paletas cromáticas** (`-s`) y cualquiera de las **9 plantillas esenciales** (`-t`), o conmutar el diseño completo de un proyecto ya producido sin perder datos ni repetir la transcripción ejecutando:
> `uv run video-pipeline style tutorial-kubernetes -d editorial --layout asymmetric_focus --caption-style minimal_clean`

Este comando ejecuta automáticamente:
1. Scaffolding del proyecto desde la plantilla especificada.
2. Recorte algorítmico de pausas muertas con FFmpeg (`cut.mp4`).
3. Transcripción y marcas de tiempo palabra por palabra con Whisper (`transcript.json`).
4. Generación e inyección de subtítulos cinéticos en HTML/GSAP y exportación de archivos `.srt` y `.vtt`.
5. Auditoría de accesibilidad WCAG AA con `hyperframes check`.
6. Renderizado final acelerado por GPU (`video_tutorial-kubernetes.mp4`).

---

## 2. Flujo Modular Paso a Paso

Si se requiere intervenir en etapas intermedias o afinar animaciones de manera personalizada:

```mermaid
flowchart TD
    S0["0. Scaffold con video-pipeline scaffold"] --> S1["1. Grabar y Alojar en projects/<slug>/raw.mp4"]
    S1 --> S2["2. Transcribir con video-pipeline transcribe"]
    S2 --> S3["3. Cortar silencios con video-pipeline cut"]
    S3 --> S4["4. Sincronizar subtítulos con video-pipeline captions"]
    S4 --> S5["5. Validar estándares (video-pipeline check)"]
    S5 --> S6["6. Previsualizar (pnpm exec hyperframes preview)"]
    S6 --> S7["7. Renderizar MP4 (video-pipeline render)"]
```

---

### Paso 1: Inicializar el Proyecto mediante Scaffolding
Utiliza el CLI automatizado para crear la estructura base a partir de cualquiera de las **9 plantillas esenciales** y los **3 Diseños Macro**:

```bash
cd video-pipeline

# 1. Video vertical 9:16 para citas, versículos y reflexiones (sin código)
uv run video-pipeline scaffold salmo-23 -t short_quote_9_16 -d editorial --title "Salmo 23"

# 2. Video vertical 9:16 para tips técnicos y código
uv run video-pipeline scaffold tip-docker -t short_tech_9_16 -d cinematic --title "Docker en 60s"

# 3. Presentador vertical 9:16 o horizontal 16:9 con subtítulos cinéticos
uv run video-pipeline scaffold reel-presentador -t talking_head_9_16 -d cinematic
uv run video-pipeline scaffold youtube-presentador -t talking_head_16_9 -d clean

# 4. Narrativa widescreen 16:9 para historia, ensayos o divulgación
uv run video-pipeline scaffold historia-roma -t editorial_16_9 -d editorial
```

Si cuentas con una grabacion de audio o camara en crudo, copiala al directorio del proyecto:
```bash
cp /ruta/a/mi_grabacion.mp4 projects/mi-video/raw.mp4
```

---

### Paso 2: Generar Marcas de Tiempo con Whisper
Ejecuta el subcomando de transcripcion local utilizando el entorno virtual gestionado por `uv`:

```bash
uv run video-pipeline transcribe \
  -i projects/mi-video/raw.mp4 \
  -o projects/mi-video/transcript.json \
  -m base \
  --script guion_o_turns.json
  -l es
```

> [!NOTE]
> Para audios con terminologia tecnica densa en ingles o nombres de librerias de software, puedes emplear el modelo `-m small` o `-m medium` para incrementar la precision de reconocimiento.

---

### Paso 3: Recortar Silencios Automáticamente
Ejecuta el filtro algoritmico de FFmpeg para podar pausas muertas:

```bash
uv run video-pipeline cut \
  -i projects/mi-video/raw.mp4 \
  -o projects/mi-video/cut.mp4 \
  --noise-db -30.0 \
  --min-silence 0.45
```

---

### Paso 4: Generacion Asistida de la Escena
Con el archivo `transcript.json` generado, solicita al agente la creacion de la composicion web:
* **Prompt para el agente:** *"Lee `projects/mi-video/transcript.json`. Es un video de tipo [Talking Head / Diagrama de Arquitectura]. Genera `projects/mi-video/index.html` con [subtitulos cineticos en palabras clave / cajas de servidores animadas] sincronizadas con los segundos de la transcripcion."*

---

### Paso 5: Validar Estándares de Accesibilidad y Render
Antes de compilar, verifica que la escena cumpla con las reglas WCAG AA, layout y tiempos deterministas:

```bash
pnpm exec hyperframes check projects/mi-video
```

---

### Paso 6: Previsualizacion Interactiva (Opcional)
Si deseas inspeccionar la linea de tiempo en el navegador:

```bash
pnpm exec hyperframes preview projects/mi-video
```
Esto abrira el estudio visual interactivo en `http://localhost:3002`.

---

### Paso 7: Compilacion Final a MP4
Ejecuta el renderizador con aceleracion de hardware (GPU AMD/Mesa):

```bash
pnpm exec hyperframes render projects/mi-video -o projects/mi-video/video_mi-video.mp4
```

El video final quedara disponible en `projects/mi-video/video_mi-video.mp4`.

---

## 3. Flujo Faceless Multi-Escena (`storyboard.json` y `--auto-storyboard`)

Para producir videos explicativos sin presentador a cámara en `9:16` (`explainer_scenes_9_16`) o `16:9` (`explainer_scenes_16_9`), existen dos vías operativas:

### 3.1. Generación Automática desde Voz (`--auto-storyboard`)
```bash
uv run video-pipeline produce \
  -i mi_voz.wav \
  -p mi-explainer \
  -t explainer_scenes_9_16 \
  -d editorial \
  -s paper_warm \
  --auto-storyboard \
  --auto-render
```

### 3.2. Guion Visual Declarativo (`--storyboard`, `cue_word`, `hero_top` y `custom_scene`)
Permite definir cada escena con su componente narrativo, transición (`snap`, `zoom_in`, `slide_up`), atmósfera por escena (`sunburst`, `grid`, `clean`), color de acento (`primary`, `danger`, `secondary`, `warning`, `tertiary` o color hex), SFX primario + sub-eventos, cama ambiental con *ducking* (`--ambient-bed` o `--music`), corrección de términos en Whisper (`--replace`) y palabra clave de sincronización (`cue_word`):

```bash
uv run video-pipeline produce \
  -i mi_voz.wav \
  -p mi-explainer \
  -t explainer_scenes_9_16 \
  -d cinematic \
  -s dark_violet \
  --storyboard guion.json \
  --replace lidis=Redis \
  --ambient-bed \
  --voice-polish \
  --auto-render
```

Para recompilar únicamente el storyboard y mezclar SFX + cama con *ducking* y limpieza vocal tras editar `storyboard.json`:
```bash
uv run video-pipeline storyboard mi-explainer --mix-sfx --audio projects/mi-explainer/cut.wav --ambient-bed --voice-polish
```

### 3.3. Catálogo de los 42 Componentes Narrativos (`COMPONENT_REGISTRY`)

| Componente | Uso Principal | Propiedades Clave (`props`) |
| :--- | :--- | :--- |
| `timeline_steps` | Procesos, historia, secuencias paso a paso | `steps: [{tag, title, detail, highlight}]` |
| `comparison_split` | Comparativas Antes/Después, A vs B | `left: {title, items}`, `right: {title, items, highlight}` |
| `quote_focus` | Citas, versículos, leyes o tesis centrales | `quote`, `author`, `context` |
| `bar_chart` | Métricas proporcionales, porcentajes, rankings | `bars: [{label, value, display, highlight}]` |
| `code_spotlight` | Bloques de código o CLI con línea resaltada | `language`, `lines`, `highlight_line` |
| `icon_spotlight` | Icono SVG de `assets/icons/` (o `coleccion:nombre` desde Iconify) + anillo radial | `icon`, `label`, `sublabel`, `ring_progress` |
| `stat_callout` | Dato único de alto impacto + barras opcionales | `value` (o `primary_text`), `label` (o `secondary_text`), `note`, `bars` |
| `phone_mockup` | Smartphone en modo lista (`list`) o pantalla de apps (`app_grid`) con anillo HUD, flash y cursor | `mode` (`list` \| `app_grid`), `app_title`, `items`, `clock_start`, `clock_end`, `alert_text`, `capture_flash`, `capture_count`, `show_cursor` |
| `network_graph` | Topología de nodos y trazado de rutas | `nodes: [{id, label, x, y, alert}]`, `edges`, `center_label` |
| `terminal_grid` | Matriz de 6 terminales con LEDs y vibración de alerta | `screens: [{id, lines, status}]` |
| `connector_flow` | Conexión física o lógica entre puerto host y dispositivo | `left_label`, `right_label`, `status_text` |
| `radar_map` | Mapa vectorial (`assets/maps/<preset>.svg`), ruta animada y radar táctico 360° | `region`, `map_preset` (`korea` \| `world` \| `europe` \| `americas` \| `asia`), `route`, `targets: [{label, sublabel, x, y, alert}]` |
| `xray_scanner` | Marco HUD con barrido láser horizontal y tarjetas laterales | `subject`, `footer_tag`, `callouts: [{title, detail, side}]` |
| `system_alert` | Modal de advertencia del sistema con efecto máquina de escribir (`typewriter`) | `title`, `message`, `subtext` |
| `hex_inspector` | Volcado hexadecimal de memoria con fila activa y hallazgo | `target_addr`, `tag`, `finding` |
| `desktop_monitor` | Monitor panorámico de sistema operativo con barra de tareas e iconos | `os_name`, `subtitle` |
| `keyboard_type` | Teclado QWERTY interactivo con teclas activas, caja de texto y sugerencias | `typed_text`, `active_keys`, `suggestions` |
| `padlock_denied` | Candado vectorial encadenado con sello de bloqueo (`ACCESO DENEGADO`) | `stamp`, `detail` |
| `file_cards` | Tarjetas de archivos marcados con número de serie / huella criptográfica | `serial_code`, `files`, `caption` |
| `toggle_alert` | Panel de sistema con switch interactivo, alerta de integridad y apagón CRT determinista | `label`, `state_on`, `state_off`, `alert_title`, `alert_detail`, `crt_reboot` |
| `conveyor_factory` | Línea de producción industrial con prensa estampadora y dispositivos en cinta | `caption`, `device_tag` |
| `cta_card` | Cierre interactivo con llamada a la acción y mutación de candado seguro a ojo/alerta | `cta_text`, `clock`, `before_label`, `after_label` |
| `canvas_fx` | Primitiva Canvas 2D 100% determinista conducida por proxy en GSAP (`onUpdate`) y capas `pipeline-fx.js` | `effect` (`particles` \| `matrix` \| `radar_waves` \| `noise_field`), `layers` (`ambient_glow`, `bokeh`, `glossy_spheres`, `radar_ripples`, `confetti`), `title`, `subtitle`, `color` |
| `image_cutout` | Recorte transparente o imagen procesada (`assets/images/`) con entrada elástica y flotación | `src`, `title`, `subtitle`, `max_width`, `float_motion` |
| `infinite_canvas` | Cámara virtual 2D sobre lienzo continuo con nodos conectados por curvas Bezier y zoom-out panorámico | `world_width`, `world_height`, `zoom_out_end`, `show_connectors`, `writing_head`, `nodes: [{tag, title, detail, items, x, y, scale, at, highlight}]` |
| `svg_draw` | Trazos SVG progresivos sincronizados con timestamps (`stroke-dashoffset` + `MotionPathPlugin`) | `view_box`, `title`, `subtitle`, `writing_head`, `paths: [{d, color, stroke_width, dashed, at, duration, label}]`, `labels`, `strike_through` |
| `scene_3d` | Motor WebGL 3D determinista sobre Three.js (`onUpdate`, sin `requestAnimationFrame`) con primitivos procedurales y `.glb`/`.gltf` | `preset` (`cross` \| `altar` \| `scales` \| `gavel` \| `bars` \| `columns` \| `cube` \| `torus` \| `sphere` \| `rubik_burst`), `model` (`assets/models/*.glb`: `shield_3d.glb`, `gear_3d.glb`, `crown_3d.glb`, `open_book_3d.glb`, `lock_3d.glb`, `globe_3d.glb`, etc.), `render_style` (`edges` \| `wireframe` \| `solid`), `dot_grid`, `camera_orbit`, `camera_distance`, `rotation_turns`, `color`, `title` |
| `video_clip` | Clip de video real (presentador a cámara `cut.mp4`, screencast o B-roll en `assets/videos/`) dentro de un storyboard híbrido | `src` (`cut.mp4` o `assets/videos/*.mp4`), `layout_mode` (`card` \| `full` \| `pip`), `tag`, `title`, `subtitle`, `items`, `muted` |
| `manim_clip` | Escena matemática, geométrica o algorítmica renderizada con Manim Community (`src/video_pipeline/integrations/manim/`) sincronizada con el tema y overrides del proyecto | `src` (clip ya compilado) o `script` (relativo al proyecto, repo o `examples/manim/`), `scene_class`, `slug`, `aspect`, `quality` (`preview` \| `hd` \| `prod`), `transparent`, `force_render`, `layout_mode` (`card` \| `full` \| `pip`), `title`, `subtitle` |
| `custom_scene` | Escena abierta para inyectar cualquier composición SVG/HTML y coreografía GSAP a medida | `html` (con marcador `{scene_id}`), `gsap` (con `{scene_id}` y `{start}`) |
| `counter_hud` | Contador numérico animado determinista (escena u overlay HUD) | `from_value`, `to_value`, `prefix`, `suffix`, `label`, `decimals`, `thousands_sep`, `tone` |
| `dossier_stamp` | Expediente documental estructurado con sello animado por impacto | `title`, `subtitle`, `fields`, `stamp_text`, `stamp_tone`, `stamp_delay`, `notes` |
| `blender_clip` | Plano 3D cinematográfico en Blender EEVEE compilado bajo demanda con caché SHA-256 | `src`, `preset`, `script`, `mood`, `quality`, `aspect`, `duration`, `transparent`, `layout_mode` |
| `code_ide_live` | Editor IDE vivo en perspectiva 3D con tipeo carácter a carácter, IntelliSense y cámara con motion blur | `filename`, `secondary_tab`, `theme`, `initial_lines`, `steps`, `follow_camera`, `motion_blur` |
| `kinetic_typo` | Tipografía cinética limpia sin pastillas sincronizada por timestamps | `align`, `items: [{text, at, accent, italic, scale, from_x, blur}]` |
| `segmented_bar` | Desglose porcentual progresivo con cifra protagonista, barra segmentada y leyenda | `kicker`, `highlight_value`, `highlight_label`, `segments: [{label, value, tone}]` |
| `push_notifications` | Pantalla de bloqueo móvil con reloj y notificaciones push apiladas en cascada | `clock_time`, `date_label`, `notifications: [{app, title, body, tone}]` |
| `subject_depth` | Composición cinematográfica de 3 capas (video base -> texto/órbita detrás -> sujeto recortado con canal alfa) con `auto_matte` opcional | `src`, `fg_src`, `slug`, `auto_matte`, `matte_method` (`ai` \| `color`), `matte_model`, `matte_start`, `matte_duration`, `matte_temporal_smooth`, `text`, `kicker`, `subtext`, `text_style` (`extruded` \| `bold_clean` \| `outline`), `font_size`, `offset_y`, `motion` (`pop_up` \| `slide_rise` \| `zoom_punch`), `orbit_ring`, `layout_mode` (`full` \| `card`), `aspect_ratio` |
| `split_compare` | Pantalla dividida comparativa (crudo vs editado) con dos videos sincronizados o video + tarjeta | `direction` (`vertical` \| `horizontal`), `top_label`, `bottom_label`, `top_src`, `bottom_src`, `bottom_title`, `bottom_subtitle`, `muted` |
| `mosaic_tunnel` | Rieles laterales de tarjetas geométricas en movimiento + tipografía cinética central y secuencia de días | `kicker`, `highlight`, `subtext`, `days`, `colors` |
| `chat_prompt` | Interfaz de chat IA (oscura o clara) con adjuntos y typing determinista carácter a carácter | `greeting`, `prompt`, `model_label`, `theme` (`dark` \| `light`), `attachments: [{name, thumb?}]` |
| `retro_hero` | Hero editorial de agencia con tipografía 3D extruida, cutout opcional y arcoíris retro SVG | `kicker`, `title`, `highlight`, `subtext`, `image_src`, `show_rainbow` |

### 3.4. Ejemplo de Escena 3D Determinista con Modelo de Blender (`scene_3d`)
Tras exportar un modelo desde Blender en formato `.glb` e importarlo con `uv run video-pipeline assets model cordero --file ./cordero.glb`, se referencia directamente en `storyboard.json`:

```json
{
  "id": "sc_cordero_3d",
  "start": 12.0,
  "end": 18.0,
  "cue_word": "cordero",
  "badge": "02 · Sustitución",
  "headline": "El Cordero de Dios",
  "component": "scene_3d",
  "transition": "zoom_in",
  "sfx": "sub_hit",
  "props": {
    "model": "cordero.glb",
    "render_style": "edges",
    "dot_grid": true,
    "camera_orbit": true,
    "rotation_turns": 0.4
  }
}
```

### 3.5. Ejemplo de Escena a Medida con `custom_scene`
Cuando una frase del guion requiere una metáfora visual única (por ejemplo, una lupa inspeccionando paquetes, una fábrica en serie o un diagrama bespoke), se define directamente en `storyboard.json` usando `custom_scene`:

```json
{
  "id": "sc_bespoke",
  "start": 4.0,
  "end": 7.5,
  "cue_word": "auditoría",
  "headline": "",
  "component": "custom_scene",
  "transition": "zoom_in",
  "sfx": "scan",
  "accent": "secondary",
  "atmosphere": "grid",
  "props": {
    "html": "<svg width='760' height='520' viewBox='0 0 760 520'><circle id='{scene_id}_lens' cx='380' cy='260' r='140' fill='none' stroke='var(--accent-secondary)' stroke-width='6'/></svg>",
    "gsap": "tl.fromTo('#{scene_id}_lens', { scale: 0.7, opacity: 0, svgOrigin: '380 260' }, { scale: 1, opacity: 1, duration: 0.45, ease: 'back.out(1.8)' }, {start});"
  }
}
```

### 3.6. Modo Cinematográfico Full-Bleed (Nivel Estudio Multicapa)
Cuando un video requiere acabado cinematográfico sin el molde de diapositiva (intros, lanzamientos de producto, Shorts de alto impacto o piezas clave de un documental), se construye una composición full-bleed directa en `index.html` combinando:
* **Capa 3D WebGL determinista (`Three.js` + modelos `.glb` de Blender):** `WebGLRenderer` con `preserveDrawingBuffer: true` conducido por proxy numérico en `window.__timelines["main"]`, copiando el runtime ESM offline (`three.module.js`, `three.core.js`, `GLTFLoader.js`, `BufferGeometryUtils.js` y `SkeletonUtils.js`) a `<proyecto>/assets/vendor/`.
* **Actos continuos adaptables a los 3 estilos:** Tipografía monumental revelada por máscara (`overflow: hidden` con padding vertical para tildes), split asimétrico (objeto 3D a un lado + HUD SVG/métricas al otro) y paleta sincronizada tanto en `cinematic` (`dark_violet`), `editorial` (`paper_warm`) como `clean` (`clean_light`).
* **Bucle de revisión visual:** Validar con `pnpm exec hyperframes check` (0 errores, `id` explícito en `<audio>`/`<video>`, sin `letterSpacing` animado), renderizar y extraer fotogramas clave con FFmpeg para inspeccionar visualmente encuadre, contraste y aire antes de la entrega final.

---

## 4. Operación Multi-Canal, Clientes e Historial (Perfiles y Workspace Externo)

Para operar múltiples canales temáticos o trabajos freelance sin mezclar proyectos ni inflar Git con archivos MP4/WAV:

### 4.1. Perfiles Reutilizables por Canal (`profiles/*.json`)
Cada canal o cliente encapsula su plantilla, diseño, tema, motion, overrides (`--set`), óptica (`--postfx`), gradación de color/LUT (`--color-grade`, `--lut`), música, limpieza vocal y glosario técnico en un archivo JSON dentro de `profiles/`:

```bash
# Listar perfiles disponibles (incluye tech_short, editorial_essay y client_clean)
uv run video-pipeline profiles list

# Crear un perfil nuevo para un canal o cliente
uv run video-pipeline profiles init cliente_acme \
  --name "Cliente Acme" \
  --channel clientes/acme \
  -t talking_head_16_9 \
  -d clean -s clean_light --motion smooth \
  --set accent_primary=#0f766e \
  --postfx editorial_film \
  --color-grade cinema_clean \
  --lut camara_acme.cube \
  --voice-polish

# Producir un video usando el perfil + prefijo de fecha YYYY-MM-DD_
uv run video-pipeline produce \
  -i grabacion.wav \
  -p lanzamiento-v2 \
  --profile cliente_acme \
  --dated \
  --auto-render
```

### 4.2. Separar el Motor de las Producciones (`VIDEO_PIPELINE_WORKSPACE` / `--output-dir`)
Para mantener `video-pipeline` como motor limpio y versionar tus guiones, `storyboard.json`, `index.html` y `package.json` en un repositorio aparte (por ejemplo `../video-studio`), define la variable de entorno o usa `--output-dir`:

```powershell
# PowerShell (Windows)
$env:VIDEO_PIPELINE_WORKSPACE = "..\video-studio"
```
```bash
# Bash (Linux / macOS)
export VIDEO_PIPELINE_WORKSPACE="../video-studio"
```

Todos los subcomandos respetan el workspace externo sin escribir archivos dentro del repositorio motor: los comandos de creación/gestión (`produce`, `scaffold`, `history`, `profiles`, `assets`, `manim`, `genai`) aceptan explícitamente `--output-dir` además de `VIDEO_PIPELINE_WORKSPACE`, mientras que los comandos que operan sobre un proyecto existente (`style`, `storyboard`, `check`, `render`, `export-nle`) resuelven automáticamente el proyecto contra `VIDEO_PIPELINE_WORKSPACE` o la ruta directa recibida:

* **Perfiles aislados:** cuando `VIDEO_PIPELINE_WORKSPACE` (o `--output-dir`) está activo, `profiles init` escribe en `<workspace>/profiles/<slug>.json`, y `profiles list/show` y `--profile` resuelven en cascada (`<workspace>/profiles/` > `profiles/` semilla del motor).
* **Cascada de assets multi-negocio:** al compilar storyboards, mezclar audio o renderizar Manim, los recursos (`icons/`, `maps/`, `images/`, `audio/`, `music/`, `models/`, `videos/`, `manim/`) se resuelven en orden estricto:
  1. `<proyecto>/assets/<tipo>/` (activos propios de ese video)
  2. `<ancestros_de_canal>/assets/<tipo>/` (herencia jerárquica desde el sub-canal hasta el negocio padre)
  3. `<workspace>/assets/<tipo>/` (librería compartida del estudio externo)
  4. `assets/<tipo>/` (librería semilla del motor)
* **Escritura y consulta aisladas:** `assets` (`list/icon/map/audio/model`), `manim` (`list/new/render`) y `genai` (`image/video/tts/music`) aceptan uniformemente `-p/--project`, `--channel` y `--output-dir`, escribiendo en `<workspace>/assets/` por defecto cuando `VIDEO_PIPELINE_WORKSPACE` está definido y nunca en el repositorio motor.

### 4.3. Historial Automático de Producciones (`catalog.jsonl`)
Cada `scaffold`, `produce` y `render` registra una entrada cronológica append-only en `<workspace>/catalog.jsonl`:

```bash
# Consultar los últimos videos producidos
uv run video-pipeline history --limit 20

# Filtrar por canal o perfil
uv run video-pipeline history --channel clientes/acme --json
```

### 4.4. Exportación Editable para Editores NLE (`export-nle`)
Para continuar editando un proyecto en **DaVinci Resolve (Free o Studio)**, **Premiere Pro**, **Final Cut Pro** o **CapCut** con todo separado y cortado por escenas:

```bash
# 1. Exportar clips por escena (desde storyboard.json o --cuts), audio stems WAV, SRT y timeline.fcpxml
uv run video-pipeline export-nle mi-proyecto

# 2. En composiciones full-bleed sin storyboard, indicar los cortes de cada acto
uv run video-pipeline export-nle historia-biblioteca-alejandria --cuts 0,3.7,7.5,11.4

# 3. Separar fondo/3D (.mp4) y capa de texto/HUD con fondo transparente ProRes 4444 (.mov) o WebM
uv run video-pipeline export-nle mi-proyecto --split-layers --alpha-format mov
```

El paquete generado en `<proyecto>/export_nle/` se importa en DaVinci Resolve o Premiere mediante **`File -> Import -> Timeline -> timeline.fcpxml`**, montando automáticamente los clips cortados con sincronía exacta 1:1 de fotogramas (en `16:9` y `9:16`, insertando `<gap>` si hay huecos entre escenas), la capa alfa superior (`lane=1`, compatible con las 9 plantillas base y composiciones full-bleed), los marcadores de escena y los stems de audio independientes (`stem_voz.wav`, `stem_musica.wav`, `stem_sfx.wav` o `stem_master.wav`) anclados en `00:00:00:00`.

### 4.5. Importar SFX y Música Propia CC0 (`assets audio`)
Para reemplazar o ampliar los SFX/música base con grabaciones reales CC0 normalizadas a WAV 48 kHz 16-bit estéreo (sin sobrescribir archivos existentes):

```bash
# Importar un SFX real descargado en tu PC (queda autodescubierto por slug en storyboard.json)
uv run video-pipeline assets audio cine_hit --file ./mi_impacto.mp3 --type sfx

# Importar una pista musical propia (queda usable por slug con --music mi_cama)
uv run video-pipeline assets audio mi_cama --file ./track.wav --type music
```

### 4.6. Generación Multimedia Opcional con Google Gemini API (`genai`)
Cuando un proyecto requiera sintetizar planos animados en video, locuciones multi-personaje, música original o variaciones de personaje que superen la librería local (sin perder la gratuidad del núcleo por defecto), el módulo opcional `src/video_pipeline/integrations/genai/` requiere instalar `uv pip install -e ".[dev,genai]"` y definir `GEMINI_API_KEY`:

```bash
# 1. Verificar SDK y presencia de credenciales (sin imprimir secretos)
uv run video-pipeline genai doctor

# 2. Imagen consistente con Nano Banana 2.1 usando referencia local
uv run video-pipeline genai image "Plano medio 9:16 dentro de la heladería" -i coco.jpg --aspect-ratio 9:16 --size 2K -p mi-proyecto --slug escena_2

# 3. Animar imagen inicial a clip MP4 real 9:16 con Gemini Omni 1.2 Flash
uv run video-pipeline genai video "Coco sonríe mirando a cámara" --first-frame projects/mi-proyecto/assets/images/escena_2.png --aspect-ratio 9:16 --resolution 1080p --duration 5 -p mi-proyecto --slug clip_coco

# 4. Diálogo multi-personaje normalizado a WAV 48 kHz (Gemini 3.8 TTS)
uv run video-pipeline genai tts "Coco: Bienvenida. Fresa: Quiero la receta secreta." --speakers "Coco=Puck,Fresa=Kore" --style "dramatic" --per-turn --turn-gap 0.35 -p mi-proyecto --slug dialogo
uv run video-pipeline genai tts --turns-json turns.json --per-turn --regenerate-turn 1 -p mi-proyecto --slug dialogo
```

Los artefactos resultantes se guardan directamente en `<proyecto>/assets/` y se consumen de forma nativa mediante `video_clip`, `image_cutout`, `produce -i` o `--music`. Usa `--quality draft` durante iteración (`gemini-3.1-flash-lite-image` `512`, `gemini-3.8-flash-lite-tts`, `360p` en video) y aprovecha la caché determinista SHA-256 (`.genai_cache.json`, bypass con `--no-cache` / `--force`).

### 4.5. Flujo Compacto de Introspección, Validación y Revisión Visual
Para reducir ruido en terminal o consumo de contexto cuando el pipeline es operado por automatizaciones o agentes de IA:
```bash
# 1. Consultar catálogo compacto y props exactos solo de los componentes necesarios
uv run --no-sync video-pipeline --json catalog
uv run --no-sync video-pipeline --json catalog describe scene_3d infinite_canvas

# 2. Validar storyboard.json antes de compilar o renderizar
uv run --no-sync video-pipeline --json storyboard projects/<slug> --validate

# 3. Auditar (preflight estático <0.2s + HyperFrames), renderizar y generar hoja de contacto visual con timestamps
uv run --no-sync video-pipeline --json check projects/<slug> --preflight-only
uv run --no-sync video-pipeline --json check projects/<slug>
uv run --no-sync video-pipeline --json render projects/<slug>
uv run --no-sync video-pipeline --json preview-sheet projects/<slug> --count 4 --cols 2 --stamp
```
Con `--json`, la salida completa de subprocesos (`hyperframes`, `ffmpeg`) se archiva con redacción automática de secretos en `<proyecto>/.logs/<subcomando>.log` y stdout emite únicamente un objeto JSON de una línea.

### 4.7. Flujo One-Take / Cinema Full-Bleed y Análisis Forense (`analyze`, `mix`, `pipeline-fx.js`)
Para deconstruir un video de referencia o producir comerciales/demos UI en una sola toma continua sin cortes entre actos:
```bash
# 0. (Opcional) Deconstruir un video de referencia en un solo paso (ffprobe + WAV + beats + Whisper + contact sheet)
uv run --no-sync video-pipeline --json analyze -i referencia.mp4 -o scratch/analisis --count 12 --cols 4

# 1. Crear proyecto modular offline con gsap.min.js, pipeline-camera.js, pipeline-fx.js y audio_mix.json
uv run --no-sync video-pipeline scaffold mi-onetake -t one_take_16_9 --title "Mi Producto"
uv run --no-sync video-pipeline assets sync-vendor mi-onetake --camera --fx

# 2. (Opcional) Generar locución por turnos con <slug>.timeline.json automático y extraer avatares
uv run --no-sync video-pipeline genai tts --turns-json turns.json --per-turn --turn-gap 0.4 -p mi-onetake --slug voiceover
uv run --no-sync video-pipeline image frame -i projects/mi-onetake/assets/videos/clip.mp4 --at 0.0 -o projects/mi-onetake/assets/images/avatar.jpg

# 3. Mezclar voz + música con ducking + eventos SFX desde audio_mix.json (-14 LUFS)
uv run --no-sync video-pipeline mix -m projects/mi-onetake/audio_mix.json -o projects/mi-onetake/assets/audio/master_audio.wav -p mi-onetake

# 4. Preflight estático rápido, auditoría HyperFrames, render y contact sheet etiquetado
uv run --no-sync video-pipeline --json check projects/mi-onetake --preflight-only
uv run --no-sync video-pipeline --json check projects/mi-onetake
pnpm exec hyperframes render projects/mi-onetake -o projects/mi-onetake/video_mi-onetake.mp4
uv run --no-sync video-pipeline --json preview-sheet --mp4 projects/mi-onetake/video_mi-onetake.mp4 --timestamps 1.2,3.8,6.5,9.5 --cols 2 --stamp
```

### 4.8. Flujo Híbrido de Assets (`brief`: Web Studio gratis + API selectiva)
Para evitar consumo innecesario de API generando los assets en Google AI Studio / Gemini Web y normalizándolos automáticamente en el proyecto:
```bash
# 1. Crear assets_brief.json y exportar PROMPTS.md + carpeta inbox/
uv run --no-sync video-pipeline brief init mi-onetake
uv run --no-sync video-pipeline brief export mi-onetake

# 2. Tras descargar los archivos desde Google AI Studio / Gemini Web en <proyecto>/inbox/:
uv run --no-sync video-pipeline brief ingest mi-onetake
uv run --no-sync video-pipeline brief status mi-onetake --json

# 3. (Opcional) Resolver solo los ítems PENDING vía Gemini API sin tocar los READY
uv run --no-sync video-pipeline brief fulfill mi-onetake --dry-run
uv run --no-sync video-pipeline brief fulfill mi-onetake --quality prod
```

### 4.9. Flujo Cinematográfico / Anime Multi-Plano (`shots` y `--profile cinema_action`)
Para producir secuencias cinematográficas o de anime 100% libres de copyright gestionando biblia de personajes, planos encadenados con `prev_last_frame`, micro-cortes con velocidad (`speed`), `impact_frames`, `camera_shakes` y mezcla automática de audio nativo + música original:
```bash
# 1. Inicializar proyecto con el perfil cinema_action y generar shots.json semilla
uv run --no-sync video-pipeline scaffold mi-duelo --profile cinema_action --title "Mi Duelo"
uv run --no-sync video-pipeline shots init mi-duelo --preset anime_duel

# 2. Validar esquema, dependencias topológicas y revisar el plan sin consumir cuota
uv run --no-sync video-pipeline shots validate mi-duelo
uv run --no-sync video-pipeline shots run mi-duelo --dry-run

# 3. Ejecutar generación idempotente (biblia -> planos -> música) y compilar HTML + audio_mix.wav
uv run --no-sync video-pipeline shots run mi-duelo --compile

# 4. (Opcional) Re-rollear únicamente un plano defectuoso y recompilar sin repetir el resto
uv run --no-sync video-pipeline shots run mi-duelo --only shot_03 --force --compile

# 5. Auditar, renderizar 1080p y revisar visualmente en una hoja de contacto etiquetada
uv run --no-sync video-pipeline --json check projects/mi-duelo
uv run --no-sync video-pipeline render mi-duelo
uv run --no-sync video-pipeline --json preview-sheet --mp4 projects/mi-duelo/video_mi-duelo.mp4 --count 12 --cols 4 --stamp
```

### 4.6. Flujo Documental 3D Narrativo (`--profile documentary_3d` y `blender_clip`)
Para producir piezas verticales (`9:16`) u horizontales (`16:9`) combinando planos 3D estilizados en Blender EEVEE con inserts 2D (`dossier_stamp`) y capas HUD (`overlays`: `counter_hud`, `callout_tag`, `lower_third`):
```bash
# 1. Verificar Blender EEVEE y FFmpeg
uv run --no-sync video-pipeline --json blender doctor

# 2. Inicializar proyecto con el perfil documentary_3d
uv run --no-sync video-pipeline scaffold mi-doc-3d --profile documentary_3d

# 3. (Opcional) Crear un script de escena 3D editable en <proyecto>/assets/blender/
uv run --no-sync video-pipeline blender new pista_atardecer --preset crowd_formation -p projects/documentary/mi-doc-3d

# 4. Validar, compilar (renderiza Blender con caché SHA-256) y mezclar SFX/música
uv run --no-sync video-pipeline --json storyboard projects/documentary/mi-doc-3d --validate
uv run --no-sync video-pipeline --json storyboard projects/documentary/mi-doc-3d --mix-sfx

# 5. Auditar, renderizar y revisar visualmente en una sola imagen
pnpm exec hyperframes check projects/documentary/mi-doc-3d
pnpm exec hyperframes render projects/documentary/mi-doc-3d -o projects/documentary/mi-doc-3d/video_mi-doc-3d.mp4
uv run --no-sync video-pipeline --json preview-sheet projects/documentary/mi-doc-3d --count 4 --cols 2
```

---

## 5. Diagnóstico y Resolución de Incidencias

### 5.1. Verificación de Salud del Entorno
Si el renderizador experimenta problemas o no detecta la GPU:
```bash
cd video-pipeline
pnpm exec hyperframes doctor
```
El reporte debe marcar en verde `FFmpeg`, `FFprobe`, `Node.js` y `Chrome (cache)`.

### 5.2. Error de Desajuste de Módulo en Python
Si se produce un error de importación al invocar `video-pipeline`:
```bash
uv pip install --python .venv/bin/python -e ".[dev]"
```

### 5.3. Espacio Insuficiente en `/tmp`
HyperFrames utiliza `/tmp` para cachear fotogramas intermedios. Si un video largo (> 10 minutos) llena la partición:
```bash
pnpm exec hyperframes clean
```

---

## 6. Enlaces Relacionados

* Volver al índice general de la documentación en [00-indice-general.md](../00-indice-general.md).
* Consultar la guía rápida en el [README.md de la raíz](../../README.md).

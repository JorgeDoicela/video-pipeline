---
name: diseno-video
description: Estándares visuales limpios de Jorge, catálogo de diseño 3x3, storyboards multi-escena y contrato determinista HyperFrames para producir y auditar videos en video-pipeline.
---

# Skill de Diseño Visual y Composición — `video-pipeline`

Directrices maestras de estética limpia, composición CSS/SVG/GSAP y flujo CLI. Las guías especializadas se cargan bajo demanda desde `references/`.

---

## 1. Restricciones Visuales Absolutas (SSOT)

| Elemento | Prohibido | Estándar Obligatorio |
|---|---|---|
| **Subtítulos cinéticos** | Cajas/pastillas (`background`, `border`, `padding`, `border-radius` en `.word.active`) o solapamiento entre `.caption-phrase`. | Tipografía pura (`minimal_clean`), bloques de 1–2 líneas (`text-wrap: balance`, `max-width: 780px` 9:16 / `1180px` 16:9, `words_per_group: 6`), `hide_time = min(g_end + 0.15, next_start)`. Palabra activa solo con color (`var(--caption-active)` / `var(--accent-secondary)`), `opacity: 1` y `text-shadow: var(--caption-shadow)`. |
| **Badges y Etiquetas** | Pastillas redondeadas, fondos o bordes en `.hook-badge`/`.badge`. | `background: transparent; border: none; padding: 0; display: inline-flex;` mayúsculas, tracking `0.12em–0.15em`, peso `700–800`. |
| **Iconografía SVG** | Contenedores, botones o cápsulas alrededor de SVGs. | Iconos vectoriales desnudos alineados al texto. |
| **Tarjetas y Paneles** | `border-left` grueso asimétrico en `#main-card`, `.panel`, `.lower-third`. | Bordes simétricos en los 4 lados (`border: var(--border-width) solid var(--border)`). |
| **Títulos y Subtítulos** | `border-top`, `border-bottom`, `text-decoration: underline`, `<hr>` o filetes en `header`/`h1`-`h6`/subtítulos. | Tipografía abierta sin líneas delimitadoras. |

---

## 2. Catálogo de Diseño 3x3 (`src/video_pipeline/design/`)
* **Diseños Macro:** `cinematic` (oscuro profundo, `--radius-lg: 28px`, backdrop blur), `editorial` (marfil `#f5f1ea`, `--radius-lg: 20px`, bordes `1px`, titulares `56px`/`54px` peso `700` `text-transform: none`, oculta `#progress-bar` y `#brand-bar`), `clean` (luminoso minimalista).
* **Paletas WCAG AA:** `dark_violet` (`#a78bfa` / `#34d399`), `paper_warm` (`#f5f1ea`, tinta `#2b231d`, `#875c22` / `#8c2d19`), `clean_light` (`#f8fafc`, `#0369a1`), `editorial_bright` (`#ebe5d9`, tinta `#161618`, naranja agencia `#c93f0b` / `#0f766e`; perfil `agency_reel`).
* **Layouts:** `standard` | `asymmetric_focus` | `stacked`.
* **Motion (GSAP):** `smooth` | `snappy` | `minimal`. **Subtítulos:** `minimal_clean`.

---

## 3. Reglas Geométricas SVG + GSAP (Complemento al Contrato HyperFrames)
* Al rotar/escalar `<g>`, `<path>` o `<circle>` dentro de `<svg viewBox="...">`, usar coordenadas absolutas y declarar `svgOrigin: "<cx> <cy>"` en el tween (no depender de `transform="translate(...)"` si GSAP anima rotación/escala).
* En animaciones con `yoyo: true, repeat: 1`, **no incluir `opacity: 0`** en `fromVars` (separa la entrada de opacidad en un tween previo).

---

## 4. Storyboard Multi-Escena (`explainer_scenes_9_16` / `16_9`)
* **Opciones raíz en `storyboard.json`:** `presentation` (`"full_bleed"` por defecto, o `"standard"`), `caption_position` (`"hero_top"` 68px para Shorts o `"bottom"`), `brand`, `category`, `atmosphere` (`"sunburst" | "grid" | "clean"`), `audio_src` (ruta relativa de voz recogida automáticamente por `storyboard --mix-sfx`), `ambient_bed` (`drone.wav` + ducking), `music` (`"tension_pulse" | "tech_minimal" | "editorial_warm" | "worship_pad" | "commercial_upbeat" | "cinematic_ambient"` o ruta), `music_volume`, `clip_audio` (`true` para mezclar pistas nativas de `video_clip` con `atempo` y `-14 LUFS`), `clip_audio_volume`, `camera_motion` (`true` por defecto), `film_grain`, `postfx` (`"none" | "cinematic_dark" | "studio_code" | "editorial_film" | "neon_glow"` o `{vignette, grain, dof, bloom, chromatic_aberration}`, renderizado en `z-index: 25` debajo de `#caption-zone` para no oscurecer subtítulos), `voice_polish` (`highpass=f=80`, `afftdn=nf=-25`, `acompressor`, `loudnorm -14 LUFS`), `words_per_group` (`4` en `auto_storyboard`/`agency_reel`, `6` por defecto en `captions`), `emphasis_words`.
* **Por escena:** `cue_word` (alineación automática con Whisper), `theme` (`"dark_violet" | "editorial_bright" | "paper_warm" | "clean_light"` para alternar actos oscuros y claros con subtítulos adaptativos automáticos), `transition` (`"snap" | "zoom_in" | "slide_up" | "whip_left" | "whip_right" | "whip_up" | "zoom_through" | "clip_reveal" | "iris_wipe" | "flash_cut" | "hard_cut" | "impact_cut"`), `accent` (`"primary" | "secondary" | "tertiary" | "warning" | "danger"`), `atmosphere` por escena, `overlays` (`counter_hud`, `callout_tag`, `lower_third`). Soporta `--snap-to-beats`, `--mix-clip-audio` y `--split-compositions` en `video-pipeline storyboard`, y portadas limpias con `video-pipeline thumbnail`.
* **42 componentes en `COMPONENT_REGISTRY`:**
  * *Tech UI:* `phone_mockup`, `keyboard_type`, `desktop_monitor`, `file_cards`, `terminal_grid`, `code_spotlight`, `push_notifications`.
  * *Seguridad / Sistemas:* `radar_map`, `xray_scanner`, `padlock_denied`, `system_alert`, `hex_inspector`, `network_graph`, `connector_flow`, `toggle_alert`, `conveyor_factory`, `cta_card`.
  * *Editorial / Datos:* `stat_callout`, `timeline_steps`, `comparison_split`, `quote_focus`, `bar_chart`, `icon_spotlight`, `counter_hud`, `dossier_stamp`, `segmented_bar`.
  * *Comercial / Agencia:* `split_compare`, `mosaic_tunnel`, `chat_prompt`, `retro_hero`.
  * *Live Motion / 3D / Medios:* `code_ide_live`, `kinetic_typo`, `canvas_fx`, `image_cutout`, `infinite_canvas`, `svg_draw`, `scene_3d`, `video_clip`, `subject_depth`, `manim_clip`, `blender_clip`, `custom_scene`.

## 4.1. Criterio de Dirección de Arte (Storyboard vs. Composición Full-Bleed)
* **Explainers rápidos / producción en serie:** usar `storyboard.json` con `explainer_scenes_*` y perfiles (`tech_short`, `editorial_essay`, `agency_reel`). Para reels comerciales con storyboard, activar `presentation: "full_bleed"`, `style: "editorial_bright"` y omitir `brand`/`headline` cuando la escena ya comunica visualmente.
* **Edición profesional alrededor del presentador (Talking-Head / Creator Reel):** mantener al presentador en pantalla combinando `video_clip` con `sync_to_scene: true` (auto-recorta subclips exactos con lip-sync de `cut.mp4`), `layout_mode: "full"` (1080x1920 real en `full_bleed` + overlays `callout_tag`/`counter_hud` alrededor), `layout_mode: "pip"` con `panel_mode: "timeline" | "terminal"` y `rec_hud: true`, `look` declarativo por escena (`none | bw | bw_noir | cinema_warm | cinema_cool | muted`) para énfasis dramático sin alterar subtítulos, y `subject_depth` (`auto_matte: true`) para tipografía detrás del sujeto.
* **Escalabilidad de color y estética (cero bloat de CLI):** los looks repetibles de canal (color base o B/N calibrado para cámara, viñeta y grano) se declaran una sola vez en `profiles/*.json` mediante `color_grade`, `lut` (`.cube` en `assets/luts/` o ruta del workspace) y `postfx` — no agregando flags sueltos por cada filtro. Para grading artístico complejo, mascarillas o VFX fuera de CSS/GSAP/FFmpeg, delegar a la suite ArtCraft vía MCP (`artcraft mcp-config`) o plantillas `.ectemplate`.
* **Anuncios de agencia, réplicas de referencia o narrativa cinematográfica:** usar composición modular full-bleed (`styles/main.css` + `scripts/timeline.js` + `scripts/*.js` sobre `one_take_9_16` / `cinema_full_bleed_9_16`), combinando cambios de paleta por acto, `image matte-video` para rotoscopia, `Three.js` determinista y `genai image` + `image rembg` para ilustraciones/personajes a medida.
* **Auditoría visual obligatoria:** antes de entregar cualquier video renderizado, generar siempre `preview-sheet --mp4 ... --stamp` e inspeccionar visualmente los fotogramas clave para detectar solapes, desfase de subtítulos o marcas de agua.

---

## 5. Flujo CLI Principal
```bash
# Análisis forense de un video de referencia en un solo paso (ffprobe + WAV + beats + Whisper + contact sheet)
uv run --no-sync video-pipeline --json analyze -i referencia.mp4 -o scratch/analisis --count 12 --cols 4

# Transcribir alineando ortografía, tildes y precios contra guion (.txt o turns.json)
uv run --no-sync video-pipeline transcribe -i mi_voz.wav -o projects/<slug>/transcript.json --script turns.json

# Producir video multi-escena (o con --profile tech_short --dated)
uv run --no-sync video-pipeline produce -i mi_voz.wav -p mi-video -t explainer_scenes_9_16 -d cinematic -s dark_violet --storyboard guion.json --script turns.json --replace lidis=Redis --ambient-bed --auto-render

# Flujo Creator Pro a cámara (1 comando: auto-reencuadre 16:9->9:16, color grading/LUT, corte de tomas repetidas y storyboard talking_head)
uv run --no-sync video-pipeline produce -i mi_camara_16_9.mp4 -p mi-reel -t explainer_scenes_9_16 -d editorial -s dark_violet --reframe 9:16 --color-grade natural_punch --dedupe-takes --auto-storyboard --storyboard-mode talking_head --voice-polish --auto-render
uv run --no-sync video-pipeline image reframe -i mi_camara_16_9.mp4 -o vertical.mp4 --aspect 9:16 --method skin

# Cambiar estilo sin perder escenas ni subtítulos
uv run --no-sync video-pipeline style projects/<slug> -d editorial -s paper_warm --layout standard --motion minimal

# Introspección compacta y validación previa (evita leer código fuente)
uv run --no-sync video-pipeline catalog --json
uv run --no-sync video-pipeline catalog describe scene_3d infinite_canvas --json
uv run --no-sync video-pipeline --json storyboard projects/<slug> --validate

# Auditoría rápida (preflight estático <0.2s), validación HyperFrames, contact sheet etiquetado y render final
uv run --no-sync video-pipeline --json check projects/<slug> --preflight-only
uv run --no-sync video-pipeline --json check projects/<slug>
pnpm exec hyperframes render projects/<slug> -o projects/<slug>/video_<slug>.mp4
uv run --no-sync video-pipeline --json preview-sheet projects/<slug> --count 4 --cols 2 --stamp
uv run --no-sync video-pipeline --json preview-sheet --mp4 ruta/video.mp4 --timestamps 1.2,3.8,6.5,9.5 --cols 2 --stamp

# Flujo One-Take / Cinema Full-Bleed offline (`gsap.min.js`, `pipeline-camera.js`, `pipeline-fx.js`) + mezcla declarativa (`audio_mix.json`)
uv run --no-sync video-pipeline scaffold <slug> -t one_take_16_9 --title "Mi Producto"
uv run --no-sync video-pipeline assets sync-vendor <slug> --camera --fx
uv run --no-sync video-pipeline mix -m projects/<slug>/audio_mix.json -o projects/<slug>/assets/audio/master_audio.wav -p <slug>

# Flujo híbrido de assets (Web Studio gratis -> inbox/ -> normalización + API selectiva solo para PENDING)
uv run --no-sync video-pipeline brief export <slug>
uv run --no-sync video-pipeline brief ingest <slug>
uv run --no-sync video-pipeline brief status <slug> --json
uv run --no-sync video-pipeline brief fulfill <slug> --dry-run

# Flujo cinematográfico / anime multi-plano (`shots.json`, perfil `cinema_action`, continuidad `prev_last_frame` + `clip_audio`)
uv run --no-sync video-pipeline scaffold <slug> --profile cinema_action --title "Mi Producción"
uv run --no-sync video-pipeline shots init <slug> --preset anime_duel
uv run --no-sync video-pipeline shots validate <slug>
uv run --no-sync video-pipeline shots run <slug> --dry-run
uv run --no-sync video-pipeline shots run <slug> --compile
```

---

## 6. Referencias Bajo Demanda (Leer Solo Cuando Aplique)
* **Detalle de `props` de los 42 componentes:** [references/componentes.md](references/componentes.md)
* **Documental 3D narrativo con Blender EEVEE (`blender_clip`, `full_bleed`, `overlays`):** [references/blender-3d.md](references/blender-3d.md)
* **Modo cinematográfico full-bleed y WebGL 3D (`Three.js` + Blender):** [references/full-bleed-3d.md](references/full-bleed-3d.md)
* **Escenas matemáticas/algorítmicas Manim:** [references/manim.md](references/manim.md)
* **Exportación NLE (FCPXML v1.10 / `--split-layers`):** [references/export-nle.md](references/export-nle.md)
* **Conector opcional Gemini API (`genai`):** [references/genai.md](references/genai.md)
* **Integración opcional ArtCraft (`soundcraft`, `effectcraft`, `photocraft`, MCP):** [references/artcraft.md](references/artcraft.md)
* **Assets abiertos (Iconify, mapas, audio CC0, `image`, Blender) y multi-negocio:** [references/assets-y-medios.md](references/assets-y-medios.md)

---

## 7. Checklist Pre-Entrega
- [ ] Cero pastillas en subtítulos, cero cápsulas en badges/SVG, cero líneas en títulos, cero `border-left` asimétricos.
- [ ] Cero `transition:` en CSS, cero `letterSpacing` en GSAP, `window.__timelines["main"]` pausado y `tl.seek(0)`.
- [ ] Todo `<audio>`/`<video>` con `data-start` tiene `id` único y `data-duration`.
- [ ] `hyperframes check` reporta 0 errores; fotogramas clave inspeccionados visualmente; workspace externo usado para clientes.

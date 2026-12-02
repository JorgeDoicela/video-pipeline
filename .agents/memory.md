# Memoria Técnica del Proyecto — `video-pipeline`

## 1. Gotchas Críticos (Prevención de Regresiones)
* **WebGL / Three.js en HyperFrames:** Instanciar `THREE.WebGLRenderer` con `preserveDrawingBuffer: true` y renderizar únicamente en `onUpdate` de `window.__timelines["main"]` (cero `requestAnimationFrame`). Copiar ESM offline a `<project>/assets/vendor/` con `<script type="importmap">` para cumplir StaticGuard.
* **GSAP `fromTo` diferido:** Todo `tl.fromTo(...)` en `t > 0` sobre overlays inicialmente ocultos debe declarar `immediateRender: false` en `toVars`.
* **Regex dinámicas:** Nunca pasar texto dinámico como `repl` en `re.sub` (usar `lambda` + `html.escape`) para evitar fallos con backslashes o HTML en transcripciones/títulos.
* **Timestamps SRT/VTT:** Calcular siempre desde milisegundos enteros (`round(seconds * 1000)` + `divmod`) para evitar overflow a `1000ms`.

## 2. Decisiones Arquitectónicas y Convenciones
* **Diseño `editorial` (`paper_warm`):** Oculta `#progress-bar` y `#brand-bar`; `.scene-headline` usa `56px`/`54px`, peso `700`, `text-transform: none`, `max-width: 780px` (9:16) / `1020px` (16:9) con `text-wrap: balance`; acento secundario `#8c2d19` con `text-shadow: var(--caption-shadow)`.
* **Subtítulos cinéticos (`captions/sync.py`, `design/renderer.py`):** Agrupación por defecto `words_per_group: 6` (1–2 líneas balanceadas, cortes por puntuación) y `hide_time = min(g_end + 0.15, next_start)` sin solapamiento vertical.
* **Raíz dinámica y gobernanza:** `video_pipeline.domain.runtime.find_repo_root()` (override `VIDEO_PIPELINE_ROOT`). `tests/integration/test_architecture.py` exige cero `argparse`/`sys.exit` fuera de `cli/`, cero `.py` en `assets/`, cero `.parent.parent` manuales y cero ciclos.
* **Aislamiento multi-negocio:** Usar `VIDEO_PIPELINE_WORKSPACE` (o `--output-dir` / `--channel`). Cascada de perfiles (`<workspace>/profiles/` > `profiles/`) y de assets (`<proyecto>/assets/` > ancestros `<canal>/assets/` > `<workspace>/assets/` > `assets/` motor). Historial append-only en `catalog.jsonl`.
* **Portabilidad:** Conectores agnósticos a SO (`resolve_ffmpeg`, `resolve_pnpm`, `resolve_blender`, `ensure_local_venv`) + 6 modelos `.glb` semilla versionados en `assets/models/`.
* **Convenciones:** Render final en `projects/<slug>/video_<slug>.mp4`; estado de diseño persistido en `package.json` (`videoDesign`); `talking_head_*` incluye fixture `cut.mp4` exento en `.gitignore`; `projects/` se mantiene limpio en Git (`projects/.gitkeep`).

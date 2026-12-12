# Referencia: Modo Cinematográfico Full-Bleed y WebGL 3D Determinista

Leer este documento únicamente cuando se construyan composiciones cinematográficas full-bleed (intros, lanzamientos, Shorts protagonistas, estilo Keynote/documental) o escenas 3D WebGL con `Three.js` + Blender.

---

## 1. Reglas de Renderizado 3D Determinista (`Three.js` + Blender `.glb`)
* En `scene_3d` o composiciones WebGL a medida, nunca utilices `requestAnimationFrame`. Todo render WebGL (`renderer.render(scene, camera)`) debe invocarse dentro del `onUpdate` de un tween sobre `window.__timelines["main"]`, inicializando `THREE.WebGLRenderer({ antialias: true, alpha: true, preserveDrawingBuffer: true })`.
* Los modelos orgánicos creados en **Blender** deben exportarse como `glTF Binary (.glb)` (`+Y Up`, transformaciones aplicadas), registrarse en `assets/models/` mediante `uv run --no-sync video-pipeline assets model <slug> --file <ruta.glb>` y consumirse con `"component": "scene_3d"`.
* **Dependencias ESM offline obligatorias para `GLTFLoader` (`Three.js >= 0.187`):** Usa las plantillas oficiales `cinema_full_bleed_16_9` / `cinema_full_bleed_9_16` con `video-pipeline scaffold` (sincronizan automáticamente `assets/vendor/`) o ejecuta `uv run --no-sync video-pipeline assets sync-3d <proyecto>` para copiar/enlazar por hardlink `three.module.js`, `three.core.js`, `pipeline-3d.js`, `addons/loaders/GLTFLoader.js`, `addons/utils/BufferGeometryUtils.js` y `addons/utils/SkeletonUtils.js` con `<script type="importmap">`.
* **Runtime reutilizable (`assets/vendor/pipeline-3d.js` y `assets/vendor/pipeline-fx.js`):** Prefiere importar `createDeterministicStage`, `loadGlbModel` y `bindToGsapTimeline` desde `./assets/vendor/pipeline-3d.js` para Three.js, y `window.__vpFx` (`createRng`, `beatPulse`, `bindCanvas` con capas `ambient_glow`, `bokeh`, `glossy_spheres`, `radar_ripples` y `confetti`) desde `./assets/vendor/pipeline-fx.js` para Canvas 2D determinista. Sincronizable con `video-pipeline assets sync-vendor <slug> --fx`.
* Para recorridos conceptuales sin cortes bruscos utiliza `infinite_canvas` (cámara 2D `x`, `y`, `scale` + conectores Bezier + `zoom_out_end`), y para diagramas que se dibujan mientras habla el narrador utiliza `svg_draw` (`stroke-dashoffset` + `MotionPathPlugin`).

## 2. Arquitectura Full-Bleed de Actos Continuos
Coreografiar 3+ actos fluidos sin cortes bruscos sobre un mismo lienzo (`1920x1080` o `1080x1920`) sin encabezado fijo repetido:
1. **Capa WebGL 3D determinista:** Iluminación de 3 puntos, niebla adaptada al tema, partículas 3D con PRNG determinista y cámara en movimiento continuo (`dolly-in` -> desplazamiento asimétrico lateral -> `pull-back`).
2. **Tipografía monumental y composiciones asimétricas:** Titulares grandes (`96px–132px`) revelados por máscara `overflow: hidden` (con `padding` vertical suficiente para acentos/tildes sin `text_box_overflow`), split asimétrico (3D a un lado + telemetría/trazos SVG al otro), adaptable a los 3 estilos (`cinematic`/`dark_violet`, `editorial`/`paper_warm` con niebla marfil y latón/terracota, `clean`/`clean_light` con fondo claro y cobalto).
3. **Reglas estrictas de StaticGuard (`scenes/preflight.py`) en composiciones a medida (inline o JS/CSS modulares):**
   * Todo `<audio>` y `<video>` con `data-start` debe declarar un atributo `id` único (si falta `id`, HyperFrames lo omite y el render queda mudo).
   * Prohibido animar propiedades de reflow como `letterSpacing` en GSAP (usar solo `x`, `y`, `scale`, `opacity`).
   * Si GSAP anima `scale`/`x`/`y`/`rotateX`/`rotateY`/`rotateZ` sobre un `#id` o `.class`, no declarar `transform:` en CSS para ese mismo selector (mover el estado inicial a `gsap.set()`).
   * Evitar `transform-style: preserve-3d` en contenedores con fondo opaco cuyos hijos rotan en `rotateX`/`rotateY` (previene recorte diagonal contra el plano `Z=0`, advertido por `preserve_3d_z_clip`).
   * Todo `tl.fromTo(...)` diferido (`t > 0.05`) debe declarar `immediateRender: false` en `toVars` (advertido por `missing_immediate_render`).
4. **Bucle obligatorio de revisión visual:** Tras validar con `uv run --no-sync video-pipeline --json check projects/<slug>` (0 errores) y renderizar, genera una sola hoja de contacto con `uv run --no-sync video-pipeline --json preview-sheet projects/<slug> --count 4 --cols 2` (o `--times t1,t2,t3,t4`) e inspecciona visualmente `preview_sheet.jpg` para corregir encuadres, radios, aire o recortes antes de dar la pieza por terminada.
5. **Sub-composiciones en comerciales largos:** Si un `index.html` multi-acto supera ~450 líneas (aviso `composition_file_too_large` de HyperFrames Lint), modulariza los actos en `compositions/<acto>.html` montados mediante `data-composition-src`. En `audio_mix.json`, los eventos `sfx` aceptan tanto `"name"` (presets o ruta) como `"src"` (ruta WAV local).
